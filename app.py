from flask import Flask, render_template, request, jsonify
import wfc
import math
from collections import Counter

app = Flask(__name__)

@app.get("/")
def index():
    return render_template("index.html")

@app.post("/api/generate")
def generate():
    try:
        data = request.get_json()
        size = int(data.get("size", 10))
        seed = int(data.get("seed", 42))
        solver = data.get("solver", "backtracking")
        if not 2 <= size <= 20:
            raise ValueError("Size must be between 2 and 20")
        preferences = data.get("weights", {})
        family_weights = {family: float(preferences.get(family, 1)) for family in wfc.families}
        if any(not math.isfinite(w) or not 0.1 <= w <= 10 for w in family_weights.values()):
            raise ValueError("Weights must be between 0.1 and 10")
        weights = {name: family_weights[name.rsplit("_", 1)[0]] for name in wfc.tiles}
        trace = []
        frames = []
        if solver == "backtracking":
            grid, stats = wfc.generate_with_backtracking(size, weights, seed, max_choices=2000, trace=trace, frames=frames)
        elif solver == "restarts":
            grid, attempts = wfc.generate_with_restarts(size, weights, seed, frames=frames)
            stats = {"attempts": attempts}
        elif solver == "basic":
            grid = wfc.generate_city(size, weights, seed, frames=frames)
            stats = {}
        else:
            raise ValueError("Unknown solver")
        if grid is not None and not wfc.validate_city(grid):
            raise RuntimeError("Solver returned an invalid city")
        composition = Counter(next(iter(d)).rsplit("_", 1)[0] for row in grid for d in row) if grid is not None else {}
        stats.setdefault("status", "solved" if grid is not None else "failed")
        return jsonify(grid=[[next(iter(d)) for d in row] for row in grid] if grid is not None else None,
                       tiles=wfc.tiles, stats=stats, trace=trace, frames=frames, composition=composition, weights=family_weights)
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify(error=str(exc)), 400

if __name__ == "__main__":
    app.run(port=5005)

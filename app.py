from flask import Flask, render_template, request, jsonify
import wfc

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
        weights = {name: 1.0 for name in wfc.tiles}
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
        stats.setdefault("status", "solved" if grid is not None else "failed")
        return jsonify(grid=[[next(iter(d)) for d in row] for row in grid] if grid is not None else None,
                       tiles=wfc.tiles, stats=stats, trace=trace, frames=frames)
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify(error=str(exc)), 400

if __name__ == "__main__":
    app.run(port=5005)

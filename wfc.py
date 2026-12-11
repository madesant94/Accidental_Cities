from __future__ import annotations

import math
import random
from collections import deque
DIRECTIONS = ('N', 'E', 'S', 'W')
OFFSETS = ((-1,0),(0,1),(1,0),(0,-1))
OPPOSITE = (2,3,0,1)
families = {
    'grass': ('L','L','L','L'),
    'building': ('L','L','L','L'),
    'straight': ('R','L','R','L'),
    'corner': ('R','R','L','L'),
    'tee': ('R','R','L','R'),
    'cross': ('R','R','R','R'),
}

def rotate(sockets):
    return sockets[-1:] + sockets[:-1]

tiles = {}
for name, sockets in families.items():
    seen = set()
    for rotation in range(4):
        if sockets not in seen:
            tiles[f'{name}_{rotation}'] = sockets
            seen.add(sockets)
        sockets = rotate(sockets)

def rotate(sockets):
    return sockets[-1:] + sockets[:-1]

def compatible(a: str, b: str, direction: int) -> bool:
    # Read the socket of tile A facing tile B.
    socket_a = tiles[a][direction]
    # Tile B must face back towards A (north <-> south, east <-> west).
    opposite_direction = OPPOSITE[direction]
    socket_b = tiles[b][opposite_direction]
    # Roads must meet roads; land must meet land.
    return socket_a == socket_b

def build_compatibility() -> dict[tuple[str, int], set[str]]:
    # Precompute allowed neighbours so propagation need not compare sockets again.
    allowed = {}
    for a in tiles:
        for direction in range(4):
            neighbours = set()
            for b in tiles:
                if compatible(a, b, direction):
                    neighbours.add(b)
            allowed[(a, direction)] = neighbours
    return allowed

def initialise_grid(size: int) -> list[list[set[str]]]:
    # The outer list contains rows; each row contains cell domains.
    grid = []
    for r in range(size):
        row = []
        for c in range(size):
            # A fresh set of dictionary keys for EVERY cell prevents aliasing.
            domain = set(tiles)
            row.append(domain)
        grid.append(row)
    return grid

def entropy(domain: set[str], weights: dict[str, float]) -> float:
    # No possible tile means a contradiction, not zero uncertainty.
    if not domain:
        raise ValueError("Empty domain")

    # Retrieve only the weights of tiles still possible in this cell.
    # Sorting ensures consistent floating-point summation across runs.
    domain_weights = []
    for tile in sorted(domain):
        w = weights[tile]
        if not math.isfinite(w) or w <= 0:
            raise ValueError("Weights must be finite and positive")
        domain_weights.append(w)

    # S = sum of relevant weights, including repeated values.
    total_weight = math.fsum(domain_weights)

    # Compute the probability and entropy contribution of each tile.
    H = 0.0
    for w in domain_weights:
        p = w / total_weight
        contribution = -p * math.log(p)
        H += contribution

    # One scalar per cell; a singleton naturally gives 0.0.
    return H

def lowest_entropy_cell(grid: list[list[set[str]]],
                        weights: dict[str, float],
                        rng: random.Random) -> tuple[int, int] | None:
    # Infinity ensures the first unresolved cell becomes a candidate.
    minimum = math.inf
    candidates = []

    # enumerate gives both the index and the contents of each row/cell.
    for r, row in enumerate(grid):
        for c, domain in enumerate(row):
            # Inspect every cell so contradictions cannot be missed.
            if not domain:
                raise ValueError("Empty domain")
            if len(domain) == 1:
                continue  # Already resolved; do not collapse it again.

            H = entropy(domain, weights)
            # Treat tiny numerical differences as ties.
            tied = math.isclose(H, minimum, rel_tol=1e-12, abs_tol=1e-12)
            if H < minimum and not tied:
                # A better minimum replaces all previous candidates.
                minimum = H
                candidates = [(r, c)]
            elif tied:
                # Another cell has effectively the same entropy.
                candidates.append((r, c))

    # No candidates means all cells were resolved.
    if not candidates:
        return None

    # Random tie-breaking avoids always selecting the first cell in scan order.
    return rng.choice(candidates)

def collapse(grid: list[list[set[str]]], row: int, col: int,
             weights: dict[str, float], rng: random.Random) -> None:
    # Read the selected cell's domain. Sort names for reproducibility.
    names = sorted(grid[row][col])
    if not names:
        raise ValueError("Empty domain")
    # Build a parallel list of weights in exactly the same order as names.
    sampling_weights = []
    for tile in names:
        sampling_weights.append(weights[tile])
    # choices normalises relative weights internally and returns a list.
    sample = rng.choices(names, weights=sampling_weights, k=1)
    selected = sample[0]
    # Replace the old domain with a singleton. This mutates the grid.
    grid[row][col] = {selected}

def propagate(grid: list[list[set[str]]], start: tuple[int, int],
              allowed: dict[tuple[str, int], set[str]]) -> bool:
    # Reject any contradiction already present before propagation.
    if any(not domain for row in grid for domain in row):
        return False
    # FIFO queue: cells whose domains changed and need to notify neighbours.
    queue = deque([start])
    while queue:
        # Process one changed cell and inspect its four neighbours.
        r, c = queue.popleft()
        for d, (dr, dc) in enumerate(OFFSETS):
            nr, nc = r + dr, c + dc
            # Open boundaries: ignore neighbours outside the grid.
            if not (0 <= nr < len(grid) and 0 <= nc < len(grid[nr])):
                continue
            # UNION: a neighbour tile needs support from at least one
            # remaining tile in the current cell, not necessarily all of them.
            possible = set()
            for tile in grid[r][c]:
                possible.update(allowed[tile, d])
            # INTERSECTION: keep only supported options already in the neighbour.
            old = grid[nr][nc]
            new = old & possible
            # Only enqueue changed domains; unchanged cells need no new work.
            if new != old:
                grid[nr][nc] = new
                # Losing the final option means this attempt has failed.
                if not new:
                    return False
                queue.append((nr, nc))
    # Queue exhausted: no further local reductions are needed.
    return True

def record_frame(frames, grid, phase, cell=None):
    if frames is not None:
        frames.append(dict(phase=phase, cell=cell, grid=[[next(iter(d)) if len(d)==1 else None for d in row] for row in grid], counts=[[len(d) for d in row] for row in grid]))


def generate_city(size: int, weights: dict[str, float],
                  seed: int, frames=None) -> list[list[set[str]]] | None:
    # Reject invalid dimensions and weights before starting.
    if size < 1:
        raise ValueError("Grid size must be positive")
    for tile in tiles:
        if not math.isfinite(weights[tile]) or weights[tile] <= 0:
            raise ValueError("Tile weights must be finite and positive")

    # A local random generator makes each run independent and reproducible.
    rng = random.Random(seed)

    # Every cell starts with all possible tile names.
    grid = initialise_grid(size)
    record_frame(frames, grid, 'Initialise')

    # Precompute the allowed neighbours once per city.
    allowed = build_compatibility()

    while True:
        # Select WHERE to make the next decision.
        position = lowest_entropy_cell(grid, weights, rng)

        # None means all domains contain exactly one tile.
        if position is None:
            return grid

        row, col = position

        # Select WHAT tile to place in this cell.
        collapse(grid, row, col, weights, rng)
        record_frame(frames, grid, 'Collapse', (row,col))

        # Remove incompatible possibilities from neighbouring domains.
        success = propagate(grid, (row, col), allowed)
        record_frame(frames, grid, 'Propagate' if success else 'Contradiction', (row,col))

        # An empty domain means this attempt cannot be completed.
        if not success:
            return None

        # Otherwise, return to the entropy selection step.

def validate_city(grid: list[list[set[str]]]) -> bool:
    # A valid city must be nonempty and square.
    if not grid or any(len(row) != len(grid) for row in grid):
        return False

    # Every cell must contain exactly one known tile.
    for row in grid:
        for domain in row:
            if len(domain) != 1 or not domain <= set(tiles):
                return False

    for r, row in enumerate(grid):
        for c, domain in enumerate(row):
            # Extract the single tile without changing the set.
            tile = next(iter(domain))

            # Check east and south; the reverse edges are redundant.
            for direction in (1, 2):
                dr, dc = OFFSETS[direction]
                nr, nc = r + dr, c + dc

                # Ignore off-grid neighbours (open boundaries).
                if nr >= len(grid) or nc >= len(grid[nr]):
                    continue

                neighbour = next(iter(grid[nr][nc]))
                if not compatible(tile, neighbour, direction):
                    return False

    return True

def generate_with_restarts(size: int, weights: dict[str, float],
                           seed: int, max_attempts: int = 10, frames=None):
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")

    for attempt in range(max_attempts):
        # Every attempt starts from a fresh grid and a different seed.
        attempt_seed = seed + attempt
        result = generate_city(size, weights, attempt_seed, frames=frames)
        if result is not None:
            return result, attempt + 1

    # The budget was exhausted; do not retry forever.
    return None, max_attempts

def copy_grid(grid):
    # Copy every set independently: a shallow copy would share domains.
    return [[set(domain) for domain in row] for row in grid]

def generate_with_backtracking(size: int, weights: dict[str, float],
                               seed: int, max_choices: int = 10000,
                               initial_grid=None, trace=None, frames=None):
    if size < 1 or max_choices < 1:
        raise ValueError("size and max_choices must be positive")
    for tile in tiles:
        if not math.isfinite(weights[tile]) or weights[tile] <= 0:
            raise ValueError("Tile weights must be finite and positive")

    rng = random.Random(seed)
    allowed = build_compatibility()
    grid = initialise_grid(size) if initial_grid is None else copy_grid(initial_grid)
    stats = {"choices": 0, "contradictions": 0, "backtracks": 0,
             "status": "searching"}

    # Optional initial constraints must be propagated before any decisions.
    if len(grid) != size or any(len(row) != size for row in grid):
        raise ValueError("initial_grid shape must match size")
    if any(not domain <= set(tiles) for row in grid for domain in row):
        raise ValueError("Unknown tile in initial_grid")
    for r in range(size):
        for c in range(size):
            if not propagate(grid, (r, c), allowed):
                stats["contradictions"] += 1
                stats["status"] = "exhausted"
                return None, stats

    record_frame(frames, grid, 'Initialise')
    stack = []
    parent = 0
    while True:
        position = lowest_entropy_cell(grid, weights, rng)
        if position is None:
            stats["status"] = "solved"
            return grid, stats

        r, c = position
        # Save the state BEFORE making this decision.
        stack.append((copy_grid(grid), r, c, set(grid[r][c]), parent))

        # Try alternatives at the newest decision; unwind if exhausted.
        while stack:
            snapshot, r, c, remaining, parent = stack[-1]
            if not remaining:
                stack.pop()
                stats["backtracks"] += 1
                continue

            if stats["choices"] >= max_choices:
                stats["status"] = "budget_exhausted"
                return None, stats

            # Sample one untried alternative using its relative weight.
            names = sorted(remaining)
            selected = rng.choices(names, weights=[weights[t] for t in names], k=1)[0]
            remaining.remove(selected)
            stats["choices"] += 1

            # Restore the parent state, then apply only this alternative.
            grid = copy_grid(snapshot)
            grid[r][c] = {selected}
            record_frame(frames, grid, 'Collapse / restore', (r,c))
            ok = propagate(grid, (r, c), allowed)
            record_frame(frames, grid, 'Propagate' if ok else 'Contradiction', (r,c))
            node = stats['choices']
            if trace is not None:
                trace.append(dict(id=node, parent=parent, row=r, col=c, tile=selected, ok=ok))
            if ok:
                parent = node
                # This branch is locally consistent; make a deeper decision.
                break

            stats["contradictions"] += 1
            # Continue trying alternatives from the same saved state.
        else:
            stats["status"] = "exhausted"
            return None, stats

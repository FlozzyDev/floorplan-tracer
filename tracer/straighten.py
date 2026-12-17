"""Stage 3: pixel paths -> straight edges between corners.

Input:  the raw graph from the skeleton stage. Each path is a long list of
        pixel positions and may bend around corners.
Output: a "wall graph" made only of straight lines:

    {
      "vertices": [{"id": 0, "x": 23.0, "y": 23.0}, ...],
      "edges":    [{"id": 0, "from": 0, "to": 1}, ...]
    }

Every later stage reads and returns this same shape.

How: for each path, keep only the points where the path really changes
direction (the corners) and throw the rest away. That is what the
Douglas-Peucker algorithm does. Each corner becomes a new vertex, and each
straight run between two kept points becomes an edge.
"""
import math


def simplify(points: list, tolerance: float) -> list:
    """Douglas-Peucker: reduce a list of points to its corners.

    Draw a straight line from the first point to the last. Find the point
    that strays furthest from that line.
      - If it strays less than `tolerance`, the whole run is "straight
        enough": keep only the two ends.
      - Otherwise that point is a corner: keep it, and repeat the same
        test on the piece before it and the piece after it.
    """
    if len(points) <= 2:
        return points

    first, last = points[0], points[-1]
    furthest_index = 0
    furthest_distance = 0.0
    for i in range(1, len(points) - 1):
        d = distance_to_segment(points[i], first, last)
        if d > furthest_distance:
            furthest_index, furthest_distance = i, d

    if furthest_distance <= tolerance:
        return [first, last]

    before = simplify(points[: furthest_index + 1], tolerance)
    after = simplify(points[furthest_index:], tolerance)
    return before[:-1] + after  # the corner is in both halves; keep it once


def distance_to_segment(point: list, start: list, end: list) -> float:
    """Shortest distance from `point` to the line segment start-end."""
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1

    # A closed loop starts and ends on the same spot, so the "segment" is a
    # single point. Then the distance is just the distance to that point.
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)

    # t says how far along the segment the nearest spot is: 0 = start, 1 = end.
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def straighten(raw_graph: dict, tolerance: float = 10.0) -> dict:
    """Convert a raw graph (pixel paths) into a wall graph (straight edges)."""
    # Every junction or dead end from the skeleton stage stays a vertex and
    # keeps its id. That is what keeps walls connected: two paths that met
    # at node 5 will both produce edges that use vertex 5.
    vertices = [dict(node) for node in raw_graph["nodes"]]
    next_id = max((v["id"] for v in vertices), default=-1) + 1

    edges = []
    seen = set()  # pairs of vertex ids that already have an edge

    for path in raw_graph["paths"]:
        corners = simplify(path["points"], tolerance)

        # The first and last points are the path's own nodes. Anything in
        # between is a corner, which needs a new vertex.
        ids = [path["from"]]
        for x, y in corners[1:-1]:
            vertices.append({"id": next_id, "x": x, "y": y})
            ids.append(next_id)
            next_id += 1
        ids.append(path["to"])

        for a, b in zip(ids, ids[1:]):
            pair = frozenset((a, b))
            if a == b or pair in seen:
                continue  # skip zero-length edges and exact repeats
            seen.add(pair)
            edges.append({"id": len(edges), "from": a, "to": b})

    return {"vertices": vertices, "edges": edges}

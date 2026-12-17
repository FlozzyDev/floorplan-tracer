"""Stage 5: clean up the wall graph.

Input and output are both a wall graph (vertices + typed edges). Tracing
pixels leaves small defects, and each function here removes one kind:

  merge_close_vertices  two vertices almost on top of each other -> one
  drop_specks           tiny islands of wall that touch nothing else
  prune_stubs           short spurs sticking out of a junction
  merge_collinear       a vertex in the middle of a straight wall
  snap_square           walls that are a few degrees off horizontal/vertical

Every function returns a new graph and leaves its input alone. `tidy` at
the bottom runs them in order.

All distances are in pixels of the cleaned drawing.
"""
import math
from collections import defaultdict


class Groups:
    """Union-find: keeps track of which items belong to the same group.

    join(a, b) puts a and b in one group. group_of(a) returns a label that
    is the same for every item in a's group.
    """

    def __init__(self, items):
        self.parent = {item: item for item in items}

    def group_of(self, item):
        while self.parent[item] != item:
            item = self.parent[item]
        return item

    def join(self, a, b):
        self.parent[self.group_of(a)] = self.group_of(b)


# ---- small helpers ----

def _positions(graph: dict) -> dict:
    return {v["id"]: v for v in graph["vertices"]}


def _length(edge: dict, position: dict) -> float:
    a, b = position[edge["from"]], position[edge["to"]]
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def _edges_at(edges: list) -> dict:
    """For each vertex id, the list of edges that touch it."""
    touching = defaultdict(list)
    for edge in edges:
        touching[edge["from"]].append(edge)
        touching[edge["to"]].append(edge)
    return touching


def _other_end(edge: dict, vertex_id) -> object:
    return edge["to"] if edge["from"] == vertex_id else edge["from"]


def _without_unused_vertices(vertices: list, edges: list) -> dict:
    used = {e["from"] for e in edges} | {e["to"] for e in edges}
    return {"vertices": [v for v in vertices if v["id"] in used], "edges": edges}


def _without_repeats(edges: list) -> list:
    """Drop edges that start and end on the same vertex, and exact repeats."""
    kept, seen = [], set()
    for edge in edges:
        pair = frozenset((edge["from"], edge["to"]))
        if edge["from"] == edge["to"] or pair in seen:
            continue
        seen.add(pair)
        kept.append(edge)
    return kept


# ---- the clean-up steps ----

def merge_close_vertices(graph: dict, distance: float) -> dict:
    """Replace vertices closer together than `distance` with one vertex.

    The new vertex sits at the average position of the ones it replaces.
    This also closes hairline gaps: the two loose ends either side of a
    tiny break become one vertex, so the wall is joined again.
    """
    vertices = graph["vertices"]
    groups = Groups(v["id"] for v in vertices)
    for i, a in enumerate(vertices):
        for b in vertices[i + 1:]:
            if math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < distance:
                groups.join(a["id"], b["id"])

    members = defaultdict(list)
    for v in vertices:
        members[groups.group_of(v["id"])].append(v)

    merged = [
        {
            "id": group,
            "x": sum(v["x"] for v in vs) / len(vs),
            "y": sum(v["y"] for v in vs) / len(vs),
        }
        for group, vs in members.items()
    ]
    edges = [
        {**e, "from": groups.group_of(e["from"]), "to": groups.group_of(e["to"])}
        for e in graph["edges"]
    ]
    return _without_unused_vertices(merged, _without_repeats(edges))


def drop_specks(graph: dict, min_total_length: float) -> dict:
    """Remove islands: connected pieces whose walls add up to very little."""
    position = _positions(graph)
    groups = Groups(position)
    for edge in graph["edges"]:
        groups.join(edge["from"], edge["to"])

    total = defaultdict(float)
    for edge in graph["edges"]:
        total[groups.group_of(edge["from"])] += _length(edge, position)

    kept = [
        e for e in graph["edges"]
        if total[groups.group_of(e["from"])] >= min_total_length
    ]
    return _without_unused_vertices(graph["vertices"], kept)


def prune_stubs(graph: dict, max_length: float) -> dict:
    """Remove short spurs.

    A spur is a short edge with one loose end and its other end on a
    junction (a vertex where at least two other walls meet). Thinning a
    thick wall often leaves these at corners and T-junctions.
    """
    position = _positions(graph)
    touching = _edges_at(graph["edges"])

    def is_spur(edge):
        counts = sorted((len(touching[edge["from"]]), len(touching[edge["to"]])))
        loose_end_and_junction = counts[0] == 1 and counts[1] >= 3
        return loose_end_and_junction and _length(edge, position) < max_length

    kept = [e for e in graph["edges"] if not is_spur(e)]
    return _without_unused_vertices(graph["vertices"], kept)


def merge_collinear(graph: dict, max_bend_degrees: float) -> dict:
    """Remove vertices that sit in the middle of a straight wall.

    If exactly two edges of the same type meet at a vertex and the wall
    barely bends there, the vertex is not a corner: replace the two edges
    with one. Repeats until nothing is left to merge.
    """
    vertices = list(graph["vertices"])
    edges = list(graph["edges"])

    while True:
        position = {v["id"]: v for v in vertices}
        touching = _edges_at(edges)
        merged_one = False

        for vertex_id, pair in touching.items():
            if len(pair) != 2 or pair[0].get("type") != pair[1].get("type"):
                continue
            a = _other_end(pair[0], vertex_id)
            b = _other_end(pair[1], vertex_id)
            if a == b or _bend(position[a], position[vertex_id], position[b]) > max_bend_degrees:
                continue

            edges = [e for e in edges if e is not pair[0] and e is not pair[1]]
            edges.append({**pair[0], "from": a, "to": b})
            edges = _without_repeats(edges)
            vertices = [v for v in vertices if v["id"] != vertex_id]
            merged_one = True
            break  # the lists changed, so start the scan again

        if not merged_one:
            return {"vertices": vertices, "edges": edges}


def _bend(a: dict, middle: dict, b: dict) -> float:
    """How many degrees the line a -> middle -> b turns at `middle`.

    0 means perfectly straight, 90 means a right-angle corner.
    """
    heading_in = math.atan2(middle["y"] - a["y"], middle["x"] - a["x"])
    heading_out = math.atan2(b["y"] - middle["y"], b["x"] - middle["x"])
    turn = abs(math.degrees(heading_out - heading_in)) % 360
    return min(turn, 360 - turn)


def snap_square(graph: dict, max_tilt_degrees: float) -> dict:
    """Make nearly horizontal walls exactly horizontal, and the same for vertical.

    The two ends of a nearly horizontal wall should share one y value.
    Walls that connect end to end must all share it, so they are put in one
    group and every vertex in the group gets the group's average y.
    Vertical walls do the same with x. Diagonal walls are left alone.
    """
    position = _positions(graph)
    rows = Groups(position)     # vertices that should share a y value
    columns = Groups(position)  # vertices that should share an x value

    for edge in graph["edges"]:
        a, b = position[edge["from"]], position[edge["to"]]
        # Tilt from horizontal, folded into 0..180 so direction does not matter.
        tilt = math.degrees(math.atan2(b["y"] - a["y"], b["x"] - a["x"])) % 180
        if tilt < max_tilt_degrees or tilt > 180 - max_tilt_degrees:
            rows.join(a["id"], b["id"])
        elif abs(tilt - 90) < max_tilt_degrees:
            columns.join(a["id"], b["id"])

    ys, xs = defaultdict(list), defaultdict(list)
    for v in graph["vertices"]:
        ys[rows.group_of(v["id"])].append(v["y"])
        xs[columns.group_of(v["id"])].append(v["x"])

    snapped = []
    for v in graph["vertices"]:
        row, column = ys[rows.group_of(v["id"])], xs[columns.group_of(v["id"])]
        snapped.append({"id": v["id"], "x": sum(column) / len(column), "y": sum(row) / len(row)})
    return {"vertices": snapped, "edges": graph["edges"]}


def renumber(graph: dict) -> dict:
    """Give vertices and edges fresh ids: 0, 1, 2, ... with no gaps."""
    new_id = {v["id"]: i for i, v in enumerate(graph["vertices"])}
    vertices = [{**v, "id": new_id[v["id"]]} for v in graph["vertices"]]
    edges = [
        {**e, "id": i, "from": new_id[e["from"]], "to": new_id[e["to"]]}
        for i, e in enumerate(graph["edges"])
    ]
    return {"vertices": vertices, "edges": edges}


def tidy(
    graph: dict,
    merge_distance: float = 12.0,
    speck_length: float = 40.0,
    stub_length: float = 25.0,
    max_bend_degrees: float = 8.0,
    max_tilt_degrees: float = 8.0,
) -> dict:
    """Run every clean-up step in order."""
    graph = merge_close_vertices(graph, merge_distance)
    graph = drop_specks(graph, speck_length)
    graph = prune_stubs(graph, stub_length)
    graph = merge_collinear(graph, max_bend_degrees)
    graph = snap_square(graph, max_tilt_degrees)
    # Snapping can line up walls that were slightly bent before.
    graph = merge_collinear(graph, max_bend_degrees)
    return renumber(graph)

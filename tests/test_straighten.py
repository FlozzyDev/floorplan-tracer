from collections import Counter

from tracer.skeleton import trace_skeleton
from tracer.straighten import distance_to_segment, simplify, straighten


def degrees(graph: dict) -> Counter:
    """How many edges touch each vertex."""
    count = Counter()
    for edge in graph["edges"]:
        count[edge["from"]] += 1
        count[edge["to"]] += 1
    return count


def has_vertex_near(graph: dict, x: float, y: float, within: float = 6) -> bool:
    return any(
        abs(v["x"] - x) <= within and abs(v["y"] - y) <= within
        for v in graph["vertices"]
    )


# ---- simplify (Douglas-Peucker) ----

def test_a_wobbly_straight_line_becomes_two_points():
    wobbly = [[0, 0], [10, 1], [20, -1], [30, 2], [40, 0]]
    assert simplify(wobbly, tolerance=5) == [[0, 0], [40, 0]]


def test_a_right_angle_keeps_its_corner():
    l_shape = [[0, 0], [10, 0], [20, 0], [20, 10], [20, 20]]
    assert simplify(l_shape, tolerance=5) == [[0, 0], [20, 0], [20, 20]]


def test_a_bigger_tolerance_removes_a_small_bump():
    bump = [[0, 0], [10, 0], [20, 8], [30, 0], [40, 0]]
    assert len(simplify(bump, tolerance=5)) > 2
    assert simplify(bump, tolerance=10) == [[0, 0], [40, 0]]


def test_distance_is_measured_to_the_segment_not_the_endless_line():
    # The point is level with the line but 10 past its end.
    assert distance_to_segment([20, 0], [0, 0], [10, 0]) == 10


# ---- straighten on drawn floor plans ----

def test_plain_room_becomes_a_closed_loop_with_its_four_corners(rectangle):
    raw, _ = trace_skeleton(rectangle)
    graph = straighten(raw)

    for x, y in [(23, 23), (197, 23), (197, 97), (23, 97)]:
        assert has_vertex_near(graph, x, y)
    # A closed loop: every vertex has exactly two edges.
    assert set(degrees(graph).values()) == {2}


def test_divided_room_stays_connected_at_both_junctions(rectangle_with_divider):
    raw, _ = trace_skeleton(rectangle_with_divider)
    graph = straighten(raw)

    for x, y in [(23, 23), (197, 23), (197, 97), (23, 97)]:
        assert has_vertex_near(graph, x, y)
    # The two junctions each have three edges; every corner has two.
    assert sorted(degrees(graph).values()).count(3) == 2
    assert set(degrees(graph).values()) == {2, 3}


def test_junctions_keep_their_ids(rectangle_with_divider):
    raw, _ = trace_skeleton(rectangle_with_divider)
    graph = straighten(raw)
    vertex_ids = {v["id"] for v in graph["vertices"]}
    assert {n["id"] for n in raw["nodes"]} <= vertex_ids


def test_empty_graph_stays_empty():
    assert straighten({"nodes": [], "paths": []}) == {"vertices": [], "edges": []}

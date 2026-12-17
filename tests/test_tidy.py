from tracer.classify import classify, exterior_is_closed
from tracer.skeleton import trace_skeleton
from tracer.straighten import straighten
from tracer.tidy import (
    drop_specks,
    merge_close_vertices,
    merge_collinear,
    prune_stubs,
    renumber,
    snap_square,
    tidy,
)


def graph(points: dict, edges: list) -> dict:
    """Build a wall graph from {id: (x, y)} and [(from, to), ...]."""
    return {
        "vertices": [{"id": i, "x": x, "y": y} for i, (x, y) in points.items()],
        "edges": [
            {"id": n, "from": a, "to": b, "type": "exterior"}
            for n, (a, b) in enumerate(edges)
        ],
    }


def xy(g: dict) -> set:
    return {(round(v["x"]), round(v["y"])) for v in g["vertices"]}


# A 100 x 100 square: used by several tests below.
SQUARE = {0: (0, 0), 1: (100, 0), 2: (100, 100), 3: (0, 100)}
SQUARE_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0)]


# ---- merge_close_vertices ----

def test_two_loose_ends_either_side_of_a_gap_are_joined():
    # A wall from 0 to 100 with a break between x=48 and x=52.
    g = graph({0: (0, 0), 1: (48, 0), 2: (52, 0), 3: (100, 0)}, [(0, 1), (2, 3)])
    result = merge_close_vertices(g, distance=10)
    assert xy(result) == {(0, 0), (50, 0), (100, 0)}
    assert len(result["edges"]) == 2


def test_vertices_far_apart_are_left_alone():
    g = graph(SQUARE, SQUARE_EDGES)
    assert merge_close_vertices(g, distance=10) == g


def test_an_edge_between_two_merged_vertices_disappears():
    g = graph({0: (0, 0), 1: (100, 0), 2: (103, 0)}, [(0, 1), (1, 2)])
    result = merge_close_vertices(g, distance=10)
    assert len(result["edges"]) == 1
    assert len(result["vertices"]) == 2


# ---- drop_specks ----

def test_a_tiny_island_is_removed_and_the_room_is_kept():
    points = {**SQUARE, 10: (300, 300), 11: (310, 300)}
    g = graph(points, SQUARE_EDGES + [(10, 11)])
    result = drop_specks(g, min_total_length=40)
    assert xy(result) == {(0, 0), (100, 0), (100, 100), (0, 100)}


# ---- prune_stubs ----

def test_a_short_spur_on_a_corner_is_removed():
    points = {**SQUARE, 4: (-8, -8)}  # sticks out of corner 0
    g = graph(points, SQUARE_EDGES + [(0, 4)])
    result = prune_stubs(g, max_length=25)
    assert len(result["edges"]) == 4
    assert (-8, -8) not in xy(result)


def test_a_long_dead_end_wall_is_kept():
    points = {**SQUARE, 4: (50, 0), 5: (50, 60)}  # a wall into the room
    edges = [(0, 4), (4, 1), (1, 2), (2, 3), (3, 0), (4, 5)]
    g = graph(points, edges)
    assert prune_stubs(g, max_length=25) == g


def test_a_short_wall_that_is_not_on_a_junction_is_kept():
    # The loose end of an open outline is short here, but it is the end of
    # a wall, not a spur on a junction.
    g = graph({0: (0, 0), 1: (100, 0), 2: (100, 10)}, [(0, 1), (1, 2)])
    assert prune_stubs(g, max_length=25) == g


# ---- merge_collinear ----

def test_a_vertex_in_the_middle_of_a_straight_wall_is_removed():
    g = graph({0: (0, 0), 1: (50, 1), 2: (100, 0)}, [(0, 1), (1, 2)])
    result = merge_collinear(g, max_bend_degrees=8)
    assert xy(result) == {(0, 0), (100, 0)}
    assert len(result["edges"]) == 1


def test_a_real_corner_is_kept():
    g = graph({0: (0, 0), 1: (100, 0), 2: (100, 100)}, [(0, 1), (1, 2)])
    assert merge_collinear(g, max_bend_degrees=8) == g


def test_a_vertex_where_exterior_meets_interior_is_kept():
    g = graph({0: (0, 0), 1: (50, 0), 2: (100, 0)}, [(0, 1), (1, 2)])
    g["edges"][1]["type"] = "interior"
    assert merge_collinear(g, max_bend_degrees=8) == g


def test_a_junction_is_kept_even_if_two_of_its_walls_are_in_line():
    g = graph({0: (0, 0), 1: (50, 0), 2: (100, 0), 3: (50, 80)}, [(0, 1), (1, 2), (1, 3)])
    assert merge_collinear(g, max_bend_degrees=8) == g


# ---- snap_square ----

def test_slightly_tilted_walls_become_exactly_square():
    tilted = {0: (0, 2), 1: (100, -2), 2: (103, 100), 3: (-3, 98)}
    result = snap_square(graph(tilted, SQUARE_EDGES), max_tilt_degrees=8)
    p = {v["id"]: v for v in result["vertices"]}
    assert p[0]["y"] == p[1]["y"]  # top wall is level
    assert p[2]["y"] == p[3]["y"]  # bottom wall is level
    assert p[1]["x"] == p[2]["x"]  # right wall is upright
    assert p[3]["x"] == p[0]["x"]  # left wall is upright


def test_a_diagonal_wall_is_left_alone():
    g = graph({0: (0, 0), 1: (100, 100)}, [(0, 1)])
    assert snap_square(g, max_tilt_degrees=8) == g


# ---- renumber ----

def test_ids_are_renumbered_without_gaps():
    g = graph({7: (0, 0), 42: (100, 0)}, [(42, 7)])
    result = renumber(g)
    assert [v["id"] for v in result["vertices"]] == [0, 1]
    assert (result["edges"][0]["from"], result["edges"][0]["to"]) == (1, 0)


# ---- the whole stage on drawn floor plans ----

def trace_and_tidy(image) -> dict:
    raw, _ = trace_skeleton(image)
    return tidy(classify(straighten(raw), image))


def test_divided_room_comes_out_exact(rectangle_with_divider):
    result = trace_and_tidy(rectangle_with_divider)
    assert len(result["vertices"]) == 6  # four corners and two junctions
    assert len(result["edges"]) == 7
    assert len({v["y"] for v in result["vertices"]}) == 2  # one top line, one bottom line
    assert len({v["x"] for v in result["vertices"]}) == 3  # left, divider, right


def test_hairline_gap_in_the_outline_is_closed(room_with_hairline_gap):
    result = trace_and_tidy(room_with_hairline_gap)
    assert len(result["vertices"]) == 4
    assert len(result["edges"]) == 4
    assert exterior_is_closed(result)


def test_doorway_in_the_outline_stays_open(room_with_doorway):
    assert not exterior_is_closed(trace_and_tidy(room_with_doorway))

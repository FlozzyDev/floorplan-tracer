from collections import Counter

from tracer.classify import classify, colour_masks, exterior_is_closed, outside_mask
from tracer.skeleton import trace_skeleton
from tracer.straighten import straighten


def trace_and_classify(image) -> dict:
    raw, _ = trace_skeleton(image)
    return classify(straighten(raw), image)


def types(graph: dict) -> Counter:
    return Counter(edge["type"] for edge in graph["edges"])


def is_vertical_at(graph: dict, edge: dict, x: float) -> bool:
    position = {v["id"]: v for v in graph["vertices"]}
    a, b = position[edge["from"]], position[edge["to"]]
    return abs(a["x"] - x) < 8 and abs(b["x"] - x) < 8


def test_colour_masks_tell_black_red_and_white_apart(rectangle_with_divider):
    black, red = colour_masks(rectangle_with_divider)
    assert black[22, 60] and not red[22, 60]      # top wall
    assert red[60, 110] and not black[60, 110]    # divider
    assert not black[60, 60] and not red[60, 60]  # floor


def test_outside_is_outside_and_the_room_is_not(rectangle):
    black, _ = colour_masks(rectangle)
    outside = outside_mask(black)
    assert outside[5, 5]        # outside the building
    assert not outside[60, 60]  # inside the room
    assert not outside[22, 60]  # the wall itself


def test_red_divider_is_interior_and_the_outline_is_exterior(rectangle_with_divider):
    graph = trace_and_classify(rectangle_with_divider)
    assert types(graph) == {"exterior": 6, "interior": 1}
    interior = [e for e in graph["edges"] if e["type"] == "interior"]
    assert is_vertical_at(graph, interior[0], x=110)


def test_black_wall_deep_inside_is_still_interior(big_room_with_black_divider):
    # The model is told "if unsure, paint it black". A black wall that the
    # outside cannot reach must still come out as interior.
    graph = trace_and_classify(big_room_with_black_divider)
    interior = [e for e in graph["edges"] if e["type"] == "interior"]
    assert len(interior) == 1
    assert is_vertical_at(graph, interior[0], x=123)


def test_closed_outline_is_reported_closed(rectangle_with_divider):
    assert exterior_is_closed(trace_and_classify(rectangle_with_divider))


def test_hairline_gap_does_not_let_the_outside_in(room_with_hairline_gap):
    black, _ = colour_masks(room_with_hairline_gap)
    assert not outside_mask(black)[150, 200]  # middle of the room stays dry


def test_doorway_lets_the_outside_in_and_is_reported_open(room_with_doorway):
    black, _ = colour_masks(room_with_doorway)
    assert outside_mask(black)[150, 200]  # the room floods
    assert not exterior_is_closed(trace_and_classify(room_with_doorway))


def test_a_graph_with_no_exterior_walls_is_not_closed():
    assert not exterior_is_closed({"vertices": [], "edges": []})

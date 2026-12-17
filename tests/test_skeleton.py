import numpy as np
from PIL import Image

from tracer.skeleton import trace_skeleton, wall_mask


def test_black_and_red_are_walls_and_white_is_not(rectangle_with_divider):
    mask = wall_mask(rectangle_with_divider)
    assert mask[22, 100]       # black top wall
    assert mask[60, 110]       # red divider
    assert not mask[60, 60]    # white floor inside the room
    assert not mask[5, 5]      # white outside the building


def test_transparent_background_is_not_a_wall():
    image = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    assert not wall_mask(image).any()


def test_blank_image_gives_an_empty_graph(blank):
    graph, skeleton = trace_skeleton(blank)
    assert graph == {"nodes": [], "paths": []}
    assert not skeleton.any()


def test_skeleton_is_much_thinner_than_the_walls(rectangle):
    _, skeleton = trace_skeleton(rectangle)
    assert 0 < skeleton.sum() < wall_mask(rectangle).sum() / 4


def test_plain_room_is_one_closed_loop(rectangle):
    graph, _ = trace_skeleton(rectangle)
    assert len(graph["paths"]) == 1
    loop = graph["paths"][0]
    assert loop["from"] == loop["to"]


def test_divided_room_keeps_all_three_walls_between_its_two_junctions(
    rectangle_with_divider,
):
    # The divider meets the top wall and the bottom wall: two junctions.
    # Three walls join them: the divider, the left half of the outline and
    # the right half. An earlier version of this code kept only one.
    graph, _ = trace_skeleton(rectangle_with_divider)
    assert len(graph["nodes"]) == 2
    assert len(graph["paths"]) == 3


def test_every_path_starts_at_its_from_node_and_ends_at_its_to_node(
    rectangle_with_divider,
):
    graph, _ = trace_skeleton(rectangle_with_divider)
    position = {n["id"]: (n["x"], n["y"]) for n in graph["nodes"]}
    for path in graph["paths"]:
        assert np.allclose(path["points"][0], position[path["from"]], atol=2)
        assert np.allclose(path["points"][-1], position[path["to"]], atol=2)

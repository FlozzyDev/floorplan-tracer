from tracer.pipeline import scale_graph, trace


def test_divided_room_goes_through_every_stage(rectangle_with_divider):
    result = trace(rectangle_with_divider)
    assert len(result["graph"]["vertices"]) == 6
    assert len(result["graph"]["edges"]) == 7
    assert result["closed"]
    assert (result["width"], result["height"]) == rectangle_with_divider.size


def test_every_step_is_kept_for_the_viewer(rectangle_with_divider):
    result = trace(rectangle_with_divider)
    assert result["skeleton"].any()
    assert len(result["raw_graph"]["paths"]) == 3
    assert len(result["straight_graph"]["edges"]) >= 7


def test_an_open_outline_is_reported(room_with_doorway):
    assert not trace(room_with_doorway)["closed"]


def test_result_is_scaled_to_the_original_image_size(rectangle_with_divider):
    same_size = trace(rectangle_with_divider)
    cleaned_width, cleaned_height = rectangle_with_divider.size
    doubled = trace(rectangle_with_divider, (cleaned_width * 2, cleaned_height * 2))

    assert doubled["width"] == cleaned_width * 2
    for small, big in zip(same_size["graph"]["vertices"], doubled["graph"]["vertices"]):
        assert big["x"] == small["x"] * 2
        assert big["y"] == small["y"] * 2


def test_scaling_moves_vertices_and_leaves_edges_alone():
    graph = {
        "vertices": [{"id": 0, "x": 10, "y": 20}, {"id": 1, "x": 30, "y": 20}],
        "edges": [{"id": 0, "from": 0, "to": 1, "type": "exterior"}],
    }
    scaled = scale_graph(graph, 2, 3)
    assert scaled["vertices"][1] == {"id": 1, "x": 60, "y": 60}
    assert scaled["edges"] == graph["edges"]

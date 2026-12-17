import json
import xml.etree.ElementTree as ET

from tracer.export import to_json, to_svg

GRAPH = {
    "vertices": [
        {"id": 0, "x": 10.04, "y": 20.0},
        {"id": 1, "x": 110.0, "y": 20.0},
        {"id": 2, "x": 60.0, "y": 80.0},
    ],
    "edges": [
        {"id": 0, "from": 0, "to": 1, "type": "exterior"},
        {"id": 1, "from": 1, "to": 2, "type": "interior"},
    ],
}


def test_json_holds_the_image_size_vertices_and_typed_edges():
    document = json.loads(to_json(GRAPH, width=200, height=100))
    assert document["image"] == {"width": 200, "height": 100}
    assert document["vertices"][0] == {"id": 0, "x": 10.0, "y": 20.0}
    assert document["edges"][1] == {"id": 1, "from": 1, "to": 2, "type": "interior"}


def test_svg_is_valid_and_has_one_line_per_wall():
    root = ET.fromstring(to_svg(GRAPH, width=200, height=100))
    lines = [el for el in root if el.tag.endswith("line")]
    assert root.get("viewBox") == "0 0 200 100"
    assert len(lines) == 2


def test_svg_draws_exterior_and_interior_walls_in_different_colours():
    root = ET.fromstring(to_svg(GRAPH, width=200, height=100))
    lines = [el for el in root if el.tag.endswith("line")]
    assert lines[0].get("class") == "exterior"
    assert lines[1].get("class") == "interior"
    assert lines[0].get("stroke") != lines[1].get("stroke")


def test_svg_line_runs_between_the_right_two_vertices():
    root = ET.fromstring(to_svg(GRAPH, width=200, height=100))
    wall = [el for el in root if el.tag.endswith("line")][1]
    assert (wall.get("x1"), wall.get("y1")) == ("110.0", "20.0")
    assert (wall.get("x2"), wall.get("y2")) == ("60.0", "80.0")

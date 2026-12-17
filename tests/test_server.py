"""Server tests. They use the saved cleaned drawings, so no model is called."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import server
from server import app

client = TestClient(app)


def test_viewer_page_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "floorplan-tracer" in response.text


def test_the_browser_is_told_not_to_reuse_old_viewer_files():
    assert client.get("/viewer.js").headers["cache-control"] == "no-cache"


def test_plans_are_listed_with_the_saved_option_first():
    info = client.get("/api/plans").json()
    names = [plan["name"] for plan in info["plans"]]
    assert {"apartment", "office"} <= set(names)
    assert info["models"][0] == "saved"


def test_plan_picture_can_be_fetched():
    assert client.get("/plans/apartment.png").headers["content-type"] == "image/png"


def test_tracing_a_plan_returns_walls_and_the_in_between_pictures():
    response = client.post("/api/trace", json={"plan": "office", "model": "saved"})
    assert response.status_code == 200
    result = response.json()
    assert (result["width"], result["height"]) == (1200, 800)
    assert len(result["graph"]["edges"]) > 10
    assert {edge["type"] for edge in result["graph"]["edges"]} == {"exterior", "interior"}
    assert result["cleaned"].startswith("data:image/png;base64,")
    assert result["skeleton"].startswith("data:image/png;base64,")


def test_unknown_plan_is_refused():
    response = client.post("/api/trace", json={"plan": "../.env", "model": "saved"})
    assert response.status_code == 404


@pytest.fixture
def empty_plans(tmp_path, monkeypatch):
    """Point the server at an empty plans folder for one test."""
    monkeypatch.setattr(server, "PLANS", tmp_path)
    return tmp_path


def picture_bytes(kind: str = "PNG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buffer, format=kind)
    return buffer.getvalue()


def test_an_added_picture_is_saved_as_png_and_listed(empty_plans):
    response = client.post("/api/plans?name=Third floor.jpg", content=picture_bytes("JPEG"))
    assert response.json() == {"name": "Third-floor", "image": "/plans/Third-floor.png"}
    assert Image.open(empty_plans / "Third-floor.png").size == (40, 30)
    assert [plan["name"] for plan in client.get("/api/plans").json()["plans"]] == ["Third-floor"]


def test_a_second_picture_with_the_same_name_does_not_replace_the_first(empty_plans):
    client.post("/api/plans?name=floor.png", content=picture_bytes())
    assert client.post("/api/plans?name=floor.png", content=picture_bytes()).json()["name"] == "floor-2"
    assert sorted(path.name for path in empty_plans.iterdir()) == ["floor-2.png", "floor.png"]


def test_an_added_picture_cannot_be_written_outside_the_folder(empty_plans):
    response = client.post("/api/plans?name=../../escape.png", content=picture_bytes())
    assert response.json()["name"] == "escape"
    assert (empty_plans / "escape.png").exists()
    assert not (empty_plans.parent / "escape.png").exists()


def test_a_file_that_is_not_a_picture_is_refused(empty_plans):
    assert client.post("/api/plans?name=notes.png", content=b"not a picture").status_code == 400
    assert list(empty_plans.iterdir()) == []


def test_a_picture_with_no_saved_result_asks_for_a_model(empty_plans):
    client.post("/api/plans?name=floor.png", content=picture_bytes())
    response = client.post("/api/trace", json={"plan": "floor", "model": "saved"})
    assert response.status_code == 404
    assert "Pick a model" in response.json()["detail"]


WALLS = {
    "image": {"width": 40, "height": 30},
    "vertices": [{"id": 0, "x": 1.0, "y": 2.0}, {"id": 1, "x": 30.5, "y": 2.0}],
    "edges": [{"id": 0, "from": 0, "to": 1, "type": "exterior"}],
}


def test_saved_walls_come_back_when_the_plan_is_opened_again(empty_plans):
    client.post("/api/plans?name=floor.png", content=picture_bytes())
    assert client.get("/api/plans/floor/walls").status_code == 404
    assert client.get("/api/plans").json()["plans"][0]["saved"] is False

    assert client.put("/api/plans/floor/walls", json=WALLS).json() == {"saved": "plans/floor.walls.json"}
    assert client.get("/api/plans/floor/walls").json() == WALLS
    assert client.get("/api/plans").json()["plans"][0]["saved"] is True


def test_walls_are_not_saved_for_a_plan_that_does_not_exist(empty_plans):
    assert client.put("/api/plans/nothing/walls", json=WALLS).status_code == 404
    assert list(empty_plans.iterdir()) == []


def test_walls_that_point_at_a_missing_corner_are_refused(empty_plans):
    client.post("/api/plans?name=floor.png", content=picture_bytes())
    broken = {**WALLS, "edges": [{"id": 0, "from": 0, "to": 9, "type": "interior"}]}
    assert client.put("/api/plans/floor/walls", json=broken).status_code == 400
    assert not (empty_plans / "floor.walls.json").exists()


def test_the_cleaned_picture_the_command_line_writes_is_not_listed_as_a_plan(empty_plans):
    client.post("/api/plans?name=floor.png", content=picture_bytes())
    (empty_plans / "floor.cleaned.png").write_bytes(picture_bytes())
    assert [plan["name"] for plan in client.get("/api/plans").json()["plans"]] == ["floor"]

import json

from tracer.__main__ import main


def test_command_line_writes_json_svg_and_cleaned_image(rectangle_with_divider, tmp_path):
    plan = tmp_path / "plan.png"
    rectangle_with_divider.save(plan)
    out = tmp_path / "out"

    # The drawing is already clean, so it doubles as its own cleaned version
    # and the image model is never called.
    exit_code = main([str(plan), "--cleaned", str(plan), "--out", str(out)])

    assert exit_code == 0
    walls = json.loads((out / "plan.walls.json").read_text())
    assert len(walls["edges"]) == 7
    assert walls["image"] == {"width": 220, "height": 120}
    assert (out / "plan.walls.svg").read_text().startswith("<svg")
    assert (out / "plan.cleaned.png").exists()

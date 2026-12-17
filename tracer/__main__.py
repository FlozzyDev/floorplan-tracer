"""Command line: trace one floor plan and write the results next to it.

    python -m tracer plans/apartment.png
    python -m tracer plans/apartment.png --model pro
    python -m tracer plans/apartment.png --cleaned plans/cleaned/apartment.png

Writes three files: <name>.walls.json, <name>.walls.svg and
<name>.cleaned.png.
"""
import argparse
from pathlib import Path

from PIL import Image

from tracer.clean import DEFAULT_MODEL, MODELS, CleanError
from tracer.export import to_json, to_svg
from tracer.pipeline import run


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tracer", description="Floor plan image -> wall graph.")
    parser.add_argument("image", type=Path, help="the floor plan image")
    parser.add_argument("--model", default=DEFAULT_MODEL, choices=list(MODELS))
    parser.add_argument("--cleaned", type=Path, help="use this cleaned drawing; skips the image model")
    parser.add_argument("--out", type=Path, help="folder for the results (default: next to the image)")
    args = parser.parse_args(arguments)

    cleaned = Image.open(args.cleaned) if args.cleaned else None
    try:
        result = run(args.image.read_bytes(), args.model, cleaned)
    except CleanError as error:
        print(f"Cleaning failed: {error}")
        return 1

    folder = args.out or args.image.parent
    folder.mkdir(parents=True, exist_ok=True)
    name = args.image.stem
    graph, width, height = result["graph"], result["width"], result["height"]

    (folder / f"{name}.walls.json").write_text(to_json(graph, width, height), encoding="utf-8")
    (folder / f"{name}.walls.svg").write_text(to_svg(graph, width, height), encoding="utf-8")
    result["cleaned"].save(folder / f"{name}.cleaned.png")

    print(f"{len(graph['vertices'])} vertices, {len(graph['edges'])} walls -> {folder}")
    if not result["closed"]:
        print("Note: the outer wall is not a closed loop. Check the result.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

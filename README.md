# floorplan-tracer

Turns a floor plan image into an editable wall graph: a list of corner points and the walls between them, each wall marked exterior or interior.

An image model (Gemini) redraws the plan as plain walls. Ordinary computer vision then traces that drawing into data. A small browser viewer shows the result and lets you fix it by hand.

**Status: finished, no longer developed.** This was a learning project and a proof of concept. [Floor Map Maker](https://github.com/FlozzyDev/floor-map-maker) replaced it: there, Claude Code traces the plan itself, which is a better process and gives a complete map (doors, rooms, desks, furniture) where this one gives walls only. The code here still runs and the tests pass.

![Tracing a plan in the viewer, then fixing the walls by hand and saving](docs/images/viewer.gif)

## What it does

Two of the example plans at each stage: the original picture, the image model's cleaned drawing, the one-pixel skeleton, and the finished walls. In the last panel black is exterior wall, red is interior, and blue dots are corners.

![A simple drawn plan at each of the four stages](docs/images/stages_office.png)

![A rendered office plan at each of the four stages](docs/images/stages_fp_6.png)

The stages are described under [How it works](#how-it-works). The second plan shows where the work was: the model keeps the windows as breaks in the outer wall, the skeleton turns each one into a small loop, and the later stages have to turn those back into one straight wall. The finished walls for the first plan are in [`docs/office.walls.json`](docs/office.walls.json).

It never traced a plan perfectly. The aim was to get most of the walls right, so that finishing a map by hand is faster than drawing it from nothing.

## Why it was replaced

The same plan through both projects:

![The plan, this project's walls and Floor Map Maker's map](docs/images/tracer_vs_map_maker.png)

This project finds where the walls are and nothing else, and what it finds depends on an image model that sometimes fills in a doorway or invents a wall. [Floor Map Maker](https://github.com/FlozzyDev/floor-map-maker) has Claude Code read the picture and write the plan down as data, then checks and draws it with ordinary code. That gives rooms with names, doors, windows, every seat and the furniture, with no API key.

## How it works

```
floor plan  ->  clean  ->  skeleton  ->  straighten  ->  classify  ->  tidy  ->  wall graph
  (image)     (AI model)                  (computer vision)                     (JSON, SVG)
```

| Stage | File | What it does |
|---|---|---|
| clean | `tracer/clean.py` | Sends the plan and a prompt to an image model. Gets back a drawing with only walls: black exterior, red interior, white background. |
| skeleton | `tracer/skeleton.py` | Thins every wall to a one-pixel centreline and records where lines meet. |
| straighten | `tracer/straighten.py` | Reduces each pixel path to straight edges between corners (Douglas-Peucker). |
| classify | `tracer/classify.py` | Labels each edge exterior or interior, by flooding in from outside the building and by reading the red walls. |
| tidy | `tracer/tidy.py` | Joins near-duplicate corners, removes specks and spurs, merges straight runs, squares up walls. |
| export | `tracer/export.py` | Writes the wall graph as JSON and SVG. |

`tracer/pipeline.py` runs the stages in order. Each stage is one file with its own tests.

The output looks like this (a full example is in `docs/office.walls.json`):

```json
{
  "image": { "width": 1000, "height": 720 },
  "vertices": [{ "id": 0, "x": 80.0, "y": 100.0 }],
  "edges": [{ "id": 0, "from": 0, "to": 1, "type": "exterior" }]
}
```

## Run it

Needs Python 3.13 and [uv](https://docs.astral.sh/uv/). Commands are for Git Bash on Windows. On macOS and Linux, use `.venv/bin/python` where they say `.venv/Scripts/python.exe`.

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
```

### The viewer

```bash
.venv/Scripts/python.exe -m uvicorn server:app --port 8000
```

Open http://localhost:8000, pick a floor plan and press **Trace**.

- The list on the left is every PNG or JPEG in `plans/`. To use your own plan, press **Add a picture** in the viewer, or copy the file into `plans/` and reload the page. An added picture is saved in `plans/` as a PNG.
- Everything runs on your own machine. The only outside call is to the image model, and only when you pick a model instead of "saved result".

- With "saved result" selected, the viewer uses a cleaned drawing stored in `plans/cleaned/`, so it works with no API key. The plans that come with the project each have one; a picture you add does not, so pick a model for it, or skip tracing and draw the walls yourself.
- Buttons switch between the original, the cleaned drawing, the skeleton and the traced walls.
- In the Walls view you can fix the trace by hand:
  - Drag a corner to move it. Drop it on another corner to merge the two.
  - Click a corner or a wall to select it. **Delete** (or the Delete key) removes it; a deleted corner takes its walls with it.
  - A selected wall can be switched between exterior and interior.
  - **Draw wall** adds walls: click to place corners, click an existing corner or wall to join it, and click the last corner again or press Esc to finish. New walls are interior.
  - **Undo** (or Ctrl+Z) steps back.
- The Walls view also opens without tracing, so a plan can be drawn over entirely by hand.
- **Download JSON** gives you a copy of the walls as they are on screen, edits included.
- **Save** keeps the walls with the plan, as `plans/<name>.walls.json`. Picking that plan again opens them, so you can carry on later. Without Save, reloading the page loses the edits.
- A plan traced on the command line writes the same file, so the viewer opens that result too.

### The command line

```bash
.venv/Scripts/python.exe -m tracer plans/apartment.png --cleaned plans/cleaned/apartment.png
```

This writes `apartment.walls.json`, `apartment.walls.svg` and `apartment.cleaned.png` next to the image. Leave out `--cleaned` to call the image model.

### Using the image model

Calling the model needs an [OpenRouter](https://openrouter.ai) key. Copy `.env.example` to `.env` and put the key in it. Models are listed in `MODELS` in `tracer/clean.py`; the prompt is `prompts/clean.md`. Results are cached in `cache/`, keyed by image, model and prompt, so the same request is only paid for once.

### Tests

```bash
.venv/Scripts/python.exe -m pytest
```

The tests draw small floor plans in memory and never call the image model.

## The plans that come with it

Three example plans are in `plans/`, each with a saved cleaned drawing in `plans/cleaned/`:

- `apartment` and `office` were drawn for this project by `plans/draw_plans.py`. They include the clutter a real plan has: doors with swing arcs, windows, furniture, room names and a dimension line.
- `fp_6` is a rendered office plan, one of the demo floors Floor Map Maker uses for its examples.

Anything else you put in `plans/` (your own pictures, saved walls) is ignored by git, so it stays on your machine.

## Known limits

- **Doors are lost.** The model is asked to draw walls only. Depending on the model, a doorway comes out either filled in or as a gap in the wall.
- **The model makes mistakes.** In testing it has turned a door swing into a blob of wall and invented a short wall from a piece of furniture. The viewer exists so these can be fixed quickly.
- **Open outlines.** If the model leaves a gap in the outer wall, the viewer warns that the outline is not closed.
- **Fixed pixel limits.** Distances such as "how short is a spur" are fixed numbers of pixels, tuned for drawings about 1000 pixels wide.
- **Straight walls only.** Curved walls become a few straight pieces. Walls close to horizontal or vertical are snapped square; true diagonals are kept.

## Licence

MIT. See [LICENSE](LICENSE).

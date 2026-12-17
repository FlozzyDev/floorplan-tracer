"""Small web server for the viewer.

    python -m uvicorn server:app --port 8000
    then open http://localhost:8000

It serves the viewer's files, lists the floor plans in plans/, takes new
ones, and runs the tracer when the viewer asks. An added picture is saved
in plans/, and so are the walls when the viewer's Save is pressed
(plans/<name>.walls.json). A trace itself is not stored.
"""
import base64
import io
import json
import re
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from tracer.clean import DEFAULT_MODEL, MODELS, CleanError
from tracer.pipeline import run

ROOT = Path(__file__).parent
PLANS = ROOT / "plans"  # put floor plan pictures here, or add them in the viewer
PICTURE_TYPES = (".png", ".jpg", ".jpeg")
MAX_UPLOAD = 25 * 1024 * 1024  # bytes
SAVED = "saved"  # the choice that reuses a saved cleaned drawing: no model call

app = FastAPI(title="floorplan-tracer")


@app.middleware("http")
async def always_check_for_new_files(request: Request, call_next):
    """Tell the browser to ask before reusing a file, so an edited viewer or
    a replaced picture shows up on the next reload."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


def plan_files() -> dict[str, Path]:
    """Every picture in plans/, by its name without the ending."""
    pictures = (
        path for path in PLANS.iterdir()
        # "name.cleaned.png" is what the command line writes beside a plan, not a plan.
        if path.suffix.lower() in PICTURE_TYPES and not path.stem.endswith(".cleaned")
    )
    return {path.stem: path for path in sorted(pictures)}


def walls_file(name: str) -> Path:
    """Where a plan's saved walls live. The command line writes the same file."""
    return PLANS / f"{name}.walls.json"


@app.get("/api/plans")
def list_plans() -> dict:
    """The floor plans and the models the viewer can offer."""
    return {
        "plans": [
            {"name": name, "image": f"/plans/{path.name}", "saved": walls_file(name).exists()}
            for name, path in plan_files().items()
        ],
        "models": [SAVED, *MODELS],
    }


@app.post("/api/plans")
async def add_plan(request: Request, name: str = "plan") -> dict:
    """Save an uploaded picture in plans/ as a PNG. The body is the file itself."""
    data = await request.body()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "That picture is over 25 MB.")
    try:
        picture = Image.open(io.BytesIO(data))
        picture.load()
    except Exception:
        raise HTTPException(400, "That file is not a picture this tool can read.")

    # Keep only safe characters, so the name can never point outside plans/.
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(name).stem).strip("-") or "plan"
    taken = plan_files()
    unique, number = stem, 2
    while unique in taken:
        unique, number = f"{stem}-{number}", number + 1

    picture.convert("RGB").save(PLANS / f"{unique}.png")
    return {"name": unique, "image": f"/plans/{unique}.png"}


class Size(BaseModel):
    width: int
    height: int


class Vertex(BaseModel):
    id: int
    x: float
    y: float


class Edge(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    start: int = Field(alias="from")  # "from" is a Python keyword
    to: int
    type: Literal["exterior", "interior"]


class Walls(BaseModel):
    image: Size
    vertices: list[Vertex]
    edges: list[Edge]


@app.get("/api/plans/{name}/walls")
def saved_walls(name: str) -> dict:
    """The walls saved for a plan, if there are any."""
    if name not in plan_files() or not walls_file(name).exists():
        raise HTTPException(404, f"No saved walls for '{name}'.")
    return json.loads(walls_file(name).read_text(encoding="utf-8"))


@app.put("/api/plans/{name}/walls")
def save_walls(name: str, walls: Walls) -> dict:
    """Keep the edited walls beside the plan's picture."""
    if name not in plan_files():
        raise HTTPException(404, f"No plan called '{name}'.")
    corners = {vertex.id for vertex in walls.vertices}
    if any(edge.start not in corners or edge.to not in corners for edge in walls.edges):
        raise HTTPException(400, "A wall points at a corner that is not in the file.")
    walls_file(name).write_text(json.dumps(walls.model_dump(by_alias=True), indent=2), encoding="utf-8")
    return {"saved": f"plans/{walls_file(name).name}"}


class TraceRequest(BaseModel):
    plan: str
    model: str = SAVED


@app.post("/api/trace")
def trace_plan(request: TraceRequest) -> dict:
    """Trace one floor plan and return the walls plus the in-between pictures."""
    # Only accept names from our own list, so a request can never make the
    # server open some other file on the computer.
    plans = plan_files()
    if request.plan not in plans:
        raise HTTPException(404, f"No plan called '{request.plan}'.")

    cleaned = None  # None means "ask the image model"
    model = request.model
    if model == SAVED:
        saved_file = PLANS / "cleaned" / f"{request.plan}.png"
        if not saved_file.exists():
            raise HTTPException(404, "No saved result for this plan. Pick a model.")
        cleaned = Image.open(saved_file)
        model = DEFAULT_MODEL  # ignored, because a cleaned drawing is supplied

    try:
        image_bytes = plans[request.plan].read_bytes()
        result = run(image_bytes, model, cleaned)
    except CleanError as error:
        raise HTTPException(502, str(error))

    # The skeleton is a True/False grid. Turn it into a picture: black lines on white.
    skeleton_picture = Image.fromarray(np.where(result["skeleton"], 0, 255).astype(np.uint8))

    return {
        "width": result["width"],
        "height": result["height"],
        "closed": result["closed"],
        "graph": result["graph"],
        "cleaned": as_data_url(result["cleaned"]),
        "skeleton": as_data_url(skeleton_picture),
    }


def as_data_url(image: Image.Image) -> str:
    """Pack an image into text the browser can show directly in an <img>."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


# Files the browser asks for by address. The viewer is mounted last
# because "/" matches everything.
app.mount("/plans", StaticFiles(directory=PLANS), name="plans")
app.mount("/", StaticFiles(directory=ROOT / "viewer", html=True), name="viewer")

"""Runs the tracing stages in order.

    floor plan -> clean -> skeleton -> straighten -> classify -> tidy -> wall graph

`trace` runs everything after the clean stage. `run` does the lot.

Each stage lives in its own file and knows nothing about the others. This
file is the only place that knows the order.
"""
import io

from PIL import Image

from tracer.clean import DEFAULT_MODEL, clean
from tracer.classify import classify, exterior_is_closed
from tracer.skeleton import trace_skeleton
from tracer.straighten import straighten
from tracer.tidy import tidy


def scale_graph(graph: dict, scale_x: float, scale_y: float) -> dict:
    """Return a copy of the graph with every vertex position multiplied."""
    vertices = [
        {**v, "x": v["x"] * scale_x, "y": v["y"] * scale_y}
        for v in graph["vertices"]
    ]
    return {"vertices": vertices, "edges": graph["edges"]}


def trace(cleaned: Image.Image, original_size: tuple[int, int] | None = None) -> dict:
    """Turn a cleaned drawing into a wall graph.

    `original_size` is the (width, height) of the floor plan the user gave
    us. The image model often returns the cleaned drawing at a different
    size, so the finished graph is scaled to fit the original.

    Returns the finished graph and every step along the way, so the viewer
    can show how the result was reached.
    """
    raw_graph, skeleton = trace_skeleton(cleaned)
    straight = straighten(raw_graph)
    classified = classify(straight, cleaned)
    graph = tidy(classified)

    # Everything above worked in the cleaned drawing's pixels, because the
    # stages read that drawing and their distance limits are in its pixels.
    # Only now, at the end, move the result onto the original image.
    width, height = original_size or cleaned.size
    graph = scale_graph(graph, width / cleaned.width, height / cleaned.height)

    return {
        "width": width,
        "height": height,
        "skeleton": skeleton,
        "raw_graph": raw_graph,
        "straight_graph": straight,
        "graph": graph,
        "closed": exterior_is_closed(graph),
    }


def run(image_bytes: bytes, model: str = DEFAULT_MODEL, cleaned: Image.Image | None = None) -> dict:
    """The whole job: floor plan image in, wall graph out.

    Pass `cleaned` to reuse a drawing that was cleaned earlier. Then the
    image model is not called, so no API key is needed.
    """
    original = Image.open(io.BytesIO(image_bytes))
    if cleaned is None:
        cleaned = clean(image_bytes, model)
    result = trace(cleaned, original.size)
    result["cleaned"] = cleaned
    return result

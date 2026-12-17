"""Stage 4: label each edge "exterior" or "interior".

Input:  the wall graph from the straighten stage, plus the cleaned drawing
        it was traced from (black and red walls on white).
Output: the same graph, with a "type" added to every edge.

The idea: an exterior wall is a wall you can reach from outside the
building. So:
  1. Pour "water" in at the edge of the image and let it spread across
     everything that is not a black wall. Whatever gets wet is outside.
  2. For every pixel, measure how far it is from the nearest wet pixel.
  3. Look at the middle of each edge:
       - on a red pixel            -> interior (the model said so)
       - close to the outside      -> exterior
       - far from the outside      -> interior (a black wall deep inside)
"""
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from skimage.morphology import closing, disk
from skimage.segmentation import flood

from tracer.skeleton import on_white


def colour_masks(image: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """Return (black, red): two True/False arrays the size of the image."""
    rgb = np.asarray(on_white(image)).astype(int)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    black = (r < 100) & (g < 100) & (b < 100)
    red = (r > 128) & (g < 100) & (b < 100)
    return black, red


def outside_mask(black: np.ndarray, heal: int = 2) -> np.ndarray:
    """Return a True/False array, True where the pixel is outside the building."""
    # Close hairline gaps in the black walls first, so a one- or two-pixel
    # break in the outline does not let the water leak into the building.
    walls = closing(black, disk(heal)) if heal > 0 else black
    open_space = ~walls

    # Add a one-pixel white frame around the image. This guarantees the
    # water has somewhere to start, even if a wall touches the image edge.
    framed = np.pad(open_space, 1, constant_values=True)
    wet = flood(framed.astype(np.uint8), (0, 0), connectivity=1)
    return wet[1:-1, 1:-1]  # take the frame off again


def classify(graph: dict, image: Image.Image, near: float = 25.0) -> dict:
    """Return a copy of the graph with a "type" on every edge.

    `near` is how close (in pixels) the middle of a wall must be to the
    outside to count as exterior. It needs to be more than half the
    thickness of the thickest outer wall.
    """
    black, red = colour_masks(image)
    outside = outside_mask(black)
    # For every pixel: distance to the nearest outside pixel (0 if outside).
    distance_to_outside = distance_transform_edt(~outside)

    height, width = black.shape
    position = {v["id"]: v for v in graph["vertices"]}

    edges = []
    for edge in graph["edges"]:
        a, b = position[edge["from"]], position[edge["to"]]
        # Middle of the edge, as a pixel. Arrays are indexed [row, column],
        # which is [y, x].
        col = min(max(round((a["x"] + b["x"]) / 2), 0), width - 1)
        row = min(max(round((a["y"] + b["y"]) / 2), 0), height - 1)

        if red[row, col]:
            kind = "interior"
        elif distance_to_outside[row, col] < near:
            kind = "exterior"
        else:
            kind = "interior"
        edges.append({**edge, "type": kind})

    return {"vertices": graph["vertices"], "edges": edges}


def exterior_is_closed(graph: dict) -> bool:
    """True if the exterior walls form closed loops with no loose ends.

    In a closed loop every corner has at least two exterior walls meeting
    at it. A vertex with only one is a loose end: a gap in the outline.
    """
    count = {}
    for edge in graph["edges"]:
        if edge.get("type") == "exterior":
            count[edge["from"]] = count.get(edge["from"], 0) + 1
            count[edge["to"]] = count.get(edge["to"], 0) + 1
    return bool(count) and all(n >= 2 for n in count.values())

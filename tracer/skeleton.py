"""Stage 2: wall drawing -> centreline graph.

Input:  the cleaned drawing (walls in black or red on a white background).
Output: a "raw graph" that still follows the pixels:

    {
      "nodes": [{"id": 0, "x": 110.0, "y": 22.0}, ...],
      "paths": [{"from": 0, "to": 1, "points": [[x, y], [x, y], ...]}, ...]
    }

A node is a junction (three or more walls meet) or a dead end.
A path is the run of centreline pixels between two nodes. Corners are not
nodes yet: a path can bend. The next stage (straighten) finds the corners.

Steps:
  1. wall_mask    every pixel becomes True (wall) or False (not wall)
  2. skeletonize  thin each wall down to a line one pixel wide
  3. build_graph  walk the thin lines and record nodes and paths
"""
import numpy as np
import sknw
from PIL import Image
from skimage.morphology import skeletonize


def on_white(image: Image.Image) -> Image.Image:
    """Return the image as plain RGB, with any transparency turned white.

    Without this, transparent areas would turn black and look like one
    giant wall.
    """
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        white = Image.new("RGBA", rgba.size, "white")
        image = Image.alpha_composite(white, rgba)
    return image.convert("RGB")


def wall_mask(image: Image.Image) -> np.ndarray:
    """Return a True/False array, True where the pixel is part of a wall.

    Black and red both count as wall here. Which colour a wall was only
    matters later, in the classify stage.
    """
    # "L" is greyscale, 0 (black) to 255 (white). Pure red comes out as 76,
    # so "darker than the midpoint" catches both wall colours.
    grey = np.asarray(on_white(image).convert("L"))
    return grey < 128


def build_graph(skeleton: np.ndarray) -> dict:
    """Turn a one-pixel-wide skeleton into nodes and paths."""
    # multi=True matters. Two junctions are often joined by more than one
    # wall (a rectangle with one dividing wall has three walls between the
    # same two junctions). Without it only one of those walls is kept.
    graph = sknw.build_sknw(skeleton.astype(np.uint8), multi=True)

    nodes = []
    for node_id in graph.nodes():
        # sknw stores positions as (row, column), which is (y, x).
        row, col = graph.nodes[node_id]["o"]
        nodes.append({"id": int(node_id), "x": float(col), "y": float(row)})

    paths = []
    for start, end, key in graph.edges(keys=True):
        pixels = graph[start][end][key]["pts"]
        points = [[float(col), float(row)] for row, col in pixels]
        points = _run_from_start(points, graph.nodes[start]["o"])
        paths.append({"from": int(start), "to": int(end), "points": points})

    return {"nodes": nodes, "paths": paths}


def _run_from_start(points: list, start_row_col) -> list:
    """Make sure a path's points begin at its "from" node, not its "to" node.

    sknw does not promise a direction, and later stages rely on one.
    """
    start_y, start_x = start_row_col

    def distance_to_start(point):
        return (point[0] - start_x) ** 2 + (point[1] - start_y) ** 2

    if distance_to_start(points[-1]) < distance_to_start(points[0]):
        points.reverse()
    return points


def trace_skeleton(image: Image.Image) -> tuple[dict, np.ndarray]:
    """Run the whole stage. Returns (raw_graph, skeleton).

    The skeleton array is returned too so the viewer can show it.
    """
    mask = wall_mask(image)
    skeleton = skeletonize(mask)
    if not skeleton.any():
        return {"nodes": [], "paths": []}, skeleton
    return build_graph(skeleton), skeleton

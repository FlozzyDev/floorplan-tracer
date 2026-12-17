"""Stage 6: write the finished wall graph out as JSON and as SVG.

JSON is the data other software reads. SVG is a picture of the same data
that opens in a browser or a drawing program.
"""
import json

COLOURS = {"exterior": "#000000", "interior": "#cc0000"}


def to_json(graph: dict, width: int, height: int) -> str:
    """Return the wall graph as JSON text.

    `width` and `height` are the size of the image the coordinates refer
    to, so whoever reads the file knows the scale.
    """
    document = {
        "image": {"width": width, "height": height},
        "vertices": [
            {"id": v["id"], "x": round(v["x"], 1), "y": round(v["y"], 1)}
            for v in graph["vertices"]
        ],
        "edges": [
            {"id": e["id"], "from": e["from"], "to": e["to"], "type": e["type"]}
            for e in graph["edges"]
        ],
    }
    return json.dumps(document, indent=2)


def to_svg(graph: dict, width: int, height: int) -> str:
    """Return the wall graph as an SVG drawing, one <line> per wall."""
    position = {v["id"]: v for v in graph["vertices"]}

    lines = []
    for edge in graph["edges"]:
        a, b = position[edge["from"]], position[edge["to"]]
        lines.append(
            f'  <line x1="{a["x"]:.1f}" y1="{a["y"]:.1f}" '
            f'x2="{b["x"]:.1f}" y2="{b["y"]:.1f}" '
            f'stroke="{COLOURS[edge["type"]]}" class="{edge["type"]}"/>'
        )

    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            'stroke-width="3" stroke-linecap="round">',
            f'  <rect width="{width}" height="{height}" fill="white"/>',
            *lines,
            "</svg>",
        ]
    )

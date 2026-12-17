"""Draws the two example floor plans in this folder.

This is not part of the tracer. It exists so the examples are our own
drawings, free to share. Run it again to recreate them:

    python plans/draw_plans.py

Each plan is drawn the way real plans look: thick walls, door openings
with swing arcs, windows, furniture, room names and a dimension line.
All of that clutter is what the clean stage has to remove.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
WALL = 12        # wall thickness in pixels
DOOR = 70        # width of a door opening
GREY = "#8a8a8a"
FONT = ImageFont.load_default(size=22)
SMALL = ImageFont.load_default(size=15)


class Plan:
    def __init__(self, width: int, height: int):
        self.image = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.image)

    def wall(self, x1, y1, x2, y2):
        self.draw.line([x1, y1, x2, y2], fill="black", width=WALL)
        # Square off the ends so corners meet cleanly.
        half = WALL // 2
        for x, y in ((x1, y1), (x2, y2)):
            self.draw.rectangle([x - half, y - half, x + half, y + half], fill="black")

    def door(self, x, y, horizontal: bool):
        """Cut an opening in a wall at (x, y) and draw the door and its swing."""
        half = WALL // 2 + 1
        if horizontal:  # the wall runs left to right
            self.draw.rectangle([x, y - half, x + DOOR, y + half], fill="white")
            self.draw.line([x, y, x, y + DOOR], fill=GREY, width=3)
            self.draw.arc([x - DOOR, y - DOOR, x + DOOR, y + DOOR], 0, 90, fill=GREY, width=2)
        else:           # the wall runs top to bottom
            self.draw.rectangle([x - half, y, x + half, y + DOOR], fill="white")
            self.draw.line([x, y, x + DOOR, y], fill=GREY, width=3)
            self.draw.arc([x - DOOR, y - DOOR, x + DOOR, y + DOOR], 0, 90, fill=GREY, width=2)

    def window(self, x1, y1, x2, y2):
        """A window: the wall is drawn as a thin white strip with outlines."""
        half = WALL // 2
        box = [min(x1, x2) - (half if x1 == x2 else 0), min(y1, y2) - (half if y1 == y2 else 0),
               max(x1, x2) + (half if x1 == x2 else 0), max(y1, y2) + (half if y1 == y2 else 0)]
        self.draw.rectangle(box, fill="white", outline="black", width=2)
        self.draw.line([x1, y1, x2, y2], fill="black", width=2)

    def label(self, x, y, text):
        self.draw.text((x, y), text, fill="black", font=FONT, anchor="mm")

    def furniture(self, x1, y1, x2, y2, round_shape=False):
        shape = self.draw.ellipse if round_shape else self.draw.rectangle
        shape([x1, y1, x2, y2], outline=GREY, width=3)

    def dimension(self, x1, x2, y, text):
        self.draw.line([x1, y, x2, y], fill=GREY, width=2)
        for x in (x1, x2):
            self.draw.line([x, y - 8, x, y + 8], fill=GREY, width=2)
        self.draw.text(((x1 + x2) / 2, y - 14), text, fill=GREY, font=SMALL, anchor="mm")

    def save(self, name: str):
        self.image.save(HERE / name)
        print("wrote", name)


def apartment():
    p = Plan(1000, 720)
    # outline
    p.wall(80, 100, 920, 100); p.wall(920, 100, 920, 640)
    p.wall(920, 640, 80, 640); p.wall(80, 640, 80, 100)
    # interior walls
    p.wall(420, 100, 420, 640)   # living room | bedroom side
    p.wall(420, 400, 920, 400)   # bedroom above, kitchen and bath below
    p.wall(700, 400, 700, 640)   # kitchen | bath
    # doors and windows
    p.door(200, 640, horizontal=True)    # front door
    p.door(420, 220, horizontal=False)   # to bedroom
    p.door(420, 480, horizontal=False)   # to kitchen
    p.door(700, 500, horizontal=False)   # to bath
    p.window(180, 100, 330, 100); p.window(560, 100, 780, 100); p.window(920, 180, 920, 320)
    # clutter
    p.label(250, 300, "LIVING ROOM"); p.label(670, 180, "BEDROOM")
    p.label(560, 600, "KITCHEN"); p.label(810, 440, "BATH")
    p.furniture(560, 230, 760, 370)                    # bed
    p.furniture(110, 400, 180, 590)                    # sofa
    p.furniture(220, 440, 330, 550, round_shape=True)  # table
    p.furniture(840, 560, 900, 620, round_shape=True)  # basin
    p.dimension(80, 920, 50, "8.40 m")
    p.save("apartment.png")


def office():
    p = Plan(1200, 800)
    p.wall(80, 100, 1120, 100); p.wall(1120, 100, 1120, 700)
    p.wall(1120, 700, 80, 700); p.wall(80, 700, 80, 100)
    # a corridor across the middle
    p.wall(80, 350, 1120, 350); p.wall(80, 460, 1120, 460)
    # rooms above the corridor
    for x in (340, 600, 860):
        p.wall(x, 100, x, 350)
    # rooms below the corridor
    for x in (430, 780):
        p.wall(x, 460, x, 700)
    for x in (170, 430, 690, 950):
        p.door(x, 350, horizontal=True)
    for x in (200, 540, 900):
        p.door(x, 460, horizontal=True)
    p.door(80, 370, horizontal=False)  # entrance at the end of the corridor
    for x in (130, 400, 660, 920):
        p.window(x, 100, x + 150, 100)
    for i, x in enumerate((210, 470, 730, 990)):
        p.label(x, 200, f"OFFICE {i + 1}")
        p.furniture(x - 70, 250, x + 70, 310)  # desk
    p.label(255, 620, "MEETING"); p.label(605, 620, "OPEN PLAN"); p.label(950, 620, "STORE")
    p.furniture(300, 530, 410, 595, round_shape=True)
    p.label(600, 405, "CORRIDOR")
    p.dimension(80, 1120, 50, "20.80 m")
    p.save("office.png")


if __name__ == "__main__":
    apartment()
    office()

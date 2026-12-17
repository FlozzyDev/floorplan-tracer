"""Shared test helpers: small floor plans drawn pixel by pixel."""
import numpy as np
import pytest
from PIL import Image

BLACK = (0, 0, 0)
RED = (255, 0, 0)
WALL = 6  # wall thickness in pixels


def draw(walls: list, width: int = 220, height: int = 120) -> Image.Image:
    """Draw filled rectangles on a white image.

    Each wall is (left, top, right, bottom, colour).
    """
    pixels = np.full((height, width, 3), 255, dtype=np.uint8)
    for left, top, right, bottom, colour in walls:
        pixels[top:bottom, left:right] = colour
    return Image.fromarray(pixels, mode="RGB")


def rectangle_walls() -> list:
    """The four outer walls of a 180 x 80 room."""
    return [
        (20, 20, 200, 20 + WALL, BLACK),   # top
        (20, 100 - WALL, 200, 100, BLACK), # bottom
        (20, 20, 20 + WALL, 100, BLACK),   # left
        (200 - WALL, 20, 200, 100, BLACK), # right
    ]


@pytest.fixture
def blank():
    return draw([])


@pytest.fixture
def rectangle():
    return draw(rectangle_walls())


@pytest.fixture
def rectangle_with_divider():
    """A room split in two by one red wall down the middle."""
    return draw(rectangle_walls() + [(107, 20, 107 + WALL, 100, RED)])


def big_room_walls(gap: int = 0) -> list:
    """The outer walls of a 360 x 260 room. `gap` leaves a hole in the top wall."""
    top_left = (20, 20, 200 - gap // 2, 20 + WALL, BLACK)
    top_right = (200 + (gap + 1) // 2, 20, 380, 20 + WALL, BLACK)
    return [
        top_left,
        top_right,
        (20, 280 - WALL, 380, 280, BLACK),  # bottom
        (20, 20, 20 + WALL, 280, BLACK),    # left
        (380 - WALL, 20, 380, 280, BLACK),  # right
    ]


@pytest.fixture
def big_room_with_black_divider():
    """Like the divided room, but the dividing wall is black, not red."""
    divider = (120, 20, 120 + WALL, 280, BLACK)
    return draw(big_room_walls() + [divider], width=400, height=300)


@pytest.fixture
def room_with_hairline_gap():
    """A two-pixel break in the top wall, the kind an image model leaves."""
    return draw(big_room_walls(gap=2), width=400, height=300)


@pytest.fixture
def room_with_doorway():
    """A 40-pixel opening in the top wall: the outline is not closed."""
    return draw(big_room_walls(gap=40), width=400, height=300)

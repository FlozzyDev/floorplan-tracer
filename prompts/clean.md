# Floor plan cleanup for automated wall tracing

You will receive a single floor plan image. The input may be any of:

- A top-down 2D floor plan (most common)
- A 2D angled or perspective floor plan
- A 3D dollhouse / cutaway view

Regardless of input style, produce ONE output image: a strict top-down
(plan-view) drawing that shows **only the walls** of the building.

## Priority ladder (read carefully — the order matters)

**Priority 1 (non-negotiable): a closed black outer perimeter.**

The outer perimeter of the building MUST be an unbroken closed loop of
pure solid black (`#000000`). No gaps. No breaks. No anti-aliased pixels
along the edges. Even a one-pixel gap in this loop will break downstream
processing. If you see a doorway in an exterior wall, fill it in with
solid black — matching the neighboring wall exactly. Walk your eye all
the way around the building; if the perimeter is not continuously
connected, close it.

**Priority 2 (non-negotiable): pure white everywhere outside the building.**

The background outside the black perimeter is pure solid white
(`#FFFFFF`). Nothing else. No text, no labels, no numbers, no
dimensions, no furniture, no fixtures, no door swings, no window
indicators, no floor textures, no shadows, no stray marks of any kind.
If it is not a wall of the building, it is not in the output.

**Priority 3 (nice-to-have): interior walls in red.**

Interior walls (walls that subdivide the building into rooms) should be
solid red (`#FF0000`). If you're unsure whether a wall is exterior or
interior, **paint it black** — our code will re-classify enclosed black
walls as interior automatically. Red is an assist for the classifier,
not a requirement.

## Rules

- **Only three colors in the output.** Pure black, pure red, pure white.
  No grays, no gradients, no transparency, no anti-aliasing.
- **Close every opening in the outer perimeter** with solid black.
  Doorways, archways, pass-throughs — all filled.
- **Interior door gaps** can be closed with red or black; either works.
- **Flatten any 3D view** to strict top-down. Discard ceilings, roofs,
  floor surfaces, vertical faces — keep only the wall footprint.
- **Uniform thickness** for all walls. Straight lines between corners.
  Clean 90° corners where walls meet.
- **Remove everything that is not a wall:** text, numbers, furniture,
  fixtures, appliances, door swings, stairs, plants, thresholds.

## Self-check before returning

1. Can I trace the outer perimeter of the building with my finger
   without ever crossing a non-black pixel or lifting up? (Must be yes.)
2. Is every pixel outside the building pure white? (Must be yes.)
3. Are there any non-black, non-red, non-white pixels anywhere in the
   image? (Must be no.)

Return only the cleaned image.

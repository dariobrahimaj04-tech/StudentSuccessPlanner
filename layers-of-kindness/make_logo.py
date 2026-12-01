"""
make_logo.py - builds the Layers of Kindness logo as SVG files.

Run it with:   python make_logo.py

An SVG is just a text file that describes shapes, so we can write one from
Python with ordinary strings. The idea behind the logo:

  * A HEART  = kindness
  * cut into THREE STACKED STRIPES = layers of clothing (coat, sweater, shirt)
  * a small SNOWFLAKE = the winter season we are helping people get through

Change the colors or text below, re-run the script, and the logo updates.
"""

import math
from pathlib import Path

# ---- Brand colors (feel free to tweak) -----------------------------------
NAVY = "#1F2A44"      # text + snowflake: a cold winter night
LAYER_COLORS = [      # top stripe -> bottom stripe: warm "clothing" tones
    "#C8472D",        # brick red  (coat)
    "#E2883A",        # orange     (sweater)
    "#F2BE4A",        # gold       (shirt)
]
GAP_COLOR = "#FFFFFF"  # thin white line between the layers

# The heart outline, drawn inside a 100 x 100 box.
# "M" = move to a point, "C" = draw a curve, "Z" = close the shape.
HEART_PATH = (
    "M50 90 C 22 70, 4 52, 4 32 C 4 17, 15 7, 29 7 "
    "C 39 7, 46 13, 50 21 C 54 13, 61 7, 71 7 "
    "C 85 7, 96 17, 96 32 C 96 52, 78 70, 50 90 Z"
)


def heart_with_layers(x: float, y: float, size: float) -> str:
    """Return SVG for the striped heart, placed at (x, y) and `size` wide."""
    scale = size / 100
    stripes = []
    # The heart spans y = 7 to 90. Split that into three equal bands.
    top, bottom = 7, 90
    band = (bottom - top) / len(LAYER_COLORS)
    for i, color in enumerate(LAYER_COLORS):
        stripes.append(
            f'<rect x="0" y="{top + i * band:.1f}" width="100" '
            f'height="{band + 0.5:.1f}" fill="{color}"/>'
        )
    # White lines between stripes make them read as separate "layers".
    gaps = "".join(
        f'<rect x="0" y="{top + i * band - 1.6:.1f}" width="100" height="3.2" '
        f'fill="{GAP_COLOR}"/>'
        for i in range(1, len(LAYER_COLORS))
    )
    return (
        f'<g transform="translate({x} {y}) scale({scale})">'
        f'<clipPath id="heart-clip"><path d="{HEART_PATH}"/></clipPath>'
        f'<g clip-path="url(#heart-clip)">{"".join(stripes)}{gaps}</g>'
        f"</g>"
    )


def snowflake(cx: float, cy: float, r: float, color: str = NAVY) -> str:
    """Six-armed snowflake: one line per arm plus two small 'V' branches."""
    parts = []
    for k in range(6):
        angle = math.radians(k * 60 - 90)
        ex, ey = cx + r * math.cos(angle), cy + r * math.sin(angle)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.2f}" y2="{ey:.2f}"/>')
        # a little branch 60% of the way out each arm
        bx, by = cx + 0.6 * r * math.cos(angle), cy + 0.6 * r * math.sin(angle)
        for side in (-1, 1):
            a2 = angle + side * math.radians(45)
            parts.append(
                f'<line x1="{bx:.2f}" y1="{by:.2f}" '
                f'x2="{bx + 0.3 * r * math.cos(a2):.2f}" '
                f'y2="{by + 0.3 * r * math.sin(a2):.2f}"/>'
            )
    return (
        f'<g stroke="{color}" stroke-width="{r / 6:.2f}" stroke-linecap="round">'
        + "".join(parts) + "</g>"
    )


def svg(width: int, height: int, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" '
        f'aria-label="Layers of Kindness logo">{body}</svg>\n'
    )


FONT = "Georgia, 'Times New Roman', serif"


def build_mark() -> str:
    """Icon only (good for the browser tab, social media avatar)."""
    return svg(120, 120, heart_with_layers(10, 12, 100) + snowflake(96, 20, 12))


def build_full_logo() -> str:
    """Icon + name + tagline, side by side (website header, slides)."""
    body = (
        heart_with_layers(10, 10, 100)
        + snowflake(96, 18, 12)
        + f'<text x="128" y="58" font-family="{FONT}" font-size="40" '
          f'font-weight="700" fill="{NAVY}">Layers of Kindness</text>'
        + f'<text x="130" y="88" font-family="Helvetica, Arial, sans-serif" '
          f'font-size="15" letter-spacing="3" fill="{LAYER_COLORS[0]}">'
          f"WARMTH FOR METRO DETROIT</text>"
    )
    return svg(500, 120, body)


if __name__ == "__main__":
    out = Path(__file__).parent / "static"
    out.mkdir(exist_ok=True)
    (out / "logo.svg").write_text(build_full_logo())
    (out / "logo-mark.svg").write_text(build_mark())
    print("Wrote static/logo.svg and static/logo-mark.svg")

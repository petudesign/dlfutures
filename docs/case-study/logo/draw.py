"""Draws the logo proposals: python3 draw.py -> ehdotukset.svg and pienena.svg"""
from pathlib import Path

NIGHT, BONE, GOOD, BAD = "#0d1412", "#f1e4c8", "#4fe0d0", "#ee6450"
# Each: how lines end, then (what happened, [what could have]) in a box of 100.
MARKS = [
    ("round", "M24 92V42C24 20 38 12 58 12H90", ["M39 92V74C39 60 47 53 60 53H80"], ["M53 92V84"]),
    ("butt", "M20 96V28L36 12H92", ["M35 96V68L49 54H80"], ["M46 96V78"]),
    ("round", "M24 92V24A12 12 0 0 1 36 12H88", ["M40 46H72A8 8 0 0 1 72 62H40V92"], ["M54 76V92"]),
    ("butt", "M20 96V40L48 12H94", ["M20 88L52 56H82"], ["M58 56L76 74"]),
    ("round", "M36 78V36Q36 26 46 26H66", ["M36 52H60"], ["M50 66V78"]),
    ("round", "M14 90L29 28C32 16 40 12 52 12H92", ["M22 60C34 50 44 50 54 50H80"], ["M14 90C30 70 42 76 48 92"]),
]
SOFT = [  # letters as strokes: (path, advance)
    ("M8 96V22Q8 8 22 8H52M8 52H44", 66), ("M0 40V74A22 22 0 0 0 44 74V40M44 74V96", 62),
    ("M10 16V80Q10 96 26 96H32M-4 40H30", 48), ("M0 40V74A22 22 0 0 0 44 74V40M44 74V96", 64),
    ("M0 40V96M0 64Q2 40 26 40", 42), ("M2 68H46A22 28 0 1 0 40 87", 62),
    ("M36 46Q30 40 20 40Q4 40 4 53Q4 66 20 68Q38 70 38 83Q38 96 20 96Q8 96 2 89", 40)]
SHARP = [
    ("M8 96V22L22 8H54M8 52H44", 66), ("M0 40V84L12 96H44M44 40V103", 64),
    ("M8 16V84L20 96H34M-6 40H32", 50), ("M0 40V84L12 96H44M44 40V103", 64),
    ("M0 103V54L14 40H30", 44), ("M2 68H44V54L30 40H16L2 54V82L16 96H44", 62),
    ("M40 40H16L4 50V58L14 68H30L40 78V86L28 96H2", 40)]


def mark(i, mono=False):
    cap, real, could, ended = MARKS[i]
    good, bad = (BONE, BONE) if mono else (GOOD, BAD)
    line = lambda d, color, w: f'<path d="{d}" stroke="{color}" stroke-width="{w}"/>'
    small = i == 4
    parts = [line(d, good, 6) for d in could] + [line(d, bad, 6) for d in ended]
    parts.append(line(real, BONE, 12 if small else 17))
    if small:
        parts.append(f'<rect x="17" y="4" width="66" height="92" rx="10" stroke="{BONE}" stroke-width="5"/>')
    join = "round" if cap == "round" else "miter"
    return f'<g fill="none" stroke-linecap="{cap}" stroke-linejoin="{join}">{"".join(parts)}</g>'


def word(i):
    sharp = MARKS[i][0] == "butt"
    x, out = 0, []
    for d, advance in SHARP if sharp else SOFT:
        out.append(f'<path transform="translate({x})" d="{d}"/>')
        x += advance + 4
    ends = 'stroke-linecap="butt" stroke-linejoin="miter"' if sharp else 'stroke-linecap="round" stroke-linejoin="round"'
    return f'<g fill="none" stroke="{BONE}" stroke-width="14" {ends}>{"".join(out)}</g>'


def sheet():
    cells = [f'<g transform="translate({70 + i % 3 * 620} {270 + i // 3 * 440})"><g transform="scale(1.7)">{mark(i)}</g>'
             f'<g transform="translate(200 46) scale(.76)">{word(i)}</g></g>' for i in range(6)]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080"><rect width="1920" height="1080" fill="{NIGHT}"/>{"".join(cells)}</svg>'


def small():
    """In one colour, and at 32 and 16 pixels."""
    rows = [f'<g transform="translate({40 + i * 150} {y}) scale({s})">{mark(i, mono)}</g>'
            for y, s, mono in ((30, 1, True), (160, .32, False), (220, .16, False)) for i in range(6)]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 260"><rect width="920" height="260" fill="{NIGHT}"/>{"".join(rows)}</svg>'


here = Path(__file__).parent
(here / "ehdotukset.svg").write_text(sheet())
(here / "pienena.svg").write_text(small())

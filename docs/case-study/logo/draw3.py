"""The third round: the lanes (C) as shapes cut to fit each other, not strokes with things on their ends.

Every end that meets the base runs along the base's edge at the same distance."""
from pathlib import Path

NIGHT, BONE, GOOD, BAD = "#0d1412", "#f1e4c8", "#4fe0d0", "#ee6450"
BASE = "M32 90L46 104L32 118L18 104Z"


def shape(d, color):
    return f'<path d="{d}" fill="{color}"/>'


def slit(d, w=2.4):
    return f'<path d="{d}" fill="none" stroke="{NIGHT}" stroke-width="{w}"/>'


ROUND = "M24 92.4V44A38 38 0 0 1 62 6H104L112 14L104 22H62A22 22 0 0 0 40 44V92.4L32 84.4Z"
ROUND_GOOD = "M44 96.4V68A21 21 0 0 1 65 47H88L91.5 50.5L88 54H65A14 14 0 0 0 51 68V103.4Z"
ROUND_BAD = "M55 107.4V88A12.5 12.5 0 0 1 80 88V100L76.5 103.5L73 100V88A5.5 5.5 0 0 0 62 88V114.4Z"
SHARP = "M24 92.4V32L50 6H104L112 14L104 22H56.6L40 38.6V92.4L32 84.4Z"
SHARP_GOOD = "M44 96.4V61L58 47H88L91.5 50.5L88 54H60.9L51 63.9V103.4Z"
SHARP_BAD = "M55 107.4V85L64 76H71L80 85V100L76.5 103.5L73 100V87.9L68.1 83H66.9L62 87.9V114.4Z"


def round_inline(g, b):
    return (shape(ROUND, BONE) + slit("M32 77V44A30 30 0 0 1 62 14H101") + shape(BASE, BONE)
            + shape(ROUND_GOOD, g) + shape(ROUND_BAD, b))


def sharp_inline(g, b):
    return (shape(SHARP, BONE) + slit("M32 77V35.3L53.3 14H101") + shape(BASE, BONE)
            + shape(SHARP_GOOD, g) + shape(SHARP_BAD, b))


def tapered(g, b):  # the ways leave as a hair and grow
    return (shape("M25.5 92.4C25.5 80 24 62 24 46C24 20 38 6 66 6H103L112 14L103 22H68C48 22 40 30 40 48C40 64 38.5 80 38.5 92.4L32 86Z", BONE)
            + shape(BASE, BONE) + shape("M42 94C42 62 54 45 86 45L92 50L86 55C60 55 48 67 42 94Z", g)
            + shape("M46 98.5C54 80 74 80 80 104L76 111L71 107C67 92 58 90 46 98.5Z", b))


def sharp_solid(g, b):  # no slit, and the base is open: for small sizes
    return (shape(SHARP, BONE) + shape(BASE + "M32 98L26 104L32 110L38 104Z", BONE).replace("<path", '<path fill-rule="evenodd"')
            + shape(SHARP_GOOD, g) + shape("M55 107.4V80H62V114.4Z", b))


MARKS = [round_inline, sharp_inline, tapered, sharp_solid]


def picture(cells, width, height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="{NIGHT}"/>{"".join(cells)}</svg>'


if __name__ == "__main__":
    cells = [f'<g transform="translate({40 + i * 380} 40) scale(2.7)">{m(GOOD, BAD)}</g>' for i, m in enumerate(MARKS)]
    for shift, y, s, colors in ((40, 400, 0.9, (BONE, BONE)), (190, 440, 0.32, (GOOD, BAD)), (260, 447, 0.18, (GOOD, BAD))):
        cells += [f'<g transform="translate({40 + i * 380 + shift - 40} {y}) scale({s})">{m(*colors)}</g>' for i, m in enumerate(MARKS)]
    (Path(__file__).parent / "ehdotukset-3.svg").write_text(picture(cells, 1540, 540))

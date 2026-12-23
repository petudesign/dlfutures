"""The second round: an F that comes out of the site's own graph and of the game's lanes."""
from pathlib import Path

NIGHT, BONE, GOOD, BAD = "#0d1412", "#f1e4c8", "#4fe0d0", "#ee6450"


def dot(x, y, r, color):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def diamond(x, y, r, color, hollow=False):
    look = f'fill="{NIGHT}" stroke="{color}" stroke-width="4"' if hollow else f'fill="{color}"'
    return f'<path d="M{x} {y - r}l{r} {r}l{-r} {r}l{-r} {-r}z" {look}/>'


def line(d, color, w):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


def graph(g, b):  # the front page's graph: past, fork, what happened, what could have
    ways = [("M24 82C42 80 46 50 64 49C76 48 80 47 90 47", g, 90, 47), ("M24 82C46 82 52 64 74 62", g, 74, 62),
            ("M24 82C36 68 50 80 60 100", b, 60, 100), ("M24 82C32 76 38 88 42 100", b, 42, 100)]
    return "".join(line(d, c, 4) + dot(x, y, 5, c) for d, c, x, y in ways) + line(
        "M4 92C12 91 15 84 24 82C31 48 30 13 46 13C58 13 62 25 76 23C90 21 94 12 106 8", BONE, 10) + dot(24, 82, 9, BONE)


def fountain(g, b):  # every way leaves the same point, and falls off sooner or later
    ways = [("M20 98C22 62 36 47 58 46H88", g, 88, 46), ("M20 98C24 72 40 60 58 60H72", g, 72, 60),
            ("M20 98C26 74 44 66 56 82C59 87 60 92 61 98", b, 61, 98), ("M20 98C25 82 36 78 41 90C42 93 43 96 43 98", b, 43, 98)]
    return "".join(line(d, c, 4) + dot(x, y, 5, c) for d, c, x, y in ways) + line(
        "M20 98C20 44 22 12 60 12H104", BONE, 11) + dot(20, 98, 9, BONE)


def lanes(g, b):  # as on the map: lanes from the base, a diamond where a guardian stands
    return (line("M24 90C24 62 36 50 54 50H84", g, 5) + line("M24 90C40 88 50 92 58 104", b, 5)
            + line("M24 90V44C24 22 34 12 54 12H100", BONE, 10) + diamond(84, 50, 9, g) + diamond(58, 103, 8, b)
            + diamond(100, 12, 11, BONE) + diamond(24, 92, 13, BONE, True))


def fan(g, b):  # today's mark turned upright, with ends of its own
    return (line("M22 78C40 76 44 48 62 48H86", g, 6) + line("M22 78C36 74 46 82 52 100", b, 6)
            + line("M2 86C10 85 14 80 22 78C29 44 28 12 50 12H102", BONE, 12)
            + dot(86, 48, 7, g) + dot(52, 100, 7, b) + dot(22, 78, 11, BONE))


MARKS = [graph, fountain, lanes, fan]


def picture(cells, width, height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="{NIGHT}"/>{"".join(cells)}</svg>'


cells = [f'<g transform="translate({60 + i * 380} 60) scale(2.5)">{m(GOOD, BAD)}</g>' for i, m in enumerate(MARKS)]
for y, s, colors in ((390, 0.9, (BONE, BONE)), (430, 0.32, (GOOD, BAD)), (437, 0.16, (GOOD, BAD))):
    shift = {0.9: 0, 0.32: 150, 0.16: 230}[s]
    cells += [f'<g transform="translate({60 + i * 380 + shift} {y}) scale({s})">{m(*colors)}</g>' for i, m in enumerate(MARKS)]
(Path(__file__).parent / "ehdotukset-2.svg").write_text(picture(cells, 1540, 540))

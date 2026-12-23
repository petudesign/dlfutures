"""The fifth round: modern. Heavy, few parts, no ornament, and the site's own sans beside it."""
import base64
from pathlib import Path

NIGHT, BONE, GOOD, BAD = "#0d1412", "#f1e4c8", "#4fe0d0", "#ee6450"


def shape(d, color):
    return f'<path d="{d}" fill="{color}"/>'


def line(d, color, w, cap="butt"):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="{cap}"/>'


def lanes(g, b, _=0):  # three lanes side by side; each turns off at its own height
    return (line("M17 90V38A24 24 0 0 1 41 14H90", BONE, 14) + line("M36 90V66A16 16 0 0 1 52 50H76", g, 14)
            + line("M55 90V73", b, 14))


def branch(g, b, _=0):  # one line that forks, and one way that ended at once
    return (line("M20 88C20 62 34 52 54 52H74", g, 15, "round") + line("M20 88V40A26 26 0 0 1 46 14H86", NIGHT, 25)
            + line("M20 88V40A26 26 0 0 1 46 14H86", BONE, 15, "round") + f'<circle cx="54" cy="84" r="9" fill="{b}"/>')


def tile(g, b, _=0):  # an app icon: the lines are cut out of it
    return (f'<rect x="4" y="4" width="92" height="92" rx="22" fill="{BONE}"/>' + line("M34 96V46A20 20 0 0 1 54 26H96", NIGHT, 13)
            + line("M34 82C34 66 44 56 60 56H76", NIGHT, 13))


def bars(g, b, _=0):  # no stem: three odds, and the eye makes the letter
    return shape("M22 8H96L90 32H16Z", BONE) + shape("M14 40H74L68 64H8Z", g) + shape("M6 72H36L30 96H0Z", b)


MARKS = [lanes, branch, tile, bars]


def picture(cells, width, height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="{NIGHT}"/>{"".join(cells)}</svg>'


def text(x, y, size, words="Futures"):
    return f'<text x="{x}" y="{y}" font-family="Barlow, sans-serif" font-weight="600" font-size="{size}" letter-spacing="{-size * .01}" fill="{BONE}">{words}</text>'


if __name__ == "__main__":
    cells = []
    for i, m in enumerate(MARKS):
        x = 60 + i * 380
        cells += [text(x, 40, 20, str(i + 1)), f'<g transform="translate({x} 70) scale(2.3)">{m(GOOD, BAD)}</g>',
                  f'<g transform="translate({x} 370) scale(.56)">{m(GOOD, BAD)}</g>', text(x + 72, 416, 50),
                  f'<g transform="translate({x} 480) scale(.56)">{m(BONE, BONE)}</g>',
                  f'<g transform="translate({x + 90} 492) scale(.32)">{m(GOOD, BAD)}</g>',
                  f'<g transform="translate({x + 150} 500) scale(.16)">{m(GOOD, BAD)}</g>']
    here = Path(__file__).parent
    font = base64.b64encode((here / "../../../web/fonts/Barlow-600-latin.woff2").read_bytes()).decode()
    cells.insert(0, f'<style>@font-face{{font-family:Barlow;font-weight:600;src:url(data:font/woff2;base64,{font})}}</style>')
    (here / "ehdotukset-5.svg").write_text(picture(cells, 1540, 570))

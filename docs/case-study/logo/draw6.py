"""The sixth round: the three lanes with one shared centre for their curves, so the gap never changes.

As with a card inside a card: inner radius = outer radius - the distance between them."""
import base64
from pathlib import Path

from draw5 import BAD, BONE, GOOD, line, picture, text
from draw5 import lanes as before


def lanes(width, gap, inner, ends, bottom, red_top):
    """`inner` is the inside radius of the teal lane; every other radius follows from it."""
    pitch = width + gap
    left = top = 6 + width / 2
    radius = inner + width / 2 + pitch

    def draw(g, b):
        parts = []
        for i, (color, end) in enumerate(((BONE, ends[0]), (g, ends[1]))):
            x, y, r = left + i * pitch, top + i * pitch, radius - i * pitch
            parts.append(line(f"M{x} {bottom}V{y + r}A{r} {r} 0 0 1 {x + r} {y}H{end}", color, width))
        x = left + 2 * pitch
        return "".join(parts) + line(f"M{x} {bottom}V{red_top}", b, width)

    return draw


MARKS = [before, lanes(14, 6, 10, (92, 72), 90, 66), lanes(14, 10, 8, (94, 76), 88, 68), lanes(15, 8, 4, (92, 74), 88, 66)]
NAMES = ["Before", "A", "B", "C"]

if __name__ == "__main__":
    here = Path(__file__).parent
    font = base64.b64encode((here / "../../../web/fonts/Barlow-600-latin.woff2").read_bytes()).decode()
    cells = [f'<style>@font-face{{font-family:Barlow;font-weight:600;src:url(data:font/woff2;base64,{font})}}</style>']
    for i, m in enumerate(MARKS):
        x = 60 + i * 380
        cells += [text(x, 40, 20, NAMES[i]), f'<g transform="translate({x} 70) scale(2.3)">{m(GOOD, BAD)}</g>',
                  f'<g transform="translate({x} 370) scale(.56)">{m(GOOD, BAD)}</g>', text(x + 70, 416, 50),
                  f'<g transform="translate({x} 480) scale(.56)">{m(BONE, BONE)}</g>',
                  f'<g transform="translate({x + 90} 492) scale(.32)">{m(GOOD, BAD)}</g>',
                  f'<g transform="translate({x + 150} 500) scale(.16)">{m(GOOD, BAD)}</g>']
    (here / "ehdotukset-6.svg").write_text(picture(cells, 1540, 570))

"""The pick of the third round: ways that leave as a hair and grow, with an engraved line when large."""
import json
from pathlib import Path

from draw3 import BAD, BASE, BONE, GOOD, picture, shape, slit

STEM = "M25 92.4C25 78 24 62 24 46C24 20 38 6 66 6H103L111 14L103 22H68C48 22 40 30 40 48C40 64 39 78 39 92.4L32 85.4Z"
WON = "M42.5 94C43 63 56 46 86 46L90 50L86 54C61 54 49 67 42.5 94Z"
LOST = "M46.5 98.5C54 84 70 83 77 105L72.4 110.4L69.5 107C64 92 56 90 46.5 98.5Z"
GROOVE = "M32 77C32 68 32 58 32 47C32 25 43 14 67 14H100"


def mark(good, bad, groove=True):
    return shape(STEM, BONE) + (slit(GROOVE, 2.2) if groove else "") + shape(BASE, BONE) + shape(WON, good) + shape(LOST, bad)


if __name__ == "__main__":
    here = Path(__file__).parent
    cells = [f'<g transform="translate(60 40) scale(3.6)">{mark(GOOD, BAD)}</g>',
             f'<g transform="translate(560 40) scale(3.6)">{mark(BONE, BONE)}</g>',
             f'<g transform="translate(1080 60) scale(.8)">{mark(GOOD, BAD)}</g>',
             f'<g transform="translate(1080 200) scale(.32)">{mark(GOOD, BAD, False)}</g>',
             f'<g transform="translate(1080 290) scale(.16)">{mark(GOOD, BAD, False)}</g>']
    (here / "ehdotus-4.svg").write_text(picture(cells, 1260, 520))
    print(json.dumps(mark(GOOD, BAD, False)))

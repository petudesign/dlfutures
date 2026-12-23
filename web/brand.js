// The mark: three lanes that leave side by side, and an F. The longest is what happened, the others could have.
import { draw } from "./page.js";

/** Both curves have the same centre, so that the gap between them never changes. */
const LANES = [
  { kind: "real", d: "M13 88V52A39 39 0 0 1 52 13H94", ms: 1100 },
  { kind: "won", d: "M37 88V52A15 15 0 0 1 52 37H76", ms: 660 },
  { kind: "lost", d: "M61 88V68", ms: 220 },
];

export function mark() {
  return draw("svg", { class: "mark", viewBox: "6 6 88 82", "aria-hidden": "true" },
    ...LANES.map(({ kind, d, ms }) => draw("path", { class: kind, d, pathLength: 1, style: `--ms: ${ms}ms` })));
}

for (const brand of globalThis.document?.querySelectorAll(".brand") ?? []) brand.prepend(mark());

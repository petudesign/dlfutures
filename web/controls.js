// Playing, pausing and seeking. Knows nothing about what is drawn.

const SKIP_MS = 1000;

export function attachControls(options) {
  const { canvas, end, draw, from, paused, broadcast, stops, describe, seek, moved } = options;
  const panel = document.querySelector("#controls");
  const [button, faster] = panel.querySelectorAll("button");
  const slider = panel.querySelector("input");
  const clock = panel.querySelector("output");
  let wall = from;
  let playing = broadcast || !paused;
  let previous;
  let speed = 1;

  function show() {
    draw(wall);
    if (broadcast) return;
    slider.value = Math.min(wall, end);
    const text = describe(Math.min(wall, end));
    if (clock.textContent !== text) clock.textContent = text;
    slider.setAttribute("aria-valuetext", text);
    moved?.(wall);
  }

  function frame(time) {
    if (!playing) return;
    // A tab that was hidden goes on from where it was, instead of jumping ahead.
    wall += Math.min(time - (previous ?? time), 100) * speed;
    previous = time;
    if (wall >= end) {
      wall = end;
      play(false);
    }
    show();
    requestAnimationFrame(frame);
  }

  function play(on) {
    const starting = on && !playing;
    playing = on;
    button.textContent = on ? "Pause" : "Play";
    if (!starting) return;
    if (wall >= end) wall = 0;
    previous = undefined;
    requestAnimationFrame(frame);
  }

  function go(to) {
    wall = Math.min(Math.max(to, 0), end);
    show();
  }

  show();
  if (playing) requestAnimationFrame(frame);
  if (broadcast) return null;

  panel.hidden = false;
  slider.max = end;
  play(playing);
  show();
  button.addEventListener("click", () => play(!playing));
  faster.addEventListener("click", () => {
    speed = speed === 1 ? 2 : 1;
    faster.setAttribute("aria-pressed", speed === 2);
  });
  slider.addEventListener("input", () => go(Number(slider.value)));
  canvas.addEventListener("click", (event) => go(seek(event)));
  for (const { name, wall: at } of stops) {
    const stop = document.createElement("button");
    stop.textContent = name;
    stop.addEventListener("click", () => {
      play(false);
      go(at);
    });
    panel.querySelector("#stops").append(stop);
  }
  addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -SKIP_MS, ArrowRight: SKIP_MS }[event.key];
    if (step) go(wall + step);
    // On a button the space bar already presses that button.
    else if (event.key === " " && event.target.tagName !== "BUTTON") play(!playing);
    else return;
    event.preventDefault();
  });
  return { go, play };
}

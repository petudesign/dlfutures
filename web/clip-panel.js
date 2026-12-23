// Choosing a clip and telling which moment of the match it shows.
import { leadBy, momentsOf, readClock, recall, remember, spanOf, spanText } from "./clip.js";
import { DATA, make } from "./page.js";
import { clockText } from "./timeline.js";

const NUDGE = 0.5; // seconds

export function attachClip({ match, me, clock, setSpeed }) {
  const find = (selector) => document.querySelector(selector);
  const [watch, video, file, trouble] = [find("#watch"), find("#clip video"), find("#clip-file"), find("#clip-trouble")];
  const [typed, typedTrouble, tie] = [find("#typed input"), find("#typed-trouble"), find("#tie")];
  let source = null;
  let chosen = null;
  let address = null;

  /** "none", "syncing" or "synced": what the page shows follows from this. */
  const show = (state) => {
    watch.dataset.clip = state;
    find("#add-clip").hidden = state !== "none";
  };

  function untie() {
    clock.lead(null);
    source?.release();
    source = null;
  }

  function tell() {
    find("#tied").textContent = spanText(spanOf(source.offset, video.duration, match.duration_s));
  }

  /** The clip begins `offset` seconds into the match. */
  function tieTo(offset) {
    untie();
    source = leadBy(video, { offset, end: match.duration_s }, clock);
    show("synced");
    setSpeed(1); // a clip is watched as it was played
    clock.lead(source);
    clock.hear();
    remember(chosen, match.match_id, offset);
    tell();
  }

  function nudge(by) {
    source.offset += by;
    remember(chosen, match.match_id, source.offset);
    clock.hear();
    tell();
  }

  function choose(picked) {
    if (!picked) return;
    untie();
    if (address) URL.revokeObjectURL(address);
    [chosen, address] = [picked, URL.createObjectURL(picked)];
    trouble.textContent = typedTrouble.textContent = "";
    video.src = address;
    show("syncing");
    tie.scrollTop = 0;
  }

  function remove() {
    untie();
    video.removeAttribute("src");
    video.load();
    if (address) URL.revokeObjectURL(address);
    [chosen, address] = [null, null];
    file.value = "";
    show("none");
  }

  video.addEventListener("loadedmetadata", () => {
    const kept = chosen && recall(chosen, match.match_id);
    if (kept !== null && watch.dataset.clip === "syncing") tieTo(kept);
  });
  video.addEventListener("durationchange", () => source && tell());
  video.addEventListener("error", () => {
    if (!chosen) return;
    remove();
    trouble.textContent = "This browser cannot play that file. An MP4 works best.";
  });

  find("#moments").append(...momentsOf(match, me).map(({ second, words, other, died }) => {
    const button = make("button", { type: "button" },
      other === null ? make("span") : make("img", { src: `${DATA}/heroes/${other}.png`, alt: "", width: 32, height: 32 }),
      make("span", { textContent: words, className: died ? "bad" : "" }), make("b", { textContent: clockText(second) }));
    button.addEventListener("click", () => tieTo(second - video.currentTime));
    return make("li", {}, button);
  }));
  find("#typed").addEventListener("submit", (event) => {
    event.preventDefault();
    const second = readClock(typed.value);
    const fits = second !== null && second <= match.duration_s;
    typedTrouble.textContent = fits ? "" : second === null ? "Write it like 14:46." : `The match ended at ${clockText(match.duration_s)}.`;
    if (fits) tieTo(second - video.currentTime);
  });

  find("#add-clip").addEventListener("click", () => file.click());
  file.addEventListener("change", () => choose(file.files[0]));
  find("#behind").addEventListener("click", () => nudge(NUDGE));
  find("#ahead").addEventListener("click", () => nudge(-NUDGE));
  find("#retie").addEventListener("click", () => {
    untie();
    video.pause();
    show("syncing");
  });
  for (const button of document.querySelectorAll(".remove-clip")) button.addEventListener("click", remove);
  const main = find("main");
  main.addEventListener("dragover", (event) => event.preventDefault());
  main.addEventListener("drop", (event) => {
    event.preventDefault();
    choose([...event.dataTransfer.files].find(({ type }) => type.startsWith("video/")) ?? event.dataTransfer.files[0]);
  });
  show("none");
}

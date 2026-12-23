// A player's own video beside the map. It never leaves their computer: the page only plays it.
//
// One known moment ties the two together: "the clip's second 4 is 14:32 in the match". `offset` is
// the match second at which the clip begins, so it may well be before the match (below 0).
import { clockText } from "./timeline.js";

const LAST_BIT = 0.3; // seconds: a clip that stopped at its end does not cover its own last moment
const MOVED = 0.05; // seconds: less than this is not a jump

/** "14:46" or "1:02:03" as seconds, or null. */
export function readClock(text) {
  const parts = text.trim().match(/^(?:(\d+):)?(\d{1,3}):([0-5]\d)$/);
  return parts && (Number(parts[1] ?? 0) * 60 + Number(parts[2])) * 60 + Number(parts[3]);
}

/** What the player surely remembers: their own deaths and kills, in order. */
export function momentsOf({ deaths, players }, me) {
  const nameOf = (hero) => players.flat().find((player) => player.hero === hero)?.name;
  return deaths
    .filter(({ hero, killer }) => hero === me || killer === me)
    .map(({ second, hero, killer }) => hero === me
      ? { second, died: true, other: nameOf(killer) ? killer : null, words: nameOf(killer) ? `${nameOf(killer)} killed you` : "You died" }
      : { second, died: false, other: hero, words: `You killed ${nameOf(hero)}` })
    .sort((a, b) => a.second - b.second);
}

/** The part of the match a clip shows, as [from, to]. A recording may not know its own length. */
export function spanOf(offset, duration, end) {
  const inMatch = (second) => Math.min(Math.max(second, 0), end);
  return [inMatch(offset), inMatch(offset + (Number.isFinite(duration) ? duration : Infinity))];
}

/** A <video> in the form that clock.js reads. Its own buttons keep working: `clock` hears of them. */
export function leadBy(video, { offset, end }, clock) {
  const own = { pause: false, seek: null }; // what we did ourselves is not news
  const source = {
    offset,
    get playing() {
      return !video.paused && !video.ended;
    },
    get second() {
      return source.offset + video.currentTime;
    },
    covers(second) {
      const last = source.offset + (Number.isFinite(video.duration) ? video.duration : Infinity) - LAST_BIT;
      return second >= Math.max(source.offset, 0) && second <= Math.min(last, end);
    },
    seek(second) {
      const to = second - source.offset;
      if (Math.abs(video.currentTime - to) < MOVED) return;
      video.currentTime = to;
      own.seek = video.currentTime;
    },
    start(second) {
      source.seek(second);
      video.play().catch(() => clock.play(false));
    },
    stop() {
      if (video.paused) return;
      own.pause = true;
      video.pause();
    },
    setSpeed(speed) {
      video.playbackRate = speed;
    },
  };
  const heard = new AbortController();
  const listen = (name, act) => video.addEventListener(name, act, { signal: heard.signal });
  listen("play", () => clock.play(true));
  listen("pause", () => {
    if (!own.pause) clock.play(false);
    own.pause = false;
  });
  listen("seeking", () => {
    if (own.seek === null || Math.abs(video.currentTime - own.seek) > MOVED) clock.hear();
    own.seek = null;
  });
  source.release = () => heard.abort();
  return source;
}

/** Where this very file was tied last time, so that it has to be done only once. */
const keyOf = (file, match) => `clip:${match}:${file.name}:${file.size}`;
export function remember(file, match, offset) {
  try {
    localStorage.setItem(keyOf(file, match), offset);
  } catch {
    // Then it is asked again next time.
  }
}
export function recall(file, match) {
  try {
    const kept = localStorage.getItem(keyOf(file, match));
    return kept === null ? null : Number(kept);
  } catch {
    return null;
  }
}

export const spanText = ([from, to]) => `Your clip shows ${clockText(from)} to ${clockText(to)} of the match.`;

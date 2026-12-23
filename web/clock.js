// The one clock of a match that is being watched. Everything on the page follows it and nothing
// else keeps time. While a video of the match plays, the clock only reads the video, so the two
// cannot drift apart however long the video is.

const LONGEST_FRAME = 100; // ms: a tab that was hidden goes on from where it was

/**
 * `end` in seconds of the match. `frame` and `follow` are given by tests.
 * lead() gives the clock a video to read, as made in clip.js:
 * { playing, second, covers(second), start(second), seek(second), stop(), setSpeed(speed) }.
 */
export function createClock({ end, speed = 1, frame = requestAnimationFrame, follow }) {
  let second = 0;
  let playing = false;
  let previous;
  let waiting = false; // for a frame: pausing and playing at once must not start a second run
  let video = null;

  const tell = () => follow({ second, playing, speed });
  const within = (to) => Math.min(Math.max(to, 0), end);

  function ask() {
    if (!waiting) frame(step);
    waiting = true;
  }

  function step(time) {
    waiting = false;
    if (!playing) return;
    if (video?.playing) {
      second = within(video.second); // the video stops by itself, also when it outlasts the match
    } else {
      second = within(second + (Math.min(time - (previous ?? time), LONGEST_FRAME) / 1000) * speed);
      if (video?.covers(second)) video.start(second);
      else if (second >= end) playing = false;
    }
    previous = time;
    tell();
    if (playing) ask();
  }

  function play(on) {
    if (on === playing) return;
    playing = on;
    previous = undefined;
    if (!on) video?.stop();
    else if (!video?.playing) {
      if (second >= end && !video?.covers(second)) second = 0;
      if (video?.covers(second)) video.start(second);
    }
    tell();
    if (on) ask();
  }

  return {
    get second() {
      return second;
    },
    get playing() {
      return playing;
    },
    /** Outside the video the match goes on without it. */
    go(to) {
      second = within(to);
      if (video?.covers(second)) video.seek(second);
      else video?.stop();
      tell();
    },
    /** The video moved by itself, by its own buttons. */
    hear() {
      if (!video) return;
      second = within(video.second);
      tell();
    },
    /** From the end it starts again. */
    play,
    setSpeed(to) {
      speed = to;
      video?.setSpeed(to);
      tell();
    },
    /** Null when there is no video any more. */
    lead(by) {
      play(false);
      video = by;
      video?.setSpeed(speed);
      tell();
    },
  };
}

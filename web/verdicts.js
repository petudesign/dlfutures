// The three verdicts on a fight. Every page says them with these words, colors and signs, and with
// no others: `good`, `close` and `bad` are also the names of the colors in base.css and design.json.

export const CLOSE_CALL = 0.05; // odds this near to what the risk needed

export const VERDICTS = { good: "Worth it", close: "Close call", bad: "Bad idea" };

/** The verdict on odds that were `margin` above what the risk needed. */
export const verdictOf = (margin) => (Math.abs(margin) <= CLOSE_CALL ? "close" : margin > 0 ? "good" : "bad");

const whole = (share) => Math.round(share * 100);

/** What a won fight adds to the odds of the match and what a lost one takes, in whole points. */
export const priceOf = ({ won, quiet, lost }) => ({ gain: whole(won) - whole(quiet), cost: whole(quiet) - whole(lost) });

/** Why the odds of a fight have to be what they have to be, in one line. */
export function priceText(stakes, whose) {
  const { gain, cost } = priceOf(stakes);
  const needed = whole(stakes.break_even);
  const so = needed < 50 ? `so ${needed}% is enough` : `so it takes ${needed}%`;
  return `A win adds ${gain} point${gain === 1 ? "" : "s"} to ${whose} match odds and a loss costs ${cost}, ${so}.`;
}

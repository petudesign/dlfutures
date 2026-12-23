// The three verdicts on a fight. Every page says them with these words, colors and signs, and with
// no others: `good`, `close` and `bad` are also the names of the colors in base.css and design.json.

export const CLOSE_CALL = 0.05; // odds this near to what the risk needed

export const VERDICTS = { good: "Worth it", close: "Close call", bad: "Bad idea" };

/** The verdict on odds that were `margin` above what the risk needed. */
export const verdictOf = (margin) => (Math.abs(margin) <= CLOSE_CALL ? "close" : margin > 0 ? "good" : "bad");

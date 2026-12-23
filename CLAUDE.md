# Deadlock Futures

The logo, the Python package and the command say only "Futures".

Match analysis for the video game Deadlock: what a player's odds were, where a match turned, and how
the player compares with others of the same rank. Python makes static JSON files, and plain
HTML, CSS and JavaScript show them.

- `README.md`: what it does, results, how to run it.
- `docs/how-it-works.md`: the models, how they are tested, and what they leave out.
- `docs/case-study/`: decisions and experiments, in Finnish. Read `LUE-ENNEN-LISAYSTA.md` before adding.

## Rules

- Split training and test data by whole matches and by time. Never split the moments of one match.
- Report the Brier score and calibration of a probability, not only accuracy.
- Test an idea before building a feature on it. Write down the result, also when it fails.
- An odds model may only use what was already true at that second.
- Say how sure a comparison is. Compare players on the same heroes.
- Color is never the only cue: good and bad also differ in brightness, sign or words.
- Never commit `data/` (match data and Valve's art) or `docs/case-study/private/` (conversations).
- When the shape of an exported file changes, raise its version in Python and on the page.

## Checks

`uv run pytest`, `uv run ruff check .` and `npm test` in `web/`.

# Rank Check

Grades public fantasy football rankings against what actually happened. Seasons 2024 to 2026, quarterbacks, running backs, wide receivers and tight ends, four YouTube channels so far: Josh & Hayden (Yahoo), Flock Fantasy, Fantasy Football Roundup and Andrew Kiorkof. Josh & Hayden publish no weekly quarterback or tight end rankings, so QB and TE compare the other three channels; the site leaves a channel out of any position it has no boards for. Josh & Hayden posted no weekly rankings in 2024, so 2024 covers the other three channels.

## Scoring

The headline score is **surprise calls**. A player's consensus rank is his average rank across the boards. A player who finishes more than 12 spots better than that (a breakout) or worse (a bust) is a surprise. For quarterbacks and tight ends the line is 8 spots, since their boards are only 15–24 deep. On each surprise, a ranker who had him on the right side of the consensus (higher before a breakout, lower before a bust) gets a hit, the wrong side a miss, exactly on it a push.

Busts are about four times as common as breakouts, so the site offers two headline scores (switch at the top of the page):

- **Balanced**: the breakout hit rate and the bust hit rate, averaged, so each kind counts equally.
- **Breakouts**: the breakout hit rate alone.

Each week every board is cut at the length of the shortest one; a player ranked past that or not at all counts as one spot past it. The thresholds are `SURPRISE_SPOTS` (per position) in `scripts/score.py`.

Pair accuracy (the old headline), top-12 hits and the rest are still computed and shown as secondary columns. Full definitions are in the `scripts/score.py` docstring and the site's "How it's scored" section.

## Weekly update

Do this once per position (`QB`, `RB`, `WR`, `TE`; file names use the lower-case form, e.g. `-rb`). For QB and TE, skip Josh & Hayden. Andrew Kiorkof ranks tight ends and quarterbacks in one video (tight ends first), so from week 2 his QB and TE entries share a video id; read each position's board from the end of its own section.

1. Fetch the week's stats: `python scripts/fetch_results.py 2026 <week> <POS>`
2. Add each creator's video to `data/videos.json` under `<creator>.videos.<season>.<POS>.<week>`.
3. Transcribe each creator's final board into `data/rankings/boards/2026-week<week>-<pos>.txt` (format in `scripts/build_rankings.py`).
4. `python scripts/build_rankings.py`
5. `python scripts/score.py 2026 season <POS> ppr` and `python scripts/score.py 2026 season <POS> half_ppr`

Then, once for all positions:

6. `python scripts/build_site.py 2026` (writes `site/data-2026.json` with every position that has season scores)
7. Commit and push: `git add -A`, `git commit -m "Week <week>"`, `git push`. The push publishes the site.

## Hosting

Live at https://frankqzhang.github.io/rank-check/. Three pages, with the season, QB/RB/WR/TE, score and PPR switches on each:

- `index.html`: summary (weekly chart, season standings, each week's ranker cards; the scoring notes are folded at the bottom)
- `players.html`: every ranked player each week, next to his finish
- `breakouts.html`: each week's breakouts (and busts, under Balanced), who called them, and the bold-call filter

A link like `breakouts.html#rb-week-5` opens a position and week on any page, and the week carries between pages during a visit. The newest season is the default; `?season=2025` (for example `players.html?season=2025#wr-week-3`) opens an older one, and the nav links keep it.

`site/` is a static site: the three pages share `app.js` and `style.css` and read one `data-<season>.json` per season. Each `build_site.py` run also fills the pages' season switch with every season that has a data file. `build_site.py` stamps the pages' `app.js?v=…` and `style.css?v=…` links with a hash of each file, so browsers never pair a new page with a cached old script. After editing `app.js` or `style.css` by hand, run `python scripts/build_site.py --stamp`. GitHub Pages serves the site. `.github/workflows/pages.yml` redeploys whenever `site/` changes on `main`, and it can also be run by hand from the Actions tab. To view it locally: `python -m http.server 8765 --directory site`.

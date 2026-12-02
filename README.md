# Rank Check

Grades public fantasy football rankings against what actually happened. Season 2026, wide receivers and running backs, three YouTube channels so far.

## Weekly update

Do this once per position (`WR`, `RB`; file names use the lower-case form, e.g. `-rb`).

1. Fetch the week's stats: `python scripts/fetch_results.py 2026 <week> <POS>`
2. Add each creator's video to `data/videos.json` under `<creator>.videos.<POS>.<week>`.
3. Transcribe each creator's final board into `data/rankings/boards/2026-week<week>-<pos>.txt` (format in `scripts/build_rankings.py`).
4. `python scripts/build_rankings.py`
5. `python scripts/score.py 2026 season <POS> ppr` and `python scripts/score.py 2026 season <POS> half_ppr`

Then, once for all positions:

6. `python scripts/build_site.py 2026` (writes `site/data.json` with every position that has season scores)
7. Commit and push: `git add -A`, `git commit -m "Week <week>"`, `git push`. The push publishes the site.

## Hosting

Live at https://frankqzhang.github.io/rank-check/ (WR/RB switch at the top; links like `#rb-week-5` open a position and week).

`site/` is a static site: `index.html` plus `data.json`. GitHub Pages serves it. `.github/workflows/pages.yml` redeploys whenever `site/` changes on `main`, and it can also be run by hand from the Actions tab. To view it locally: `python -m http.server 8765 --directory site`.

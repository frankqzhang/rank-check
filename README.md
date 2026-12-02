# Rank Check

Grades public fantasy football rankings against what actually happened. Season 2026, wide receivers, three YouTube channels so far.

## Weekly update

1. Fetch the week's stats: `python scripts/fetch_results.py 2026 <week> WR`
2. Transcribe each creator's final board into `data/rankings/boards/2026-week<week>-wr.txt` (format in `scripts/build_rankings.py`), and add the videos to `data/videos.json`.
3. `python scripts/build_rankings.py`
4. `python scripts/score.py 2026 season WR ppr` and `python scripts/score.py 2026 season WR half_ppr`
5. `python scripts/build_site.py 2026 WR` (writes `site/data.json`)
6. Commit and push: `git add -A`, `git commit -m "Week <week>"`, `git push`. The push publishes the site.

## Hosting

Live at https://frankqzhang.github.io/rank-check/

`site/` is a static site: `index.html` plus `data.json`. GitHub Pages serves it. `.github/workflows/pages.yml` redeploys whenever `site/` changes on `main`, and it can also be run by hand from the Actions tab. To view it locally: `python -m http.server 8765 --directory site`.

"""Fetch past seasons' weekly fantasy points by position, for the accuracy gap's rank-slot values.

Usage: python scripts/fetch_history.py 2021 2025            (every position, seasons 2021 through 2025)
       python scripts/fetch_history.py 2021 2025 WR TE      (just these positions)
Writes data/history/<season>-<pos>.json: for every regular-season week, the points of everyone at the position
who played, best first, in each scoring format. score.py averages these over the three seasons before the one it
grades to get what the Nth-best player at a position scores in a typical week.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_results import STATS_URL, get_json  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ["ppr", "half_ppr"]
WEEKS = 18  # regular-season weeks since 2021


def fetch(season, pos):
    weeks = {}
    for w in range(1, WEEKS + 1):
        rows = get_json(STATS_URL.format(season=season, week=w, pos=pos))
        played = []
        for row in rows:
            p = row.get("player") or {}
            s = row.get("stats") or {}
            if pos in (p.get("fantasy_positions") or [p.get("position")]) and s.get("gp"):
                played.append(s)
        if played:
            weeks[str(w)] = {f: sorted((round(s.get(f"pts_{f}") or 0, 2) for s in played), reverse=True) for f in FORMATS}
        time.sleep(0.2)
    out = {"season": int(season), "position": pos, "source": "Sleeper public stats API (" +
           STATS_URL.format(season=season, week="<week>", pos=pos) + ")", "weeks": weeks}
    path = ROOT / "data" / "history" / f"{season}-{pos.lower()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}: {len(weeks)} weeks, "
          f"{min(len(v['ppr']) for v in weeks.values())}-{max(len(v['ppr']) for v in weeks.values())} players a week")


if __name__ == "__main__":
    a = sys.argv[1:]
    first, last = int(a[0]), int(a[1])
    positions = [x.upper() for x in a[2:]] or ["QB", "RB", "WR", "TE"]
    for season in range(first, last + 1):
        for pos in positions:
            fetch(season, pos)

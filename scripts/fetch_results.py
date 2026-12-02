"""Fetch actual weekly fantasy results for one position from Sleeper's public stats API.

Usage: python scripts/fetch_results.py 2026 11 WR
Writes data/results/<season>-week<week>-<pos>.json
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATS_URL = "https://api.sleeper.com/stats/nfl/{season}/{week}?season_type=regular&position[]={pos}"
KEEP = ["gp", "gms_active", "off_snp", "tm_off_snp", "pass_att", "pass_cmp", "pass_yd", "pass_td", "pass_int", "rec_tgt", "rec", "rec_yd", "rec_td", "rush_att",
        "rush_yd", "rush_td", "fum_lost", "pts_ppr", "pts_half_ppr", "pts_std"]


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "rankings-scorer/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main(season, week, pos):
    rows = get_json(STATS_URL.format(season=season, week=week, pos=pos))
    players = []
    for row in rows:
        p = row.get("player") or {}
        if pos not in (p.get("fantasy_positions") or [p.get("position")]):
            continue
        s = row.get("stats") or {}
        players.append({
            "player_id": row["player_id"],
            "name": f"{p.get('first_name', '')} {p.get('last_name', '')}".strip(),
            "first_name": p.get("first_name"),
            "last_name": p.get("last_name"),
            "team": row.get("team"),
            "opponent": row.get("opponent"),
            "game_date": row.get("date"),
            "stats": {k: s.get(k, 0) for k in KEEP},
        })
    out = {
        "season": int(season), "week": int(week), "position": pos,
        "source": "Sleeper public stats API (" + STATS_URL.format(season=season, week=week, pos=pos) + ")",
        "players": sorted(players, key=lambda x: -(x["stats"]["pts_ppr"] or 0)),
    }
    path = ROOT / "data" / "results" / f"{season}-week{week}-{pos.lower()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"wrote {len(players)} players to {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main(*(sys.argv[1:4] if len(sys.argv) >= 4 else ("2026", "11", "WR")))

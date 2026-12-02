"""Collect rankings, results and scores into site/data.json, which site/index.html reads.

Run after score.py:  python scripts/build_site.py 2026 WR
The page itself (site/index.html) is static; serve the site/ folder from any static host.
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score  # noqa: E402

ROOT = score.ROOT
FORMATS = ["ppr", "half_ppr"]
SHORT = {"josh-hayden": "Josh & Hayden"}
ABBR = {"josh-hayden": "J&H", "flock": "Flock", "ffr": "FFR"}
WEEK_FIELDS = ["pairwise_accuracy_shared", "pairwise_shared", "spearman_shared", "mean_rank_error_shared",
               "top12_hits", "top24_hits", "top12_points", "ranked", "did_not_play", "shared_pool_size",
               "biggest_misses_shared"]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def build(season, pos):
    p = pos.lower()
    videos = load(ROOT / "data" / "videos.json")
    roster = score.load_roster(season, pos)
    seasons = {f: load(ROOT / "data" / "scores" / f"{season}-season-{p}-{f}.json") for f in FORMATS}
    weeks_scored = seasons["ppr"]["weeks"]
    order = [b["id"] for b in seasons["ppr"]["leaderboard"]]

    # slot = fixed colour slot from data/videos.json order, so a creator keeps its colour as the standings move
    creators = [{"id": cid, "name": SHORT.get(cid, videos[cid]["creator"]), "abbr": ABBR.get(cid, cid),
                 "full_name": videos[cid]["creator"], "channel_url": videos[cid]["channel_url"],
                 "slot": list(videos).index(cid) + 1} for cid in sorted(videos, key=order.index)]

    weeks = []
    for w in weeks_scored:
        stem = f"{season}-week{w}-{p}"
        rankings = load(ROOT / "data" / "rankings" / f"{stem}.json")
        results = {r["player_id"]: r for r in load(ROOT / "data" / "results" / f"{stem}.json")["players"]}
        played = {pid: r for pid, r in results.items() if r["stats"]["gp"]}

        finish = {}
        for f in FORMATS:
            ids = list(played)
            ranks = score.avg_ranks([played[i]["stats"][f"pts_{f}"] or 0 for i in ids], reverse=True)
            finish[f] = dict(zip(ids, ranks))

        players, lists = {}, {}
        for src in rankings["sources"]:
            lists[src["id"]] = set()
            for e in src["rankings"]:
                hit = score.match(e, roster)
                pid = hit["player_id"]
                lists[src["id"]].add(pid)
                row = players.setdefault(pid, {"name": hit["name"], "team": None, "ranks": {}})
                row["ranks"][src["id"]] = [e["rank"], e["tier"]]
                row["team"] = (results.get(pid) or {}).get("team") or e.get("team") or row["team"] \
                    or next(iter(sorted(hit["teams"])), None)
        shared = set.intersection(*lists.values())

        rows = []
        for pid, row in players.items():
            r = played.get(pid)
            rows.append({
                "n": row["name"], "t": row["team"],
                "pts": [round(r["stats"][f"pts_{f}"] or 0, 1) for f in FORMATS] if r else None,
                "fin": [finish[f][pid] for f in FORMATS] if r else None,
                "line": [int(r["stats"]["rec"] or 0), int(r["stats"]["rec_tgt"] or 0), int(r["stats"]["rec_yd"] or 0),
                         int(r["stats"]["rec_td"] or 0)] if r else None,
                "r": row["ranks"],
                "s": pid in shared and r is not None,
            })
        rows.sort(key=lambda x: (x["fin"] is None, x["fin"][0] if x["fin"] else 0, x["n"]))

        scores = {}
        for f in FORMATS:
            wk = load(ROOT / "data" / "scores" / f"{stem}-{f}.json")
            scores[f] = {s["id"]: {k: s[k] for k in WEEK_FIELDS} for s in wk["scores"]}

        weeks.append({
            "week": w,
            "players_who_played": len(played),
            "sources": {s["id"]: {"video_url": s["video_url"], "title": s["title"], "published": s["published"],
                                  "captured_from": s["captured_from"]} for s in rankings["sources"]},
            "scores": scores,
            "players": rows,
        })

    out = {
        "season": int(season), "position": pos, "updated": date.today().isoformat(),
        "formats": FORMATS, "creators": creators,
        "season_scores": {f: seasons[f]["leaderboard"] for f in FORMATS},
        "weeks": weeks,
    }
    dest = ROOT / "site" / "data.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB, weeks {weeks_scored})")


if __name__ == "__main__":
    a = sys.argv[1:] or ["2026", "WR"]
    build(a[0], a[1])

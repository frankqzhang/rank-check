"""Collect one season's rankings, results and scores into site/data-<season>.json, which the site's pages read.

Run after score.py:  python scripts/build_site.py 2026          (every position with season scores)
                     python scripts/build_site.py 2026 WR RB    (just these)
                     python scripts/build_site.py --stamp       (only re-stamp, after editing app.js / style.css)
The pages (site/index.html, players.html, breakouts.html) are static and share site/app.js and site/style.css;
serve the site/ folder from any static host. Each run stamps the pages' app.js?v=... and style.css?v=... links with
a hash of the file, so a browser never pairs a new page with an old cached script, and fills the pages' season
switch with every season that has a data file (newest first; the newest is the default).
"""
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score  # noqa: E402

ROOT = score.ROOT
FORMATS = ["ppr", "half_ppr"]
SHORT = {"josh-hayden": "Josh & Hayden"}
ABBR = {"josh-hayden": "J&H", "flock": "Flock", "ffr": "FFR", "kiorkof": "Kiorkof"}
WEEK_FIELDS = ["pairwise_accuracy_shared", "pairwise_shared", "spearman_shared", "mean_rank_error_shared",
               "top12_hits", "top24_hits", "top12_points", "ranked", "did_not_play", "shared_pool_size",
               "biggest_misses_shared", "surprise_accuracy", "surprise_calls", "surprise_pushes", "breakout_calls",
               "bust_calls", "best_call", "worst_call", "breakout_accuracy", "bust_accuracy", "balanced_accuracy",
               "best_breakout_call", "worst_breakout_call", "accuracy_gap"]
POSITIONS = ["WR", "RB", "QB", "TE"]


def _n(x):
    return int(x or 0)


# per-position box-score columns shown beside each player: (header, value from Sleeper stats)
LINES = {
    "WR": [("Rec–Tgt", lambda s: f"{_n(s['rec'])}–{_n(s['rec_tgt'])}"), ("Yds", lambda s: _n(s["rec_yd"])),
           ("TD", lambda s: _n(s["rec_td"]))],
    "RB": [("Car", lambda s: _n(s["rush_att"])), ("Rush yds", lambda s: _n(s["rush_yd"])),
           ("Rec", lambda s: _n(s["rec"])), ("Rec yds", lambda s: _n(s["rec_yd"])),
           ("TD", lambda s: _n(s["rush_td"]) + _n(s["rec_td"]))],
    "QB": [("Cmp–Att", lambda s: f"{_n(s['pass_cmp'])}–{_n(s['pass_att'])}"), ("Pass yds", lambda s: _n(s["pass_yd"])),
           ("TD–INT", lambda s: f"{_n(s['pass_td'])}–{_n(s['pass_int'])}"), ("Rush yds", lambda s: _n(s["rush_yd"])),
           ("Rush TD", lambda s: _n(s["rush_td"]))],
    "TE": [("Rec–Tgt", lambda s: f"{_n(s['rec'])}–{_n(s['rec_tgt'])}"), ("Yds", lambda s: _n(s["rec_yd"])),
           ("TD", lambda s: _n(s["rec_td"]))],
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def creators(videos):
    # slot = fixed colour slot from data/videos.json order, so a creator keeps its colour across positions
    return [{"id": cid, "name": SHORT.get(cid, videos[cid]["creator"]), "abbr": ABBR.get(cid, cid),
             "full_name": videos[cid]["creator"], "channel_url": videos[cid]["channel_url"],
             "slot": i + 1} for i, cid in enumerate(videos)]


def build(season, pos):
    p = pos.lower()
    line = LINES[pos]
    roster = score.load_roster(season, pos)
    seasons = {f: load(ROOT / "data" / "scores" / f"{season}-season-{p}-{f}.json") for f in FORMATS}
    weeks_scored = seasons["ppr"]["weeks"]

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
                "id": pid,  # Sleeper player id: the site's headshots are sleepercdn.com/content/nfl/players/thumb/<id>.jpg
                "n": row["name"], "t": row["team"],
                "pts": [round(r["stats"][f"pts_{f}"] or 0, 1) for f in FORMATS] if r else None,
                "fin": [finish[f][pid] for f in FORMATS] if r else None,
                "line": [f(r["stats"]) for _, f in line] if r else None,
                "r": row["ranks"],
                "s": pid in shared and r is not None,
            })
        rows.sort(key=lambda x: (x["fin"] is None, x["fin"][0] if x["fin"] else 0, x["n"]))

        scores, surprises = {}, {}
        for f in FORMATS:
            wk = load(ROOT / "data" / "scores" / f"{stem}-{f}.json")
            scores[f] = {s["id"]: {k: s[k] for k in WEEK_FIELDS} for s in wk["scores"]}
            surprises[f] = wk["surprises"]
            depth = wk["surprise_depth"]

        weeks.append({
            "week": w,
            "players_who_played": len(played),
            "sources": {s["id"]: {"video_url": s["video_url"], "title": s["title"], "published": s["published"],
                                  "captured_from": s["captured_from"]} for s in rankings["sources"]},
            "scores": scores,
            "surprise_depth": depth,
            "surprises": surprises,
            "players": rows,
        })

    print(f"  {pos}: weeks {weeks_scored}")
    return {"line_cols": [h for h, _ in line], "surprise_spots": seasons["ppr"]["surprise_spots"],
            "surprises": {f: seasons[f]["surprises"] for f in FORMATS}, "season_scores": {f: seasons[f]["leaderboard"] for f in FORMATS},
            "weeks": weeks}


def main(season, positions=None):
    positions = positions or [x for x in POSITIONS
                              if (ROOT / "data" / "scores" / f"{season}-season-{x.lower()}-ppr.json").exists()]
    built = {pos: build(season, pos) for pos in positions}
    people = creators(load(ROOT / "data" / "videos.json"))
    # a channel is active in a season if it has boards at any position; inactive ones keep their colour slot
    for c in people:
        c["active"] = any(r["id"] == c["id"] for p in built.values() for r in p["season_scores"]["ppr"])
    out = {
        "season": int(season), "updated": date.today().isoformat(), "formats": FORMATS,
        "creators": people,
        "positions": built,
    }
    dest = ROOT / "site" / f"data-{season}.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB)")
    stamp()


ASSETS = ["app.js", "style.css"]
SEASON_SEG = re.compile(r'(<div class="seg" role="group" aria-label="Season">).*?(</div>)')


def stamp():
    """Point every page at the current version of each shared asset (app.js?v=<hash of app.js>), and list
    every season that has a site/data-<season>.json in the pages' season switch, newest first."""
    site = ROOT / "site"
    # hash with LF line endings, so a Windows checkout (CRLF) doesn't re-stamp unchanged files
    ver = {a: hashlib.sha256((site / a).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:10] for a in ASSETS}
    seasons = sorted((p.stem.split("-")[1] for p in site.glob("data-*.json")), reverse=True)
    buttons = "".join(f'<button data-s="{s}">{s}</button>' for s in seasons)
    for page in sorted(site.glob("*.html")):
        s = page.read_text(encoding="utf-8")
        t = SEASON_SEG.sub(lambda m: m.group(1) + buttons + m.group(2), s)
        for a, v in ver.items():
            t = re.sub(re.escape(a) + r"\?v=[0-9a-z]*", f"{a}?v={v}", t)
        if t != s:
            page.write_text(t, encoding="utf-8")
            print(f"stamped {page.relative_to(ROOT)}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["2026"]
    if a[0] == "--stamp":
        stamp()
    else:
        main(a[0], [x.upper() for x in a[1:]])

"""Collect one season's rankings, results and scores into site/data-<season>.json, which the site's pages read.

Run after score.py:  python scripts/build_site.py 2026          (every position with season scores)
                     python scripts/build_site.py 2026 WR RB    (just these)
                     python scripts/build_site.py --stamp       (only re-stamp, after editing app.js / style.css)
                     python scripts/build_site.py --overall     (only rebuild site/data-overall.json)
Every season run also rebuilds site/data-overall.json: each channel's surprise calls pooled across positions, per
season and over every season, for the summary page's Overall view.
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
    overall()
    stamp()


# ---------- Overall: every surprise call at every position, pooled ----------
Z95 = 1.96
ORDER = ["QB", "RB", "WR", "TE"]
METRIC_KEY = {"balanced": "balanced_accuracy", "breakouts": "breakout_accuracy"}


def _add(acc, s):
    acc[0][0] += s["breakout_calls"][0]; acc[0][1] += s["breakout_calls"][1]
    acc[1][0] += s["bust_calls"][0]; acc[1][1] += s["bust_calls"][1]


def _score(acc, metric):
    """(score, standard error) of pooled calls. Balanced is the mean of the breakout and bust hit rates, as in
    score.py; breakouts is the breakout hit rate. None when there are no calls of that kind."""
    parts = [acc[0]] + ([acc[1]] if metric == "balanced" else [])
    rates = [(a[0] / (a[0] + a[1]), a[0] + a[1]) for a in parts if a[0] + a[1]]
    if not rates:
        return None, None
    return (sum(r for r, _ in rates) / len(rates),
            sum(r * (1 - r) / n for r, n in rates) ** .5 / len(rates))


def _r4(x):
    return None if x is None else round(x, 4)


def _overall(data, seasons, fmt, metric):
    key = METRIC_KEY[metric]
    cids = [c["id"] for c in data[seasons[-1]]["creators"]]
    calls, by_pos, boards, h2h = {}, {}, {}, {}
    race = {"x": [], "v": {c: [] for c in cids}, "had": {c: [] for c in cids}, "wk": {c: [] for c in cids}, "best": []}
    for season in seasons:
        positions = data[season]["positions"]
        weeks = sorted({w["week"] for P in positions.values() for w in P["weeks"]})
        for wk in weeks:
            this = {}
            for pos, P in positions.items():
                w = next((w for w in P["weeks"] if w["week"] == wk), None)
                if not w:
                    continue
                sc = w["scores"][fmt]
                for cid, s in sc.items():
                    _add(calls.setdefault(cid, [[0, 0], [0, 0]]), s)
                    _add(by_pos.setdefault((cid, pos), [[0, 0], [0, 0]]), s)
                    _add(this.setdefault(cid, [[0, 0], [0, 0]]), s)
                    boards.setdefault(cid, {}).setdefault(pos, 0)
                    boards[cid][pos] += 1
                # head-to-head: every pair that both ranked this position this week; the higher score wins
                for a in sc:
                    for b in sc:
                        va, vb = sc[a][key], sc[b][key]
                        if a == b or va is None or vb is None:
                            continue
                        h2h.setdefault(a, [0, 0, 0])[0 if va > vb else 1 if va < vb else 2] += 1
            race["x"].append([season, wk])
            weekly = {c: _score(this[c], metric)[0] for c in this}
            top = max((v for v in weekly.values() if v is not None), default=None)
            race["best"].append([c for c in cids if top is not None and weekly.get(c) == top])
            for c in cids:
                race["v"][c].append(_r4(_score(calls[c], metric)[0]) if c in calls else None)
                race["had"][c].append(1 if c in this else 0)
                race["wk"][c].append(_r4(weekly.get(c)))
    rows = []
    for c in cids:
        if c not in calls:
            continue
        score, se = _score(calls[c], metric)
        if score is None:
            continue
        acc = calls[c][:1] if metric == "breakouts" else calls[c]
        rows.append({"id": c, "score": score, "se": se,
                     "calls": [sum(a[0] for a in acc), sum(a[0] + a[1] for a in acc)],
                     "h2h": h2h.get(c, [0, 0, 0]), "boards": boards[c], "places": {}})
    for pos in ORDER:
        got = {r["id"]: _score(by_pos[(r["id"], pos)], metric)[0] for r in rows if (r["id"], pos) in by_pos}
        got = {c: v for c, v in got.items() if v is not None}
        for r in rows:
            if r["id"] in got:
                r["places"][pos] = [1 + sum(v > got[r["id"]] for v in got.values()), _r4(got[r["id"]]), len(got)]
    rows.sort(key=lambda r: -r["score"])
    for r in rows:
        lead = rows[0]
        # too close to call: the gap to the leader is inside the combined 95% margin of error
        r["close"] = r is not lead and lead["score"] - r["score"] < Z95 * (lead["se"] ** 2 + r["se"] ** 2) ** .5
    for r in rows:
        r["margin"] = _r4(Z95 * r["se"])
        r["score"], r["se"] = _r4(r["score"]), _r4(r["se"])
    for c in cids:  # drop the race lines of channels with no boards in this view
        if c not in calls:
            for k in ("v", "had", "wk"):
                race[k].pop(c)
    return {"rankers": rows, "race": race}


def overall():
    """site/data-overall.json: per season and over every season ("all"), each channel's surprise calls pooled
    across positions, its head-to-head record, its place at each position, the boards it posted, and a running
    score after each week."""
    site = ROOT / "site"
    data = {int(p.stem.split("-")[1]): load(p) for p in site.glob("data-[0-9]*.json")}
    seasons = sorted(data)
    views = {str(s): [s] for s in reversed(seasons)}
    views["all"] = seasons
    out = {"seasons": list(reversed(seasons)), "views": {}}
    for k, ss in views.items():
        possible = {}
        for s in ss:
            for pos, P in data[s]["positions"].items():
                possible[pos] = possible.get(pos, 0) + len(P["weeks"])
        out["views"][k] = {"seasons": ss, "possible": possible,
                           "formats": {f: {m: _overall(data, ss, f, m) for m in METRIC_KEY} for f in FORMATS}}
    dest = site / "data-overall.json"
    dest.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB)")


ASSETS = ["app.js", "style.css"]
SEASON_SEG = re.compile(r'(<div class="seg" role="group" aria-label="Season">).*?(</div>)')


def stamp():
    """Point every page at the current version of each shared asset (app.js?v=<hash of app.js>), and list
    every season that has a site/data-<season>.json in the pages' season switch, newest first."""
    site = ROOT / "site"
    # hash with LF line endings, so a Windows checkout (CRLF) doesn't re-stamp unchanged files
    ver = {a: hashlib.sha256((site / a).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:10] for a in ASSETS}
    seasons = sorted((p.stem.split("-")[1] for p in site.glob("data-[0-9]*.json")), reverse=True)
    buttons = "".join(f'<button data-s="{s}">{s}</button>' for s in seasons)
    for page in sorted(site.glob("*.html")):
        s = page.read_text(encoding="utf-8")
        # the summary page's Overall view can also pool every season; the app shows that button only there
        extra = '<button data-s="all" title="Every season" hidden>All</button>' if page.name == "index.html" else ""
        t = SEASON_SEG.sub(lambda m: m.group(1) + buttons + extra + m.group(2), s)
        for a, v in ver.items():
            t = re.sub(re.escape(a) + r"\?v=[0-9a-z]*", f"{a}?v={v}", t)
        if t != s:
            page.write_text(t, encoding="utf-8")
            print(f"stamped {page.relative_to(ROOT)}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["2026"]
    if a[0] == "--stamp":
        stamp()
    elif a[0] == "--overall":
        overall()
        stamp()
    else:
        main(a[0], [x.upper() for x in a[1:]])

"""Score creators' weekly position rankings against actual fantasy results.

Usage:
  python scripts/score.py 2026 11 WR [ppr|half_ppr|std]   score one week
  python scripts/score.py 2026 season WR [ppr|...]        score every week that has rankings + results,
                                                          then write a season leaderboard

Reads  data/rankings/<season>-week<week>-<pos>.json and data/results/<same>.json
Writes data/scores/<season>-week<week>-<pos>-<fmt>.json (and <season>-season-<pos>-<fmt>.json)

Players are matched against a season-wide roster built from every results file, so a ranked player
who sat out a week (and so has no stats row that week) is recognised and marked "did not play".
Players who did not play are left out of every metric.

Metrics:
  pairwise_accuracy  Of every pair of players a creator ranked, the share they put in the right order
                     (the higher-ranked one scored more). Tied pairs are skipped. Computed on the SHARED
                     pool (players every creator ranked that week) so creators face the same decisions,
                     and on each creator's full list.
  spearman           Rank correlation between the creator's order and actual points (shared pool).
  mean_rank_error    Average gap between the creator's rank and the actual finish (shared pool).
  top12_hits/top24_hits  How many of the creator's top 12 / top 24 finished as a top-12 / top-24
                     player at the position among everyone who played.
  top12_points       Total points scored by the creator's top 12.
"""
import json
import re
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def key(name):
    tokens = re.sub(r"[.'’]", "", name.lower()).replace("-", " ").split()
    return "".join(t for t in tokens if t not in SUFFIXES)


def load_roster(season, pos):
    """Every player who appears in any results file this season: id -> name, last name, teams."""
    roster = {}
    for path in sorted((ROOT / "data" / "results").glob(f"{season}-week*-{pos.lower()}.json")):
        for p in json.loads(path.read_text(encoding="utf-8"))["players"]:
            r = roster.setdefault(p["player_id"], {"player_id": p["player_id"], "name": p["name"],
                                                   "last_name": p["last_name"] or "", "teams": set()})
            if p["team"]:
                r["teams"].add(p["team"])
    return list(roster.values())


def match(entry, roster):
    """Find the roster player for a ranking entry: full name, or last name only plus team."""
    want = key(entry["player"])
    team = entry.get("team")
    hits = [p for p in roster if key(p["name"]) == want]
    if not hits and len(entry["player"].split()) == 1:
        hits = [p for p in roster if key(p["last_name"]) == want]
    if team and len(hits) > 1 or team and len(entry["player"].split()) == 1:
        hits = [p for p in hits if team in p["teams"]]
    if len(hits) != 1:
        raise SystemExit(f"could not match {entry['player']!r} (team {team}): {len(hits)} candidates "
                         f"{[(p['name'], sorted(p['teams'])) for p in hits]}")
    return hits[0]


def avg_ranks(values, reverse=False):
    """1-based ranks; ties share the average rank."""
    order = sorted(range(len(values)), key=lambda i: values[i], reverse=reverse)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs, ys):
    rx, ry = avg_ranks(xs), avg_ranks(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx) ** 0.5
    vy = sum((b - my) ** 2 for b in ry) ** 0.5
    return cov / (vx * vy)


def pairwise(ordered_ids, pts):
    right = total = 0
    for a, b in combinations(ordered_ids, 2):  # a is ranked ahead of b
        if pts[a] == pts[b]:
            continue
        total += 1
        right += pts[a] > pts[b]
    return right, total


def score_week(season, week, pos, fmt, roster, quiet=False):
    stem = f"{season}-week{week}-{pos.lower()}"
    rankings = json.loads((ROOT / "data" / "rankings" / f"{stem}.json").read_text(encoding="utf-8"))
    players = json.loads((ROOT / "data" / "results" / f"{stem}.json").read_text(encoding="utf-8"))["players"]
    field = f"pts_{fmt}"

    stats = {p["player_id"]: p for p in players}
    played = [p for p in players if p["stats"]["gp"]]
    pts = {p["player_id"]: p["stats"][field] or 0 for p in played}
    finish = dict(zip([p["player_id"] for p in played],
                      avg_ranks([pts[p["player_id"]] for p in played], reverse=True)))
    names = {r["player_id"]: r["name"] for r in roster}

    lists, dnp = {}, {}
    for src in rankings["sources"]:
        ids = []
        for e in src["rankings"]:
            pid = match(e, roster)["player_id"]
            (ids if pid in pts else dnp.setdefault(src["id"], [])).append(pid)
        lists[src["id"]] = ids
    shared = set.intersection(*(set(v) for v in lists.values()))

    scores = []
    for src in rankings["sources"]:
        ids = lists[src["id"]]
        pool = [i for i in ids if i in shared]
        pool_pts = [pts[i] for i in pool]
        pool_actual = avg_ranks(pool_pts, reverse=True)
        r_shared, t_shared = pairwise(pool, pts)
        r_full, t_full = pairwise(ids, pts)
        top12, top24 = ids[:12], ids[:24]
        gaps = sorted(((abs((k + 1) - a), k + 1, a, i) for k, (a, i) in enumerate(zip(pool_actual, pool))),
                      reverse=True)[:3]
        scores.append({
            "id": src["id"],
            "creator": src["creator"],
            "ranked": len(src["rankings"]),
            "did_not_play": [names[i] for i in dnp.get(src["id"], [])],
            "shared_pool_size": len(pool),
            "pairwise_accuracy_shared": round(r_shared / t_shared, 4),
            "pairwise_shared": [r_shared, t_shared],
            "pairwise_accuracy_full_list": round(r_full / t_full, 4),
            "pairwise_full_list": [r_full, t_full],
            "spearman_shared": round(spearman(list(range(len(pool))), [-x for x in pool_pts]), 4),
            "mean_rank_error_shared": round(sum(abs((k + 1) - a) for k, a in enumerate(pool_actual)) / len(pool), 2),
            "top12_hits": sum(finish[i] <= 12 for i in top12),
            "top24_hits": sum(finish[i] <= 24 for i in top24),
            "top12_points": round(sum(pts[i] for i in top12), 1),
            "biggest_misses_shared": [{"player": names[i], "ranked_in_pool": r, "finished_in_pool": a,
                                       "points": pts[i]} for _, r, a, i in gaps],
        })
    scores.sort(key=lambda s: -s["pairwise_accuracy_shared"])

    every = set().union(*lists.values()) | {i for v in dnp.values() for i in v}
    out = {
        "season": int(season), "week": int(week), "position": pos, "scoring": fmt,
        "players_who_played": len(played),
        "shared_pool": [names[i] for i in sorted(shared, key=lambda i: -pts[i])],
        "scores": scores,
        "players": [{"player": names[i], "team": stats[i]["team"] if i in stats else None,
                     "points": pts.get(i), "finish": finish.get(i), "played": i in pts,
                     **{s: ((lists[s] + dnp.get(s, [])).index(i) + 1 if i in lists[s] + dnp.get(s, []) else None)
                        for s in lists}}
                    for i in sorted(every, key=lambda i: finish.get(i, 9999))],
    }
    path = ROOT / "data" / "scores" / f"{stem}-{fmt}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")

    if not quiet:
        print(f"Week {week} {pos} ({fmt}), shared pool = {len(shared)} players ranked by all creators")
        print(f"{'creator':40} {'pairs ok (shared)':>18} {'pairs ok (own list)':>20} {'spearman':>9} {'MAE':>6} {'top12':>6} {'top24':>6} {'top12 pts':>9}")
        for s in scores:
            print(f"{s['creator']:40} {s['pairwise_accuracy_shared']:>17.1%} {s['pairwise_accuracy_full_list']:>19.1%} "
                  f"{s['spearman_shared']:>9.3f} {s['mean_rank_error_shared']:>6.2f} {s['top12_hits']:>4}/12 {s['top24_hits']:>4}/24 {s['top12_points']:>9}")
        print(f"wrote {path.relative_to(ROOT)}")
    return out


def score_season(season, pos, fmt):
    roster = load_roster(season, pos)
    weeks = sorted(int(re.search(r"week(\d+)", p.name).group(1))
                   for p in (ROOT / "data" / "rankings").glob(f"{season}-week*-{pos.lower()}.json")
                   if (ROOT / "data" / "results" / p.name).exists())
    tally = {}
    for w in weeks:
        wk = score_week(season, w, pos, fmt, roster, quiet=True)
        best = wk["scores"][0]["pairwise_accuracy_shared"]
        for s in wk["scores"]:
            t = tally.setdefault(s["id"], {"id": s["id"], "creator": s["creator"], "weeks": [], "right": 0, "total": 0,
                                           "wins": 0, "top12_hits": 0, "top24_hits": 0, "top12_points": 0.0,
                                           "spearman": [], "weekly": {}})
            t["weeks"].append(w)
            t["right"] += s["pairwise_shared"][0]
            t["total"] += s["pairwise_shared"][1]
            t["wins"] += s["pairwise_accuracy_shared"] == best
            t["top12_hits"] += s["top12_hits"]
            t["top24_hits"] += s["top24_hits"]
            t["top12_points"] += s["top12_points"]
            t["spearman"].append(s["spearman_shared"])
            t["weekly"][w] = s["pairwise_accuracy_shared"]
    board = []
    for t in tally.values():
        n = len(t["weeks"])
        board.append({
            "id": t["id"], "creator": t["creator"], "weeks_scored": n,
            "pairwise_accuracy_shared": round(t["right"] / t["total"], 4),
            "pairwise_shared": [t["right"], t["total"]],
            "avg_weekly_accuracy": round(sum(t["weekly"].values()) / n, 4),
            "weeks_won": t["wins"],
            "avg_spearman": round(sum(t["spearman"]) / n, 4),
            "top12_hit_rate": round(t["top12_hits"] / (12 * n), 4),
            "top24_hit_rate": round(t["top24_hits"] / (24 * n), 4),
            "avg_top12_points": round(t["top12_points"] / n, 1),
            "weekly_accuracy": t["weekly"],
        })
    board.sort(key=lambda b: -b["pairwise_accuracy_shared"])
    path = ROOT / "data" / "scores" / f"{season}-season-{pos.lower()}-{fmt}.json"
    path.write_text(json.dumps({"season": int(season), "position": pos, "scoring": fmt, "weeks": weeks,
                                "leaderboard": board}, indent=1), encoding="utf-8")

    print(f"{season} season {pos} ({fmt}), weeks {weeks}")
    print(f"{'creator':40} {'weeks':>5} {'pairs ok':>15} {'acc':>6} {'avg wk':>7} {'won':>4} {'rho':>6} {'top12':>6} {'top24':>6} {'top12 pts':>9}")
    for b in board:
        print(f"{b['creator']:40} {b['weeks_scored']:>5} {b['pairwise_shared'][0]:>7}/{b['pairwise_shared'][1]:<7} "
              f"{b['pairwise_accuracy_shared']:>6.1%} {b['avg_weekly_accuracy']:>7.1%} {b['weeks_won']:>4} {b['avg_spearman']:>6.3f} "
              f"{b['top12_hit_rate']:>6.0%} {b['top24_hit_rate']:>6.0%} {b['avg_top12_points']:>9}")
    print("weekly accuracy (shared pool):")
    for b in board:
        print(f"  {b['id']:12} " + " ".join(f"w{w}:{a:.0%}" for w, a in b["weekly_accuracy"].items()))
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["2026", "11", "WR"]
    season, week, pos = a[0], a[1], a[2]
    fmt = a[3] if len(a) > 3 else "ppr"
    if week == "season":
        score_season(season, pos, fmt)
    else:
        score_week(season, week, pos, fmt, load_roster(season, pos))

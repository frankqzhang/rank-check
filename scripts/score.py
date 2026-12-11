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

Headline metric - surprise calls:
  A player's consensus rank is the average of every creator's rank for him. A "surprise" is a player who
  finished more than SURPRISE_SPOTS places from that consensus (12 for WR and RB, 8 for QB and TE,
  whose boards are only 15-24 deep): a breakout if he finished better,
  a bust if worse. On each surprise, a creator who ranked him on the right side of the consensus (higher
  for a breakout, lower for a bust) gets a hit, the wrong side a miss, and exactly on it a push.
  Busts are far more common than breakouts (a player can fall 40 places but can't rise above 1st),
  so two headline scores are reported:
    balanced_accuracy  the breakout hit rate and the bust hit rate, averaged (each kind counts equally)
    breakout_accuracy  the breakout hit rate alone
  (bust_accuracy and surprise_accuracy = all hits / all calls are kept too.) Boards run to different lengths, so each week every board
  is cut at the length of the shortest one: a player ranked past that point, or not at all, counts as
  ranked one place past it. Players who did not play are left out.

Accuracy gap (adapted from FantasyPros' draft-accuracy method to weekly boards):
  Every rank slot is worth the points the player finishing there scores in a typical week: the average over
  every regular-season week of the three seasons before the one being graded (data/history, from
  fetch_history.py). A creator's gap on a player is |value of the slot they ranked him - value of the slot he
  finished|. The graded pool is the consensus top N plus the actual top N, N = the shortest board that week.
  A pool player missing from a board is ranked one past the end of that board; if he is in the pool only
  because he finished top N, he gets whichever is worse, that or one past his consensus rank. A player a
  creator ranked inside the top N who ended up outside the pool adds a penalty: how much worse the creator's
  gap on him was than the average creator's (nothing if better). Gaps are weighted by consensus rank, full
  weight down to GAP_WEIGHT[pos][0] and sliding to half weight at GAP_WEIGHT[pos][1].
    accuracy_gap  weighted gaps plus penalties, divided by the pool's total weight: points off per player.
                  Lower is better. The season figure pools every week the creator ranked.
  Players who did not play are left out, as everywhere else.

Other metrics:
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
from functools import lru_cache
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
SURPRISE_SPOTS = {"WR": 12, "RB": 12, "QB": 8, "TE": 8}  # per position; QB and TE boards are about half as deep
# accuracy gap weights by consensus rank: full weight through the first number, half weight from the second on
# (roughly the weekly starters in a 12-team league, then the next tier of streamers)
GAP_WEIGHT = {"WR": (24, 36), "RB": (24, 36), "QB": (12, 18), "TE": (12, 18)}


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


def surprise_calls(board, finish, pts, names, spots):
    """board: {creator: {player_id: board rank}}; finish/pts: only players who played.

    Returns (per-creator tallies, list of surprises, depth the boards were cut at). Ranks reported in
    the output are the real board ranks (None = not on the board), even past the cut."""
    ids = list(board)
    depth = min(len(r) for r in board.values())
    cap = {c: {pid: r for pid, r in board[c].items() if r <= depth} for c in ids}
    universe = {pid for c in ids for pid in cap[c] if pid in finish}
    tally = {c: {"hits": 0, "misses": 0, "pushes": 0, "breakout": [0, 0], "bust": [0, 0], "calls": []} for c in ids}
    found = []
    for pid in universe:
        ranks = {c: cap[c].get(pid, depth + 1) for c in ids}
        cons = sum(ranks.values()) / len(ranks)
        f = finish[pid]
        kind = "breakout" if f < cons - spots else "bust" if f > cons + spots else None
        if not kind:
            continue
        item = {"player": names[pid], "consensus": round(cons, 1), "finish": f, "points": pts[pid], "kind": kind,
                "ranks": {c: board[c].get(pid) for c in ids}, "right": [], "wrong": []}
        for c in ids:
            lean = cons - ranks[c]  # > 0: this creator ranked him higher than the consensus
            t = tally[c]
            if abs(lean) < 1e-9:
                t["pushes"] += 1
                continue
            hit = (lean > 0) == (kind == "breakout")
            t["hits" if hit else "misses"] += 1
            t[kind][0 if hit else 1] += 1
            item["right" if hit else "wrong"].append(c)
            t["calls"].append({"player": names[pid], "rank": board[c].get(pid), "consensus": round(cons, 1),
                               "finish": f, "points": pts[pid], "kind": kind, "hit": hit,
                               "lean": round(abs(lean), 1), "gap": round(abs(f - cons), 1)})
        found.append(item)
    found.sort(key=lambda x: -abs(x["finish"] - x["consensus"]))
    out = {}
    for c, t in tally.items():
        n = t["hits"] + t["misses"]
        pick = lambda calls, hit: max((x for x in calls if x["hit"] == hit), key=lambda x: (x["lean"], x["gap"]), default=None)
        broke = [x for x in t["calls"] if x["kind"] == "breakout"]
        out[c] = {"surprise_accuracy": round(t["hits"] / n, 4) if n else None,
                  "surprise_calls": [t["hits"], n], "surprise_pushes": t["pushes"],
                  "breakout_calls": t["breakout"], "bust_calls": t["bust"],
                  **split_rates(t["breakout"], t["bust"]),
                  "best_call": pick(t["calls"], True), "worst_call": pick(t["calls"], False),
                  "best_breakout_call": pick(broke, True), "worst_breakout_call": pick(broke, False)}
    return out, found, depth


def hit_rate(calls):
    """[hits, misses] -> hits / (hits + misses), or None with no calls."""
    return round(calls[0] / (calls[0] + calls[1]), 4) if calls[0] + calls[1] else None


def split_rates(breakout, bust):
    br, bu = hit_rate(breakout), hit_rate(bust)
    both = [x for x in (br, bu) if x is not None]
    return {"breakout_accuracy": br, "bust_accuracy": bu,
            "balanced_accuracy": round(sum(both) / len(both), 4) if both else None}


@lru_cache(maxsize=None)
def slot_values(season, pos, fmt):
    """Points scored by the Nth-best player at the position in a typical week (index 0 = 1st), averaged over
    every regular-season week of the three seasons before `season`."""
    weeks = []
    for s in range(int(season) - 3, int(season)):
        path = ROOT / "data" / "history" / f"{s}-{pos.lower()}.json"
        if not path.exists():
            raise SystemExit(f"missing {path.relative_to(ROOT)}: run python scripts/fetch_history.py {s} {s} {pos}")
        weeks += [w[fmt] for w in json.loads(path.read_text(encoding="utf-8"))["weeks"].values()]
    out = []
    for k in range(max(len(w) for w in weeks)):
        got = [w[k] for w in weeks if len(w) > k]
        out.append(sum(got) / len(got))
    return out


def slot_value(values, rank):
    """Value of a (possibly tied, so fractional) rank slot; ranks past the table take its last value."""
    if rank >= len(values):
        return values[-1]
    lo = int(rank)
    return values[lo - 1] + (rank - lo) * (values[lo] - values[lo - 1])


def accuracy_gaps(board, finish, names, values, pos):
    """board: {creator: {player_id: board rank}}; finish: actual rank of every player who played.

    Returns ({creator: gap fields}, depth). See the module notes for the method."""
    ids = list(board)
    depth = min(len(r) for r in board.values())
    last = {c: max(board[c].values()) for c in ids}
    # consensus order of every ranked player who played, from the boards cut at the shortest one
    ranked = [pid for pid in {p for c in ids for p in board[c]} if pid in finish]
    cons = {pid: sum(r if (r := board[c].get(pid)) and r <= depth else depth + 1 for c in ids) / len(ids) for pid in ranked}
    order = dict(zip(ranked, avg_ranks([cons[p] for p in ranked]))) if ranked else {}
    in_cons = {pid for pid, o in order.items() if o <= depth}
    pool = in_cons | {pid for pid, f in finish.items() if f <= depth}
    lo, hi = GAP_WEIGHT[pos]

    def weight(pid):
        o = order.get(pid)
        if o is None or o >= hi:
            return 0.5
        return 1.0 if o <= lo else 1 - 0.5 * (o - lo) / (hi - lo)

    def predicted(c, pid):
        r = board[c].get(pid)
        if r is not None:
            return r
        if pid in in_cons:
            return last[c] + 1
        return max(last[c] + 1, order.get(pid, len(order) + 1) + 1)

    def gap(c, pid):
        return abs(slot_value(values, predicted(c, pid)) - slot_value(values, finish[pid]))

    total_weight = sum(weight(p) for p in pool)
    out = {}
    for c in ids:
        misses = [(weight(p) * gap(c, p), p) for p in pool]
        penalties = []
        for p, r in board[c].items():
            if r <= depth and p in finish and p not in pool:
                avg = sum(gap(o, p) for o in ids) / len(ids)
                if gap(c, p) > avg:
                    penalties.append((weight(p) * (gap(c, p) - avg), p))
        total = sum(m for m, _ in misses) + sum(m for m, _ in penalties)
        worst = sorted(misses + penalties, key=lambda x: -x[0])[:3]
        out[c] = {"accuracy_gap": round(total / total_weight, 2), "gap_total": round(total, 2),
                  "gap_weight": round(total_weight, 2), "gap_pool": len(pool), "gap_penalties": len(penalties),
                  "biggest_gaps": [{"player": names[p], "rank": board[c].get(p), "finish": finish[p],
                                    "gap": round(m, 1)} for m, p in worst]}
    return out, depth


HEADLINES = {"balanced": "balanced_accuracy", "breakouts": "breakout_accuracy"}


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

    lists, dnp, board = {}, {}, {}
    for src in rankings["sources"]:
        ids = []
        for e in src["rankings"]:
            pid = match(e, roster)["player_id"]
            board.setdefault(src["id"], {}).setdefault(pid, e["rank"])
            (ids if pid in pts else dnp.setdefault(src["id"], [])).append(pid)
        lists[src["id"]] = ids
    calls, found, depth = surprise_calls(board, finish, pts, names, SURPRISE_SPOTS[pos])
    gaps_by, _ = accuracy_gaps(board, finish, names, slot_values(season, pos, fmt), pos)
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
            **calls[src["id"]],
            **gaps_by[src["id"]],
        })
    scores.sort(key=lambda s: (-(s["balanced_accuracy"] or 0), -s["pairwise_accuracy_shared"]))

    every = set().union(*lists.values()) | {i for v in dnp.values() for i in v}
    out = {
        "season": int(season), "week": int(week), "position": pos, "scoring": fmt,
        "players_who_played": len(played),
        "shared_pool": [names[i] for i in sorted(shared, key=lambda i: -pts[i])],
        "surprise_spots": SURPRISE_SPOTS[pos], "surprise_depth": depth, "surprises": found,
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
        print(f"Week {week} {pos} ({fmt}): {len(found)} surprises (boards cut at {depth}), "
              f"shared pool = {len(shared)} players ranked by all creators")
        print(f"{'creator':40} {'surprises':>10} {'pairs ok (shared)':>18} {'pairs ok (own list)':>20} {'spearman':>9} {'MAE':>6} {'top12':>6} {'top24':>6} {'top12 pts':>9}")
        for s in scores:
            sc = f"{s['surprise_calls'][0]}/{s['surprise_calls'][1]}"
            print(f"{s['creator']:40} {sc:>10} {s['pairwise_accuracy_shared']:>17.1%} {s['pairwise_accuracy_full_list']:>19.1%} "
                  f"{s['spearman_shared']:>9.3f} {s['mean_rank_error_shared']:>6.2f} {s['top12_hits']:>4}/12 {s['top24_hits']:>4}/24 {s['top12_points']:>9}")
        print(f"wrote {path.relative_to(ROOT)}")
    return out


def score_season(season, pos, fmt):
    roster = load_roster(season, pos)
    # a week counts only when at least two creators ranked it: with one board there is nobody to compare against
    weeks = sorted(int(re.search(r"week(\d+)", p.name).group(1))
                   for p in (ROOT / "data" / "rankings").glob(f"{season}-week*-{pos.lower()}.json")
                   if (ROOT / "data" / "results" / p.name).exists()
                   and len(json.loads(p.read_text(encoding="utf-8"))["sources"]) >= 2)
    tally, surprises = {}, 0
    for w in weeks:
        wk = score_week(season, w, pos, fmt, roster, quiet=True)
        surprises += len(wk["surprises"])
        best = max(s["pairwise_accuracy_shared"] for s in wk["scores"])
        best_gap = min(s["accuracy_gap"] for s in wk["scores"])
        best_by = {m: max((s[f] for s in wk["scores"] if s[f] is not None), default=None) for m, f in HEADLINES.items()}
        for s in wk["scores"]:
            t = tally.setdefault(s["id"], {"id": s["id"], "creator": s["creator"], "weeks": [], "right": 0, "total": 0,
                                           "wins": 0, "top12_hits": 0, "top24_hits": 0, "top12_points": 0.0,
                                           "spearman": [], "weekly": {}, "s_hits": 0, "s_calls": 0, "s_push": 0,
                                           "breakout": [0, 0], "bust": [0, 0],
                                           "gap_total": 0.0, "gap_weight": 0.0, "gap_wins": 0, "gap_weekly": {},
                                           "wins_by": {m: 0 for m in HEADLINES}, "weekly_by": {m: {} for m in HEADLINES}})
            t["weeks"].append(w)
            t["s_hits"] += s["surprise_calls"][0]
            t["s_calls"] += s["surprise_calls"][1]
            t["s_push"] += s["surprise_pushes"]
            for k in ("breakout", "bust"):
                t[k] = [a + b for a, b in zip(t[k], s[f"{k}_calls"])]
            for m, f in HEADLINES.items():
                t["wins_by"][m] += best_by[m] is not None and s[f] == best_by[m]
                t["weekly_by"][m][w] = s[f]
            t["gap_total"] += s["gap_total"]
            t["gap_weight"] += s["gap_weight"]
            t["gap_wins"] += s["accuracy_gap"] == best_gap
            t["gap_weekly"][w] = s["accuracy_gap"]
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
            "surprise_accuracy": round(t["s_hits"] / t["s_calls"], 4) if t["s_calls"] else None,
            "surprise_calls": [t["s_hits"], t["s_calls"]], "surprise_pushes": t["s_push"],
            "breakout_calls": t["breakout"], "bust_calls": t["bust"], **split_rates(t["breakout"], t["bust"]),
            "weeks_won": t["wins_by"]["balanced"], "weeks_won_by": t["wins_by"], "weekly_by": t["weekly_by"],
            "accuracy_gap": round(t["gap_total"] / t["gap_weight"], 2), "weeks_won_gap": t["gap_wins"],
            "weekly_gap": t["gap_weekly"],
            "pairwise_accuracy_shared": round(t["right"] / t["total"], 4),
            "pairwise_shared": [t["right"], t["total"]],
            "avg_weekly_accuracy": round(sum(t["weekly"].values()) / n, 4),
            "weeks_won_pairs": t["wins"],
            "avg_spearman": round(sum(t["spearman"]) / n, 4),
            "top12_hit_rate": round(t["top12_hits"] / (12 * n), 4),
            "top24_hit_rate": round(t["top24_hits"] / (24 * n), 4),
            "avg_top12_points": round(t["top12_points"] / n, 1),
            "weekly_accuracy": t["weekly"],
        })
    board.sort(key=lambda b: (-(b["balanced_accuracy"] or 0), -b["surprise_calls"][0]))
    path = ROOT / "data" / "scores" / f"{season}-season-{pos.lower()}-{fmt}.json"
    path.write_text(json.dumps({"season": int(season), "position": pos, "scoring": fmt, "weeks": weeks,
                                "surprise_spots": SURPRISE_SPOTS[pos], "surprises": surprises,
                                "leaderboard": board}, indent=1), encoding="utf-8")

    print(f"{season} season {pos} ({fmt}), weeks {weeks}: {surprises} surprises "
          f"(finished more than {SURPRISE_SPOTS[pos]} places from the consensus rank)")
    print(f"{'creator':40} {'balanced':>8} {'won':>4} {'breakouts':>16} {'won':>4} {'busts':>14} {'all':>14}")
    pr = lambda r: f"{r:.1%}" if r is not None else "-"
    for b in board:
        print(f"{b['creator']:40} {pr(b['balanced_accuracy']):>8} {b['weeks_won_by']['balanced']:>4} "
              f"{'%d-%d' % tuple(b['breakout_calls']):>8} {pr(b['breakout_accuracy']):>7} {b['weeks_won_by']['breakouts']:>4} "
              f"{'%d-%d' % tuple(b['bust_calls']):>7} {pr(b['bust_accuracy']):>6} "
              f"{b['surprise_calls'][0]:>4}/{b['surprise_calls'][1]:<4} {pr(b['surprise_accuracy']):>6}")
    print(f"accuracy gap (points off per player, lower is better; weeks won):")
    for b in sorted(board, key=lambda b: b["accuracy_gap"]):
        print(f"  {b['creator']:40} {b['accuracy_gap']:>6.2f} {b['weeks_won_gap']:>4}")
    print(f"{'creator':40} {'weeks':>5} {'pairs ok':>15} {'acc':>6} {'avg wk':>7} {'won':>4} {'rho':>6} {'top12':>6} {'top24':>6} {'top12 pts':>9}")
    for b in board:
        print(f"{b['creator']:40} {b['weeks_scored']:>5} {b['pairwise_shared'][0]:>7}/{b['pairwise_shared'][1]:<7} "
              f"{b['pairwise_accuracy_shared']:>6.1%} {b['avg_weekly_accuracy']:>7.1%} {b['weeks_won_pairs']:>4} {b['avg_spearman']:>6.3f} "
              f"{b['top12_hit_rate']:>6.0%} {b['top24_hit_rate']:>6.0%} {b['avg_top12_points']:>9}")
    print("weekly accuracy (shared pool):")
    for b in board:
        print(f"  {b['id']:12} " + " ".join(f"w{w}:{a:.0%}" for w, a in b["weekly_accuracy"].items()))
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["2026", "11", "WR"]
    season, week, pos = a[0], a[1], a[2].upper()
    fmt = a[3] if len(a) > 3 else "ppr"
    if week == "season":
        score_season(season, pos, fmt)
    else:
        score_week(season, week, pos, fmt, load_roster(season, pos))

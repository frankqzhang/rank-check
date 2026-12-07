"""Turn transcribed boards (data/rankings/boards/<season>-week<N>-<pos>.txt) into ranking JSON.

Board text format, one section per creator id from data/videos.json (videos.<season>.<POS>.<week>):

    ## ffr
    captured: where in the video the board was read
    S: Ja'Marr Chase | CeeDee Lamb
    A: Parker Washington @JAX | ...      <- "@TEAM" pins an ambiguous or last-name-only player
    skip: 6, 33                           <- optional: board numbers that were never filled

Players are listed in the creator's final order, tier by tier.
Usage: python scripts/build_rankings.py            (rebuilds every board file)
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = json.loads((ROOT / "data" / "videos.json").read_text(encoding="utf-8"))


def parse(path):
    season, week, pos = re.match(r"(\d+)-week(\d+)-(\w+)\.txt", path.name).groups()
    sources, cur = [], None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") and not line.startswith("## "):
            continue
        if line.startswith("## "):
            sid = line[3:].strip()
            meta, video = VIDEOS[sid], VIDEOS[sid]["videos"][season][pos.upper()][week]
            cur = {"id": sid, "creator": meta["creator"], "channel_url": meta["channel_url"],
                   "video_id": video["id"], "video_url": f"https://www.youtube.com/watch?v={video['id']}",
                   "title": video["title"], "published": video["published"], "captured_from": "", "rankings": []}
            sources.append(cur)
            continue
        label, _, rest = line.partition(":")
        if label == "captured":
            cur["captured_from"] = rest.strip()
        elif label == "note":
            cur["captured_from"] += ("; " if cur["captured_from"] else "") + rest.strip()
        else:
            for name in filter(None, (n.strip() for n in rest.split("|"))):
                entry = {"rank": len(cur["rankings"]) + 1, "tier": label.strip()}
                if " @" in name:
                    name, team = name.rsplit(" @", 1)
                    entry["team"] = team.strip()
                entry["player"] = name.strip()
                cur["rankings"].append({k: entry[k] for k in ("rank", "tier", "player", "team") if k in entry})
    out = {"season": int(season), "week": int(week), "position": pos.upper(),
           "notes": "Order is each creator's final on-screen board. 'team' is only set where a name is "
                    "ambiguous or shown with a last name only; it is used to match players to stats.",
           "sources": sources}
    dest = ROOT / "data" / "rankings" / f"{season}-week{week}-{pos}.json"
    dest.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{dest.relative_to(ROOT)}: " + ", ".join(f"{s['id']}={len(s['rankings'])}" for s in sources))


if __name__ == "__main__":
    for p in sorted((ROOT / "data" / "rankings" / "boards").glob("*.txt")):
        parse(p)

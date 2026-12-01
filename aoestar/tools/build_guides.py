#!/usr/bin/env python3
"""AOEStar route builder.

Turns aoestar/farms/farms.json (from find_farms.py) into Polestar guides,
one per faction, levels 10 to 60:

  * a farm step for each level window: the best AOE pack for that level
    (pack size, respawn speed, quests that sync with it, fewer zone hops),
    with `level <N> grind <mob>` so the arrow leads to the pack;
  * the quests whose every objective is those mobs, accepted on the way
    (optional) and handed in by a step that only shows once complete;
  * opt-in dungeon stops (`when dungeon "<Name>"`) at each dungeon's level.

Every id and coordinate comes from Polestar's data. Run from the checkout:

    python3 aoestar/tools/build_guides.py
"""
import json
import os
import re
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "data", "forever")
OUT = os.path.join(ROOT, "aoestar", "guides")

START_LEVEL, END_LEVEL = 10, 60

# Dungeons Polestar's routes know, with the level the game tunes each to
# (client table LFGDungeons + ContentTuning). The stop is offered from two
# levels under it. City dungeons in the other side's capital are left out.
DUNGEONS = [
    ("Ragefire Chasm", 13, "Horde"),
    ("The Hall of Thanes", 13, "Alliance"),
    ("Ruins of Lordaeron", 15, "Horde"),
    ("The Deadmines", 16, None),
    ("Wailing Caverns", 17, None),
    ("Shadowfang Keep", 18, None),
    ("Blackfathom Deeps", 22, None),
    ("The Stockade", 23, "Alliance"),
    ("Razorfen Kraul", 24, None),
    ("Gnomeregan", 25, None),
    ("Excavation Site: Wetlands", 26, None),
    ("City of Dalaran", 28, None),
    ("Scarlet Monastery", 30, None),
    ("Razorfen Downs", 34, None),
    ("Uldaman", 35, None),
    ("Zul'Farrak", 42, None),
    ("Maraudon", 42, None),
    ("The Temple of Atal'Hakkar", 45, None),
    ("Blackrock Depths", 48, None),
    ("Blackrock Spire", 53, None),
    ("Dire Maul", 54, None),
    ("Stratholme", 55, None),
    ("Scholomance", 57, None),
]

ALLIANCE_RACES = 1 | 4 | 8 | 64
HORDE_RACES = 2 | 16 | 32 | 128


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def zone_use():
    """How often each side's Polestar routes are in each zone."""
    use = {}
    for side in ("alliance", "horde"):
        c = Counter()
        for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "guides", "forever", side)):
            for fn in files:
                if fn.endswith(".guide"):
                    with open(os.path.join(dirpath, fn), encoding="utf-8") as f:
                        for line in f:
                            m = re.match(r"\s*zone (?!map)(.+?)\s*$", line)
                            if m:
                                c[m.group(1)] += 1
        use[side.capitalize()] = c
    return use


def allowed_zone(zone, side, use):
    other = "Horde" if side == "Alliance" else "Alliance"
    # The other side's land: its routes are there three times as often as ours.
    return not (use[other][zone] >= 10 and use[other][zone] >= 3 * use[side][zone])


def side_ok(quest, side, npcs):
    races = quest.get("races")
    if races:
        return bool(races & (ALLIANCE_RACES if side == "Alliance" else HORDE_RACES))
    for n in quest["start"].get("npc", []):
        f = (npcs.get(str(n)) or {}).get("faction")
        if f in ("A", "H") and f != side[0]:
            return False
    return True


def synced_goals(quest, mob_ids, items):
    """Goal lines for the quest's objectives this pack's mobs finish, and
    whether they finish all of them. None when they finish none."""
    goals, rest = [], 0
    for idx, o in enumerate(quest["objectives"], 1):
        if o["type"] == "kill" and o.get("id") in mob_ids:
            goals.append(f'kill {o["id"]} x{o.get("count") or 1} quest {quest["id"]}.{idx} optional')
            continue
        if o["type"] == "item" and o.get("id"):
            droppers = {int(d) for d in ((items.get(str(o["id"])) or {}).get("drops", {}).get("npc") or {})}
            if droppers & mob_ids and len(droppers) <= 20:
                goals.append(f'collect {o["id"]} x{o.get("count") or 1} quest {quest["id"]}.{idx} optional')
                continue
        rest += 1
    if not goals:
        return None
    return goals, rest == 0


def technique(level):
    if level < 20:
        return ("Gather the pack, Frost Nova, then Arcane Explosion until they break free; "
                "step back and repeat.")
    if level < 26:
        return "Gather the pack, Frost Nova, then kite it through Blizzard."
    return "Gather the pack, Frost Nova, Blizzard, and finish with Cone of Cold."


def build(side, farms, quests, npcs, items, use, summary):
    pool = []
    for f in farms:
        if not allowed_zone(f["zone"], side, use):
            continue
        # Forever-zone packs: only the mobs hostile to this side count.
        mobs = [m for m in f["mobs"] if m.get("hostileTo", "both") in ("both", side)]
        if not mobs:
            continue
        if len(mobs) < len(f["mobs"]):
            lv = [x for m in mobs for x in m["level"]]
            f = dict(f, mobs=mobs, packSize=max(m["count"] for m in mobs), mobLevels=[min(lv), max(lv)])
        pool.append(f)
    used_quests = set()
    steps = []
    level, zone = START_LEVEL, None
    dungeons = [d for d in DUNGEONS if d[2] in (None, side)]
    while level < END_LEVEL:
        # Dungeon stops due at this level.
        while dungeons and dungeons[0][1] - 2 <= level:
            name, tuned, _ = dungeons.pop(0)
            summary.append(("dungeon", level, name, tuned))
            steps.append("\n".join([
                f"step Dungeon: {name}",
                f'  when dungeon "{name}"',
                f"  tip Opt-in: {name} is tuned for level {tuned}. Worth a run or two for its "
                f"quests and gear; skip it to keep farming.",
                f'  enter "{name}"',
            ]))
        # Farms that suit this level: their mobs 1-4 levels under the player.
        fit = [f for f in pool if f["mobLevels"][1] <= level + 1 and f["mobLevels"][0] + 4 >= level + 1]
        if not fit:
            level += 1
            steps.append(f"step Level {level}\n  tip No tight pack for this level: quest or grind on.\n  level {level}")
            continue

        def score(f):
            q = sum(1 for qq in f["quests"] if qq["id"] not in used_quests)
            s = f["packSize"] * (300 / max(f.get("respawnSeconds") or 300, 60)) + 3 * q
            return s + (6 if f["zone"] == zone else 0)

        best = max(fit, key=score)
        # Stop before the pack's lowest mob turns gray (no experience at 5 under).
        target = min(best["mobLevels"][0] + 4, END_LEVEL)
        if target <= level:
            target = level + 1
        mob_ids = {m["id"] for m in best["mobs"]}
        main = best["mobs"][0]
        live = best.get("frame") == "live"
        # Forever's own zones are named in game but not in the reference data:
        # name them by map id, in the game's live coordinates.
        zone_line = f'map {best["map"]}' if live else best["zone"]
        suffix = " live" if live else ""

        def at(pt):
            m = f' map {pt["map"]}' if str(pt["map"]) != str(best["map"]) else ""
            return f'{m} @{pt["x"]},{pt["y"]}{suffix}'

        lines = [f'step AOE: {main["name"]} ({best["zone"]})', f"  zone {zone_line}"]
        names = ", ".join(m["name"] for m in best["mobs"][:3])
        respawn = ""
        if best.get("respawnSeconds"):
            secs = best["respawnSeconds"]
            respawn = f", back every {secs // 60} min" if secs >= 60 else f", back every {secs} s"
        lines.append(f'  tip {best["packSize"]} mobs in one pack ({names}), levels '
                     f'{best["mobLevels"][0]}-{best["mobLevels"][1]}{respawn}. {technique(level)}')
        handins = []  # (title, hand-in step)
        for q in best["quests"]:
            if q["id"] in used_quests:
                continue
            if live:
                # From Polestar's own guides: its giver, hand-in and objectives.
                if q["side"] not in ("both", side) or q["minLevel"] > level:
                    continue
                used_quests.add(q["id"])
                title = q["title"].replace('"', "'")
                lines.append(f'  accept {q["id"]} "{title}" optional{at(q["accept"])}')
                for o in q["objectives"]:
                    name = (o["name"] or "").replace('"', "'")
                    lines.append(f'  {o["kind"]} {o["id"]} "{name}" x{o["count"]} quest {q["id"]}.{o["oi"]} '
                                 f'optional @{best["x"]},{best["y"]}{suffix}')
                handins.append((q["title"], f'step Hand in: {q["title"]}\n  zone {zone_line}\n'
                                            f'  when complete {q["id"]}\n  turnin {q["id"]} "{title}"{at(q["turnin"])}'))
                continue
            quest = quests.get(str(q["id"]))
            if not quest or quest.get("classes"):
                continue
            if quest["pre"] or quest.get("preAny") or quest.get("preAll") or quest.get("escort"):
                continue
            if quest["minLevel"] > level or not side_ok(quest, side, npcs):
                continue
            # Given in this farm's zone, and finished on this pack alone.
            givers = quest["start"].get("npc", [])
            if not givers or not all(str(best["map"]) in (npcs.get(str(n)) or {}).get("spawns", {})
                                     for n in givers):
                continue
            synced = synced_goals(quest, mob_ids, items)
            if not synced or not synced[1]:
                continue
            used_quests.add(q["id"])
            lines.append(f'  accept {q["id"]} optional')
            lines.extend("  " + g for g in synced[0])
            handins.append((quest["title"], f'step Hand in: {quest["title"]}\n  when complete {q["id"]}\n'
                                            f'  turnin {q["id"]}'))
        lines.append(f'  goto {best["x"]},{best["y"]}{suffix} "AOE pack: {main["name"]}" r 30')
        # The reference data knows the classic zones' mobs: the arrow leads to their spawns.
        lines.append(f'  level {target}' + ("" if live else f' grind {main["id"]}'))
        steps.append("\n".join(lines))
        summary.append(("farm", level, target, best, [t for t, _ in handins]))
        steps.extend(step for _, step in handins)
        level, zone = target, best["zone"]

    first_zone = re.search(r"\n  zone (.+)", "\n".join(steps)).group(1)
    header = "\n".join([
        "# Generated by aoestar/tools/build_guides.py from aoestar/farms/farms.json.",
        "# Do not edit by hand: change the tool and run it again.",
        f"guide aoestar/aoe-{side.lower()}",
        f"title AOEStar: AOE farms 10-60 ({side})",
        f"faction {side}",
        f"levels {START_LEVEL}-{END_LEVEL}",
        f"zone {first_zone}",
        "keywords aoe, mage, farm, grind, blizzard, arcane explosion",
    ])
    return header + "\n\n" + "\n\n".join(steps) + "\n"


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--classic-only", action="store_true",
                    help="leave out Forever's new zones (for playtest, which needs the game client's data for them)")
    ap.add_argument("--out", default=OUT, help="folder for the .guide files (default aoestar/guides)")
    args = ap.parse_args()
    farms = load(os.path.join(ROOT, "aoestar", "farms", "farms.json"))["farms"]
    if args.classic_only:
        farms = [f for f in farms if f.get("frame") != "live"]
    quests = load(os.path.join(DATA, "quests.json"))
    npcs = load(os.path.join(DATA, "npcs.json"))
    items = load(os.path.join(DATA, "items.json"))
    use = zone_use()
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(ROOT, "package.json"), encoding="utf-8") as f:
        polestar = json.load(f)["version"]
    md = ["# AOEStar routes", "",
          f"Generated by `aoestar/tools/build_guides.py` on Polestar {polestar}'s data. "
          "Do not edit: run the tools again. In game, Polestar's arrow leads to each pack.", ""]
    for side in ("Alliance", "Horde"):
        summary = []
        text = build(side, farms, quests, npcs, items, use, summary)
        md += [f"## {side}", "", "| Levels | Where | Pack | Mob levels | Respawn | Quests that sync |",
               "|---|---|---|---|---|---|"]
        for row in summary:
            if row[0] == "dungeon":
                md.append(f"| {row[1]}+ | **Dungeon (opt-in): {row[2]}** | tuned for {row[3]} | | | |")
                continue
            _, lo, hi, f, qs = row
            mobs = ", ".join(m["name"] for m in f["mobs"][:3])
            md.append(f'| {lo}-{hi} | {f["zone"]} {f["x"]}, {f["y"]} | {f["packSize"]}: {mobs} | '
                      f'{f["mobLevels"][0]}-{f["mobLevels"][1]} | {str(f["respawnSeconds"] // 60) + " min" if f.get("respawnSeconds") else "?"} | '
                      f'{"; ".join(qs)} |')
        md.append("")
        path = os.path.join(args.out, f"aoe-{side.lower()}.guide")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {os.path.relpath(path, ROOT)}: {text.count(chr(10) + 'step ')} steps")
    if not args.classic_only:
        with open(os.path.join(ROOT, "aoestar", "ROUTES.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md))


if __name__ == "__main__":
    main()

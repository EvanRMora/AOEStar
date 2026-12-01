# AOEStar

**AOE leveling for World of Warcraft: Forever, built on [Polestar](https://github.com/fitzforge/polestar).**

AOEStar is a fork of Polestar with one addition: a dedicated AOE guide, levels 10 to 60, for Alliance
and Horde. It takes you from one tight pack of mobs to the next as you level. It also picks up the
quests you can finish on those same mobs, and offers a dungeon stop when one is at your level.
Polestar's arrow walks you to every pack.

Everything else (the arrow, the guide window, every Polestar guide) is Polestar's, merged in every day.

## What the guide does

- **Follows Treymanblok's AOE mage video.** From level 13 the route uses the spots recommended in
  [The ULTIMATE AOE Mage Leveling Guide 1-60! – WoW Forever](https://youtu.be/xXbuaMev_dk), at the
  video's level ranges and with its best picks first. Its other spots for the same levels are shown as
  alternatives. Each camp is matched to real mobs in Polestar's data, which supplies the coordinates
  ([aoestar/video/spots.json](../aoestar/video/spots.json)). The video's prep, pulling advice,
  rotations and talent plan are notes on the steps where they apply, with a Frost respec stop at 26.
- **Picks a farm for every other level.** Each step is a tight pack: 8 or more non-elite, non-rare mobs within
  pulling range, all about the same level, 1 to 4 levels under you. Faster respawns and bigger packs
  score higher. Staying in the same zone counts in a farm's favour, and the other faction's home zones
  are left out. You farm each pack until its lowest mob is about to turn gray, then move on.
- **Suggests the quests that sync.** When every objective of a nearby quest is done on that pack's mobs,
  the step offers it (optional). A hand-in step appears once the quest is complete.
- **Says when to go to dungeons.** The video's low dungeons together at 20 (with its staff goals), then each other dungeon at its level, up to
  Scholomance. Polestar asks whether you want to run it; skip it and the route
  carries on farming.
- **Knows Forever's new zones.** The video's Riverglades spots are placed from the spawn spots in
  Polestar's own guides for that zone. Packs in Shen'dralas and Mount Hyjal come from the same source
  and are used for any level the video leaves open.

The whole route, level by level, is in [aoestar/ROUTES.md](../aoestar/ROUTES.md).

## Install

Download the newest release from this repository's **Releases** page:

- **AOEStar-with-Polestar-<version>.zip**: Polestar and AOEStar together. Unzip it into
  `World of Warcraft/_forever_/Interface/AddOns`.
- **PolestarPack_AOEStar-<version>.zip**: only the AOEStar guides, if you already run Polestar
  (from CurseForge or the Polestar Client).

In game, open Polestar's guide menu → **Community guides** → **AOEStar**, and pick your faction's route.

## How it stays up to date

The **AOEStar sync** workflow (`.github/workflows/aoestar-sync.yml`) runs every day at 07:37 UTC:

1. It merges Polestar's release branch (`fitzforge/polestar` `main`) into this fork.
2. It rebuilds the farms and guides from the merged Polestar's data, then lints, compiles and
   playtests them.
3. It pushes the result. When anything changed, it publishes a release with both zips.
4. A merge conflict or a failed check opens an issue here, and nothing broken is pushed.

Polestar's own workflows (Discord bots, CurseForge uploads, issue bots) are switched off in this fork by
the same job; only `aoestar-*` workflows run.

**One-time setup** after creating the fork:

1. Actions tab → enable workflows, then run **AOEStar sync** once by hand (*Run workflow*).
2. Add a repository secret **`AOESTAR_SYNC_TOKEN`**: a fine-grained token for this repository with
   *Contents* and *Workflows* read/write. GitHub does not let the built-in token push Polestar's changes
   to its own workflow files. Without the secret, the sync opens an issue the first time that happens.

## How it is built

Nothing in the guide is typed by hand. Every mob, quest, coordinate and dungeon comes from Polestar's data:

| File | What it does |
|---|---|
| [`aoestar/tools/find_farms.py`](../aoestar/tools/find_farms.py) | Finds the packs in Polestar's reference data (every spawn point, level and respawn timer), and for Forever's new zones in its compiled guides; pairs each with its quests. Writes `aoestar/farms/farms.json`. |
| [`aoestar/tools/build_guides.py`](../aoestar/tools/build_guides.py) | Walks levels 10 to 60 per faction, picks the best pack for each level window, and writes the `.guide` files and `ROUTES.md`. |
| [`aoestar/tools/ci.sh`](../aoestar/tools/ci.sh) | Builds Polestar's `forge`, fetches Polestar's public data pack, rebuilds and checks everything. |
| [`aoestar/guides/`](../aoestar/guides) | The generated guides, in Polestar's guide format. |

To change the route, change the tools (for example the pull radius, the level window or the dungeon list in
`build_guides.py`) and run `aoestar/tools/ci.sh`. The **AOEStar check** workflow runs the same on every
pull request.

## Licence

AOEStar is a fork of Polestar and, like it, is free software under the GNU General Public License,
version 3 ([LICENSE](../LICENSE), [LICENSE-EXCEPTION.md](../LICENSE-EXCEPTION.md)). Polestar is by
the Polestar authors; its data sources and credits are in [THIRD_PARTY.md](../THIRD_PARTY.md).
AOEStar is not made or endorsed by the Polestar authors. Report AOEStar issues here, not to Polestar.

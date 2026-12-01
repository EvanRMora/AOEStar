#!/usr/bin/env bash
# AOEStar: rebuild and check the AOE guides against this checkout's Polestar.
#
#   aoestar/tools/ci.sh            # build forge, fetch data, regenerate, lint, playtest
#   SKIP_FORGE_BUILD=1 aoestar/tools/ci.sh   # forge already on PATH
#   SKIP_DATA=1 aoestar/tools/ci.sh          # data/forever and data/sources already there
#
# Needs Node 24+, Lua 5.1, Rust (cargo), Python 3. Run from the checkout root.
set -euo pipefail

root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"

if [ -z "${SKIP_FORGE_BUILD:-}" ]; then
  echo "::group::Build forge"
  (cd rust && cargo build --release --locked -q -p forge)
  echo "::endgroup::"
  export PATH="$root/rust/target/release:$PATH"
fi

if [ -z "${SKIP_DATA:-}" ]; then
  echo "::group::Polestar's public data"
  # The public data pack (forge data fetch), then the reference data from it,
  # offline: the pack holds every source the build needs.
  forge data fetch
  pack="${POLESTAR_DATA_PACK:-${XDG_DATA_HOME:-$HOME/.local/share}/polestar/data-pack}"
  forge data build --offline --accept --sources "$pack/data/sources"
  # The compiler reads the game's instance maps from data/sources (a dungeon
  # step's map id); the public pack holds them.
  [ -e data/sources ] || ln -s "$pack/data/sources" data/sources
  echo "::endgroup::"
fi

echo "::group::Regenerate farms and guides"
python3 -I aoestar/tools/find_farms.py
python3 -I aoestar/tools/build_guides.py
echo "::endgroup::"

cd aoestar
echo "::group::Lint"
lintjson="$(mktemp)"
forge guide lint --format json > "$lintjson" || true
forge guide lint
python3 -I - "$lintjson" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
ours = [x for x in d.get("diagnostics", []) if str(x.get("file", "")).startswith("guides/")]
for x in ours:
    print(f'{x["file"]}:{x.get("line")}: {x.get("severity")}: {x.get("message")}')
# Forever's new zones (Riverglades, Shen'dralas, Mount Hyjal, Zephras Isle)
# are not in the public data: lint says so for their quests, mobs and maps.
# Those warnings are expected; any other warning or error fails.
FOREVER = ("is not in data", "not in zones.json", "cannot be filled")
bad = [x for x in ours if x.get("severity") == "error"
       or (x.get("severity") == "warning" and not any(t in x.get("message", "") for t in FOREVER))]
sys.exit(1 if bad else 0)
PY
echo "::endgroup::"

echo "::group::Compile"
forge guide compile
# A `when dungeon` step without a map id never shows in game: every dungeon
# name must be one the game's instance tables know.
if grep -ohE 'k = "dungeon", name = "[^"]+"[^}]*' dist/*/Guides.lua | grep -v 'map =' | grep -q .; then
  grep -ohE 'k = "dungeon", name = "[^"]+"[^}]*' dist/*/Guides.lua | grep -v 'map =' | sort -u
  echo "::error::dungeon names above have no instance map: fix DUNGEONS in aoestar/tools/build_guides.py"
  exit 1
fi
echo "::endgroup::"

echo "::group::Playtest"
# The simulator needs the game client's data for Forever's new zones (as
# Polestar's own guides there do), so it plays the same route built from the
# classic zones only. Lint above checks every line of the real guides.
play="$(mktemp -d)"
cp pack.json "$play/"
python3 -I tools/build_guides.py --classic-only --out "$play/guides"
(cd "$play" && node "$root/tools/polestar.js" playtest --class Mage \
  && node "$root/tools/polestar.js" playtest --class Mage --dungeon "The Deadmines" \
  && node "$root/tools/polestar.js" playtest --class Mage --dungeon "Zul'Farrak")
rm -rf "$play"
echo "::endgroup::"

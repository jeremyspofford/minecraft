# Build tools (made 2026-11-14)
- `castle_renovate.py`  generator for the castle keep renovation -> console commands (output saved as `castle_renovate.commands.txt`).
- `mc_feed.py <screen-session> <commands.txt> [delay]`  paste a command list into a server console (live = `mcbedrock`).
- `scan_view.py <console.log> [--scan N] [--y 181,184] [--no-legend]`  render `[CLAUDE-SCAN]` output as top-down layer maps.
- `walkcheck.py <console.log> --scan N --start x,y,z --goal x,y,z`  no-jump walkability check on a scan (support-block coords).
- `claude-chat-bridge-pack/`  source of the "Claude Chat Bridge" add-on (v1.2 adds `scriptevent claude:scan x1 y1 z1 x2 y2 z2`).
  The LIVE server still runs v1.1 (no scanner) until it is restarted with the new copy; the lab server has v1.2.

## Workflow that works
1. LAB: copy a backup world into a second server on port 29132 (screen session `bdstest`, console recorded), load chunks with
   `tickingarea add ... true`, `scriptevent claude:scan ...`, view with scan_view.py, test paths with walkcheck.py.
2. Build the change as a generator -> commands, apply to the lab, scan, fix, repeat.
3. LIVE: `structure save <name> x1 y1 z1 x2 y2 z2 false disk true` first (undo), then mc_feed.py, then `testforblock` spot checks.
Undo of the castle renovation: `./restore.sh cmd "structure load castle_before 146 180 -214"`  (restores the whole castle area).

## Added later the same day
- `tower_reno.py <1-8|all> --towers towers.json`  renovates the generic towers (stairs, floors, rooms, roof terrace). `towers.json` has each tower's position/size/floors/palette.
- `atc_tower.py`  castle -> airport control tower (demolishes the castle, builds the tower).  `skylift_build.py`  real glass elevator (runtime logic is in the add-on).
- `remove_planes.py`  clears exactly the voxels the fake planes placed.  `scan_diff.py <log> --a N --b M [--within x1,z1,x2,z2]`  diff two scans.
- `mc_feed.py` understands a line `#sleep N` (wait N seconds, e.g. after `tickingarea add ... true`).
- add-on v1.3 (in `claude-chat-bridge-pack/`) is what runs on the live server: scanner + Sky Lift + `/c` bridge.

## City building (2026-11-16)
- `mcstruct.py`  writes `.mcstructure` files. Block `"void"` = index -1 = leave whatever is in the world untouched when loaded (`structure_void` does NOT work).
- `city_plan.py build` -> `city_plan.json`/png (zones per block).  `city_build.py <outdir> [i,j ...]` -> `<outdir>/structures/cw/metro_<i>_<j>.mcstructure` + `place_cmds.txt`.
  `bldg.py` = tower/house generators (walkable towers incl. roof, gabled houses); `station.py` = Metro Central station.
- `lab_up.sh [world-dir]`  recreates the lab server (/var/tmp/mc-lab, port 29132, screen bdstest) from a world copy + `lab-extra-packs/*`.
  `lab_city_test.sh`  fresh lab, stamp every tile, diff rail level before/after. Scanner limit is 80000 blocks per `claude:scan` (split bigger regions).
- `pack_live.sh add|remove <pack>`  install/remove a data pack on the live world with warning, backup, verify, auto-rollback.  `city_live.sh`  backup + place all tiles live.
- Lessons: stairs generators must not let later layers (deck, railing, furniture, crowns) overwrite the stair top cell / headroom - always walk-test every stairway to the roof.

## Border blend, roads v2, settlements (2026-11-16)
- World facts: natural overworld outside the designed 560x448 area; the area borders were straight cliffs. `claude:skirt` blends designed -> natural over 96 blocks (reads natural heights live);
  `claude:skirttrees` plants woods/meadow afterwards. Survey tools: `claude:hmap` + `hmap_lab.sh` + `hmap_analyze.py` (border jump statistics + picture).
- `transport2.py`  roads/rails v2 (arc alignment, DP vertical profile with min run between steps, 1:3 fill / 1:2 cut slopes, tunnels>=20 cells, bridges, stair steps on roads) ->
  `roads2.bin`, `profiles2.json`. Add-on: `claude:restore` (old corridors back to terrain, data roads_old_data.js) then `claude:roads` (new data roads_data.js).
- `tile_run.sh <lab|live> <tilefile> <job,job>`  generic tile controller (ticking area per tile, waits for the per-tile done line).  Tile lists: `skirt_tiles.txt`, `roads2_tiles.txt`.
- `settle_build.py <outdir> [name..]`  hamlets/villages/towns from the roads (lattice sites facing the nearest street, footpaths, anchors church/hall/windmill, fields) using
  `bldg2.py` (RB rotation adapter, house_tall with multi-flight stairs, barn, church, windmill, well, stall, field).  `settle_test.py` walk-tests every building in a lab.
- `place_pieces.sh <lab|lab2|live> <place_cmds.txt> [filter]`  places 64x64 structure pieces with temporary ticking areas.  `addon_update_live.sh <label>`  swaps the live add-on safely.
- Second lab: `LABDIR=/var/tmp/mc-lab2 LABSES=labtwo LABPORT=29142 lab_up.sh`. NEVER give two lab sessions names where one is a prefix of the other (screen -S matches prefixes); never `save hold` before `stop`.

## v3: real tunnels, deconflicted corridors, block-level audits (2026-11-16, later)
- Why: v2 tunnels were 5 wide x 5 high boxes; rails/roads that ran in the same corridor overwrote each other (rail bed over road, 700+ cells on the Sky corridor); the
  rasteriser left ~600 pinholes in rail beds; hanging lanterns/azaleas without support vanished on placement; old and new structure pieces overlapped (Metro tiles over Southbridge/Millbrook lots).
- `transport3.py` -> `roads3.bin`, `profiles3.json` (needs numpy: `PYTHONPATH=pylibs`):
  * distance-field rasteriser (every cell gets the distance to the curve and the owning path index: no gaps, consistent heights); slope cells must touch a placed cell.
  * tunnels: only where the rock over the WHOLE lining width gives >= 11 blocks (TUN_COVER), >= 20 cells. Rail bore 7 wide x 7 high, road bore 9 x 7, arched ceiling, 1-block stone-brick
    lining, lanterns on the arch shoulders, headwall portals (flag bit 0x40). Type codes 28-31 rail interior (k = lateral cell), 32 rail wall, 33 portal wing, 34-38 road interior, 39 road wall.
  * `displace()`: roads that run along a rail are pushed >= 13 blocks away with a smooth bump envelope (radius stays >= ~26); roads ending at a rail node stay 13 off the station. Ends: `TRIM_NODES`
    (Northgate, Westfield: two lines meeting at an angle each stop 14 short of the node), `SKIP_ROADS` (redundant stubs), a branching road starts at its parent's height.
  * world_plan.py: Ring Road west side moved to the east bank of the river (v2 ran along it on a 70-cell deck), East Road crosses the ridge north of the East line, Fair line approaches Fairground along the E-W axis.
  * `gen_road_js.py <bin> <out.js> <NAME>` writes the add-on data modules (roads_data.js = v3, roads_old_data.js = the v2 data that `claude:restore` removes).
- `claude:cmp <structure id> x y z [fix]`  block-by-block diff of a placed pack structure against the world (uses structureManager.get on pack structures; ignores stairs' computed `corner` state);
  `pieces_job.sh <lab|live> <place_cmds.txt> <cmp|wipe>` runs it (or `claude:wipe`) over all pieces with chunk-load polling -> /var/tmp/<job>_<target>.txt.
- `claude:wipe <structure id> x y z`  removes the footprint of a placed structure (every column with a non-void block: air above, natural terrain back; outside the designed area the height is
  interpolated from the nearest non-footprint columns). Used to remove all v2 settlements before the v3 ones were generated. Re-place the Metro tiles afterwards.
- `mcstruct.Struct.validate_supports()` (called by save): hanging lanterns without a full face above become standing lanterns or are dropped, plants on non-soil are dropped.
- `settle_build.py`: reads roads3/profiles3, keeps lots out of `KEEP_OUT` (Metro tile square, Sky Lift base) and out of the skirt zone, persistent leaves.
- `live_v3.sh` is the whole live pipeline (restore v2 corridors + v3 roads -> Metro tiles -> pack refresh + settlements -> check/checkold -> cmp audit).
- `claude:check` now also reports `blocked_above` (something solid in the headroom of a road/rail/tunnel column).

### v3 follow-ups found by the live audits (2026-11-16)
- **Audit after every placement, not only before**: `pieces_job.sh live <cmds> cmp report` (every non-void block of every placed structure vs its file) found 3 of 72 pieces (Westfield 01/11, Fairground 10) with 100-1500 wrong blocks although `place_pieces.sh` had reported "placed 51/51": the chunk-load race is not fully closed by the 5-point poll. `cmp ... fix` rewrites the structure's blocks; run it until `unloaded=0 bad=<benign dirt/grass only>`. `pieces_job.sh` now retries a piece while `unloaded>0` and ignores stale result lines (`SETTLE=<s>` = wait after the ticking area is added).
- **Road check kinds**: `claude:check` now prints `kinds=[["t3 got:air",83],...]` (type + what is there). Hanging lanterns in the tunnel arch show as `blocked:lantern` (by design). `t0` (shoulder/slope) mismatches under station platforms / Metro buildings are intentional overrides.
- **Metro tiles vs Ring Road**: the Metro tile squares (placed after the roads) overlap the Ring Road outside the R76 circle and erased deck/road cells there (and gravel placed on air falls!). Fix = `claude:roads x1 z1 x2 z2 metro` (re-lays non-slope columns outside the circle and supports them down to the real ground); `tile_run.sh live <tiles> roads:metro,check 16` (job spec `name:extra`). Run it after placing Metro tiles.
- `tile_run.sh` now counts old result lines first, so a previous run's "done" line cannot be mistaken for the current one.

## Walk-test of the live settlements (2026-11-17)
`tools/walk_all_live.sh` runs `settle_test.py` for all 17 settlements on the live server (log /var/tmp/walk_live.txt, ~17 min). `walkcheck.py` treats rails as passable (no collision box) - before that fix Skyport's far platform was a false FAIL.

## Harbor City and trains (2026-11-17)
`harbor_build.py <outdir> [preview]` builds Harbor City (needs `occupied_cols.json` = columns drawn by settlements, written by `settle_build.py`), previews via `harbor_preview.py`; live: `live_harbor.sh`, `live_harbor_fix.sh`; walk-test `harbor_walk.py`.
Trains: `trains_data.py <out.json>` (service paths over the rail cells) -> `trains_pack.py <json>` (RP + entity + scripts/trains_data.js) -> `rp_install_live.sh <label> tools/cw_trains_RP`.

## Deepholm and Atlantis (2026-11-17)
`deepholm_prep.py` (opens the tunnel lining in the cavern footprint; run after `transport3.py`), `deepholm_build.py <outdir> [preview]`, `live_deepholm.sh`; `atlantis_build.py <outdir> [preview]`, `live_atlantis.sh`, `atlantis_walk.py` (uses `walk_lib.py`).
Order after any transport change: `transport3.py` -> `deepholm_prep.py` -> `gen_road_js.py` x2 -> add-on update -> `tile_run.sh restore,roads,check,checkold`.

## Atlantis v2 and the sealed Underworld (2026-11-17)
`atlantis2_build.py <outdir>` (5 domes, glass tunnels, observatory, Dive Dock moon pool + swim tunnel + beacon; call `build()` from `atlantis_build.py` for the main dome), `uw_path.py` (helix cell path), `underworld_build.py <outdir>` (void, groove, rails, stations, chambers, Erebus, `seal()` lining, tiles `uw_<i>_<j>`), `live_deep2.sh` (both, one restart), `live_uw_fix.sh` (re-place changed tiles), `atlantis2_walk.py`, `underworld_walk.py`.
Scripts jobs (scripts/drain.js): `claude:drain cx y cz R H`, `claude:drain2 cx cz r y0 y1 [lava]` (cylinder), `claude:drainbox x1 y1 z1 x2 y2 z2` (box; water only) - run after placing anything into water, cmp cannot see waterlogged blocks. Signs: `claude:sign` (scripts/signs.js).
Lessons: lava next to oak fences burns them (fire destroys the fence even in a structure); natural aquifers flood carved voids - seal first; gravel falls unless supported.

## Districts, fauna, backups (2026-11-17)
`district.py` (strip_city / pack_city planners, basin, vent_waterfall, stall), `underworld_build.py` (chamber2, f_garden/f_crystal/f_forge/f_dark, erebus2), `live_uw4.sh`, `live_uw5.sh`, `uw_hall_scan.py`; `live_atl3.sh` (Atlantis glow + lift buttons + fauna), `scripts/fauna.js` (`claude:fauna status|on|off|respawn|clear`); `restore.sh backup|backups|restore|delete-backup` (named world backups).
- Attractions: `scene.py` (Scene = world-coordinate pieces + `Walk` offline walkability), `isle.py` (island terrain), `desert_build.py` + `pyramids.py`, `jungle_build.py`, `boardwalk_build.py` + `coaster_path.py` (track spline, speed profile), `ship_build.py` (cruise ship: full/clear/delta structures per orientation), `ship_route.py` (route planner), `ports_build.py` (channel dredging, Harbor terminal, gangways), `gen_secrets_js.py`, `gen_ship_js.py`, `live_sun.sh`, `live_attractions.sh`, `lab_ship_test.sh` (lab: sail 40 s and compare every block of the ship), add-on scripts `secrets.js`, `coaster.js`, `ship.js`.
- Lessons: (1) a delta structure sees only some of a block's neighbours - never run `validate_supports` on it (hanging lanterns vanish); use flush sea lanterns in anything that moves; (2) the 1-block ship shift needs the chunks around the ship loaded (ticking-area boxes +-72, re-centred every 16 blocks, unique names); (3) survey heights are off by a few blocks: island fill goes 5 below the floor and 44 deep under chambers or the sea leaks into them; (4) gravity blocks (sand) placed on the underwater apron fall - use sandstone there; (5) structure pieces must be <= 64 wide; (6) save the moving thing's state every step and verify its pose after a restart.

## Area crew tools (2026-11-18)
- Live helpers (all take the live lock unless noted): `live_lock.sh <cmd>`, `live_scan.sh x1 y1 z1 x2 y2 z2` (read-only scan, <=80000 blocks), `live_floaters.sh x1 y1 z1 x2 y2 z2 [minSize]` (floating-block finder = add-on job `claude:floaters`, `scripts/audit.js`; box <=100 chunks incl. depth, so split big areas), `apply_fix.sh <fixfile> [delay]` (AREA/ENDAREA/command lines), `live_drain.sh`. NOT locking: `place_pieces.sh`, `pieces_job.sh`, `signs_live.sh`, `pack_refresh_live.sh`, `rp_install_live.sh` - run one at a time. Rules for helper agents: `tools/AGENT_BRIEF.md`.
- Coaster: `coaster_path.py` (plan/profile), `coaster_build.py` (track + station), `coaster_clearance.py` (real car cubes vs every block, exit 0 only with 0 conflicts), `coaster_pose_test.py` (JS pose == Python pose), `coaster_clear.py` (old->new clear list), `coaster_orig/` (the first design, kept for before/after).
- Maze: `maze_build.py <out>` (deterministic, seed 11; `FAST=1` skips the verification, `--yard` builds a trap test yard), `maze_hmap.json` (site height survey), `maze_signs.txt`, `maze_solution.txt`, `maze_traps.json`.
- Pandora: `pandora_build.py <out> [preview]`, `pandora_signs.txt`. Bedrock facts: repeater id `unpowered_repeater`, lit lamp `lit_redstone_lamp`, `azalea_leaves_flowered`, hanging_roots cannot chain, pistons `facing_direction` 2=+z 3=-z 4=+x 5=-x, `replaceitem block x y z slot.container N item count` (no `item` command on this build), cobweb `web`, path `grass_path`.
- Grand Tour: add a stop = one `stop(...)` line in `tour_stops.py`, then `python3 tools/tour_obst.py build && PYTHONPATH=tools/pylibs python3 tools/tour_build.py all` (details tools/tour_README.md, reports/tour2.md).
- Audit helpers: `deepatl_features.py`, `tools/manager_checks/` (chk_*.py overlap/clearance checks of staged packs against live-fix lists and scans).


### Deploy lessons (Grand Tour, 2026-11-18)
- `scriptevent claude:sign ... auto ...` puts the sign on the TOPMOST block of the column: fine on open ground, wrong under/over any later tower or deck (the first tour sign run put 12 signs on stair landings). Use an explicit ground y once something tall exists at that x,z. Elevated leftovers: remove with a type-filtered `fill ... air replace <type>` list through `apply_fix.sh`.
- `apply_fix.sh` prints the console answer under the NEXT command (answers arrive after its 0.6 s wait), so "0 blocks filled" lines can belong to a neighbouring command: verify by scanning, not by the log.
- Background watchers: never `until ! pgrep -f "script.sh"` from a Monitor command that contains the same text (it matches itself and never ends; lost 15 min). Wait for a marker line in the job's log instead (`grep -q "^placed [0-9]*/"`, `^compared`, `^signs processed`, `^applied`, `SUCCESS:`).
- Screen session ids change after every server restart (`601318.mcbedrock` -> `621244.mcbedrock`): address it as `-S mcbedrock`, not by a copied id.
- Live ride test of a timetable service: add ticking areas along the line, `scriptevent claude:train ridetest <idx> 1100`, wait for `ridetest RESULT ... => PASS`, then `tickingarea remove` every area and `claude:train force off` (script: /var/tmp/tour_ridetest_live.sh).

### Underworld hell retheme (2026-11-19)
- `underworld_build.py` (themed generator; `underworld_build.py.before_hell` = the old one, byte-identical to the pieces that were live before), `uw_hell.py` (material substitution, light simulation + light cover), `uw_hell_check.py` (offline proof: lava containment, flammables, fire bases, dark cells, old-palette leftovers; exit 0 = clean), `uw_hell_render.py <dir>` (PNG plans / sections / light maps).
- Own-lab helpers that were used to test it (copy + adapt the lab name): `uw_lab_place.sh`, `uw_lab_job.sh` (= place_pieces.sh / pieces_job.sh for the lab `hellab`, port 29163, dir /var/tmp/mc-lab-hell), `uw_lab_walk.py`, `uw_lab_hammer.py`, `uw_lab_ride.sh`, `uw_lab_floaters.sh`.
- Bedrock facts: block ids `magma` (not magma_block) and `nether_brick` (not nether_bricks); light blocks are `light_block_<level>`; fire lives only on netherrack/magma, soul fire only on soul soil/sand, nether plants only on nylium/soul soil; a standing lantern does not survive on a slab; `claude:drain2 ... 1` (last argument) also drains LAVA - never run it with the lava flag over the hell Underworld.


### Frostfire Island obstacle course (2026-12-08)  - see ../FROSTFIRE_PLAN.md
- `frostfire/ff_build.py` (generator: pieces `cw:ff_<i>_<j>`, slide inserts `cw:ffi_slide_<0|1|2>`, `pack/scripts/data.js`, `out/place_cmds.txt`, previews), `frostfire/pack/` (behaviour pack `frostfire_BP`, own script module on `@minecraft/server` 2.10.0: `main.js` engine, `rooms.js` room modules; jobs `scriptevent ff:status|init|signs|start|end|reset|best` and a debug line per room `ff:hop|icicle|vanish|boat|buddy|crusher|geyser|escape <A|B>`). Since 2026-12-09 it builds all nine rooms; `frostfire/deploy.sh` installs the pack on live (backup, restart, verify, `ff:init`), changed shell pieces are then placed with `place_pieces.sh live` + `pieces_job.sh live ... cmp report` and `ff:init` is run again.
- Own lab: `frostfire/lab.sh up|packs|cmd|scan|log|down` (screen `fflab`, port 29172, dir /var/tmp/mc-lab-ff); `place_pieces.sh` and `pieces_job.sh` accept the target `ff` for it.
- Simulated players (LAB ONLY): `frostfire/testpack/` (GameTest `fft:sim`, `scriptevent fft:spawn|tp|moveto|press|gm|bye|where ...`), needs the beta-API experiment that `frostfire/leveldat.py` switches on in the lab copy of level.dat; driven from Python by `frostfire/simlib.py`, tests `sim_run1.py` .. `sim_run5.py` (5 = a full nine-room easy run). Never install the test pack or patch level.dat on a live world.
- Facts: `new Function` is not available in the script engine; `spawnSimulatedPlayer` exists only on a GameTest helper; lava placed by a structure into sea water turns to obsidian (fill with stone first, then load); resistance 255 + fire resistance keep an adventure player unhurt in lava.

### Server version update (2026-12-09)
- `bds_update.sh <base-dir> <control-script> <zip>`: in-place update of one Bedrock server (both were moved 1.26.63.1 -> 1.26.70.3 this way). Needed whenever the iPad client updates itself: it then refuses to join with "the host is using an older version of Minecraft". Usage, source of the zip and the pinned version check are in the script header.


### Castle, Fun Blocks, deck chairs (2026-12-12)
- `castle/castle_build.py` (pieces, layout.json, walk check, previews; `section <u>` prints a vertical cut), `castle/castle_signs.txt`, `castle/hmap_castle.txt` (site survey; cells near (-236,-348) contain a lab test platform and are filtered out).
- `castle/repair_piece.py`: builds a piece with only the MISSING blocks of a damaged building, from its original piece (reader: `castle/lost.py`). Results in `castle/repairs/`; the castle pack ships them.
- `fun/fun_build.py` + `fun/fun.js` -> `fun/out/` (Fun Blocks packs). `fun/install_live.sh <metro|kid> <pack-dir>...`: several packs in one restart, refuses while somebody is online, rolls back on failure. Folder names matter: copy the add-on to a folder called `claude_chat_BP` first.
- Fun Blocks 1.0.1 (2026-12-14): while Heart Link is on, Creative players are switched to Survival (tag `fun_hl_creative`, also on every spawn, since AtlantisMetro forces Creative at join) and back to Creative when it is off. Adventure players are left alone. `fun:status` marks switched players with `*`.
- `deck_chair_pack.py`: model and entity of the ship's deck chair (`cw:deck_chair`, moved by `ship.js`).
- Facts: player `teleport` with `keepVelocity: true` silently does nothing; simulated players do not load chunks; `dragon_fireball` and the other fireballs cannot be spawned by scripts; `redstone_consumer` needs block format 1.26.0; with `tick-distance=4` cars asked for at 110 blocks never spawn.
- Frostfire's own blast protection covers its island: do not test explosions near (-170, 300).


### Travel Guide, Grand Hub and new areas (2026-12-12)
- `guide/places.py`: the list of destinations. Add a place, then run `areas/build_all.sh`, install the packs, place the hub again and run `scriptevent guide:check` (every arrival must be `ok`).
- `guide/guide_build.py` + `guide.js` (item, menus, gates, map), `guide/hub_build.py` (hall), `guide/world_map.py` (map picture; `overlay` puts new builds on it without a new survey), `guide/lab.sh` and `guide/lab_test.sh` (lab with the live pack list).
- `guide.js` console jobs: `scriptevent guide:check [id]`, `guide:signs`, `guide:go <id> <player>`, `guide:menu <player> <home|category|id>`, `guide:status`.
- `areas/kit.py` (blended ground, half-step paths, curved roofs, walk check), `areas/ground.py` (natural ground from a step-1 survey), `areas/{wall,dungeon,outpost,vegas,neoncity}_build.py`, `areas/build_all.sh` (everything, joined into `areas/out/areas_BP`). Each generator prints its own walk check; `preview` draws pictures.
- `neon/neon_build.py`, `neon/designs.py` (adverts, signs, news texts; `screen()` puts one up), `neon/neon.js` (lucky machines, lifts, fountain show).
- Facts: a block state has at most 16 values; a ticking area added under a name that was just removed is lost without an error, so use a new name each time; `Block.isSolid` is not in the stable API; flipbook textures work on custom blocks.
- `names/names_build.py` + `names/names.js` -> `names/out/names_BP` (installed in AtlantisMetro): `scriptevent names:check` counts placeholder blocks left by Java block names in older pieces, `names:fix` replaces them (only where the placeholder is still there). 2026-12-12: 10,506 replaced, 0 left. `mcstruct.py` now corrects these names for every generator (`JAVA_NAMES`); `structure load` gives NO error for an unknown name, so check new names with `testforblock 0 100 0 <name>` in the console.

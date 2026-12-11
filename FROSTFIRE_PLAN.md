# Frostfire Island - obstacle course (design + status)

Asked for 2026-12-08 for a young player on an iPad: obstacle-course challenges for one or two
players: slippery ice next to lava, traps, several difficulties, everything resets itself.
Approved in chat: all nine rooms, three difficulties per lane, self-resetting traps + reset buttons.

## Rules that shape it
- The world forces creative. A runner is switched to adventure at the start and back to creative at the end.
- A runner can never die: effects resistance 255 + fire_resistance, and every hurt event is cancelled.
  "Failing" is decided by the script (in lava / below the room floor / hit by a trap) -> teleport to a checkpoint.
- Two lanes, A and B, side by side with glass between. Each lane has its own difficulty (0 easy, 1 medium, 2 hard).
- Traps are script-driven (no redstone). Each room x difficulty is a small structure ("insert") that the script
  places into the lane; placing it again = reset.
- Explosions cannot break blocks inside the island box (course cannot be griefed with TNT).
- Everything must work on the iPad: wide paths, no jumps on easy, colours/pictures rather than text.

## Site (surveyed live 2026-12-08, /var/tmp/frostfire/hmap_site.txt)
Open sea between Santa's Village (shore x ~ -256) and the cruise wharf/channel (x >= -162), south of the
Fernhollow coast (z <= 262).  Island box x -247..-169, z 271..433.  Lobby at the north end; a short bridge to
the mainland at about (-214, 262).

## Layout (x east, z south; course floor block y63, players stand at y64)
- Ice row (travel south): west wall x -243..-242, lane A x -241..-232, glass x -231, lane B x -230..-221, wall x -220..-219.
- Promenade (spectators) x -218..-198.
- Lava row (travel north): wall x -197..-196, lane B x -195..-186, glass x -185, lane A x -184..-175, wall x -174..-173.
- Rooms: 1 Frostfire Slide, 2 Icicle Alley, 3 Vanishing Floor, 4 Ice Boat Run (U-turn at the south end),
  5 Buddy Doors, 6 Crusher Hall, 7 TNT Hopscotch, 8 Geyser Jump, 9 Volcano Escape (inside the cone, NE corner),
  then the Victory terrace on the volcano's west flank above the lobby.
- Exact z ranges, checkpoints and buttons: generated, see `tools/frostfire/out/layout.json`.

## Files
- `tools/frostfire/ff_build.py`   generator: island + shell pieces (`cw:ff_<i>_<j>`), inserts (`cw:ffi_<room>_<d>`),
  `pack/scripts/data.js`, previews.
- `tools/frostfire/pack/`         behaviour pack "Frostfire Island" (structures + scripts, @minecraft/server 2.10.0).
- `tools/frostfire/testpack/`     LAB ONLY: simulated players (needs the Beta APIs experiment). Never install live.
- `tools/frostfire/lab.sh`        own lab server (/var/tmp/mc-lab-ff, screen `fflab`, port 29172). `down` deletes it.

## Verified in the lab (simulated player, 2026-12-08)
- adventure + lava kills in 3 s without protection; with the two effects 7 s in lava at 20 hp, no fire.
- `beforeEvents.entityHurt` cancel works (fire, lava, fireTick).
- `applyKnockback({x,z}, v)`: (0,0,1.0) = 5.9 up; (0,2,0.8) = 5 forward, 4 up; (0,4,1.2) = 10.7 forward, 8 up.
- `structureManager.place`, `createExplosion({breaksBlocks:false})`, titles, sounds, particles, boat spawn: no errors.

## Phases
1. Island, lobby, engine (modes, difficulty, checkpoints, timer, reset), room 1 and room 7. Unbuilt rooms are
   skipped by teleport. <- in progress
2. Rooms 2, 3, 5, 6.
3. Rooms 4, 8, 9, best-times board.

## Status (2026-12-08)

Phase 1 is LIVE on AtlantisMetro: island shell, bridge from the mainland (-212, 263), lobby with start booths, room 1 (Frostfire Slide), room 7 (TNT Hopscotch), victory terrace, best-time signs. Rooms 2-6, 8, 9 are empty halls: the course teleports runners past them (slide -> TNT room -> terrace).

- Pack `frostfire_BP` (source `tools/frostfire/pack/`) installed 20:02; 6 pieces placed, `cmp` bad=0 unloaded=0 on all 6 (`/var/tmp/cmp_live.txt`); `scriptevent ff:init` -> "signs placed 39/39, init done".
- Backups: `before-frostfire-20261208`, `after-frostfire-phase1-20261208`.
- Lab tests (simulated players, `tools/frostfire/sim_run1.py`, `sim_run2.py`): full easy run with one deliberate bomb finished (creative restored, time stored); 12/12 edge cases passed (lava respawn easy/medium, primed TNT breaks nothing, exit and reset buttons, manual game mode change, leaving the island, second runner joins a lane, disconnect, hard-mode board flash).
- NOT verified: anything on a real client (iPad): how the ice feels, titles, sounds, particles, fireworks, the knockback from a bomb; medium and hard slide were only checked for connectivity, never walked.

Operate:
- `scriptevent ff:status` | `ff:init` (after re-placing pieces) | `ff:signs` | `ff:start <player> <A|B> <0|1|2>` | `ff:end <player>` | `ff:reset <A|B>` | `ff:best [clear]` | `ff:hop <A|B>` (prints the safe pattern).
- Rebuild: `cd tools/frostfire && PYTHONPATH=../pylibs python3 ff_build.py` -> pieces in `pack/structures/cw/`, `pack/scripts/data.js`, `out/place_cmds.txt`, previews `out/top.png`, `out/iso_*.png`. A changed pack needs a new copy in `server/behavior_packs/frostfire_BP` and a restart.
- Lab: `tools/frostfire/lab.sh up|packs|cmd|scan|log|down` (screen `fflab`, port 29172, target `ff` in `place_pieces.sh` / `pieces_job.sh`). `testpack/` is LAB ONLY (needs beta APIs); never install it on a live world.
- Lessons: lava must never be inside a shell piece (it meets sea water at piece borders -> obsidian); the script first fills an insert volume with stone, then loads the insert. Script-owned blocks (gates, slide inserts, TNT tiles, board) are `void` in the shell.

Phase 2 LIVE 2026-12-09 08:32 (pack update only, `tools/frostfire/deploy.sh`; no shell piece changed): rooms 2 Icicle Alley, 3 Vanishing Floor, 5 Buddy Doors, 6 Crusher Hall as lane-wide inserts `cw:ffi_<room>_<diff>` (y61..70) animated by `pack/scripts/rooms.js`; entrance signs + on-screen hints for every built room; `fail()` checks that a rewind spot is free.
- Lab (1.26.70.3): `sim_run3.py` 18/18 (each room: the trap fails you, an easy pass works, resets are clean, buddy pads work across lanes, medium/hard door timers are walkable), `sim_run4.py` full easy run on foot through 6 rooms: finished 1:14, 0 slips.
- Live: `[FF] ready v2: 6/9 rooms built`, init done, signs 55/55, lane B scans match the lab.
- Seen on a real client (the user, 2026-12-09, Medium): slide passed, hopscotch finished after 11 bombs, finish + time recorded. NOT seen on a client yet: the four phase-2 rooms.
- The server moved to 1.26.70.3 on 2026-12-09 (`tools/bds_update.sh`).

Phase 3 LIVE 2026-12-09 09:30: all nine rooms. Pack v3 (`deploy.sh`) + all six shell pieces re-placed (`cmp`: bad=0, unloaded=0), `ff:init` done, live scans match the lab. Backups `before-frostfire-deploy-20261209-092641`, `after-frostfire-phase3-20261209`.
- Room 4 Ice Boat Run: U-shaped blue-ice channels on the south plateau from checkpoint 3 (ice row) to checkpoint 4 (lava row); lane B is nested inside lane A and shorter (61 against 102 blocks). The script owns the channel floor (y62..66, `void` in the shell), puts one boat per runner at the dock and removes boats on reset and when the lane is empty. Medium: ice pillars. Hard: pillars + one-block lava holes (a boat slides over them, a walker falls in). Walking on the ice also works.
- Room 8 Geyser Jump: a canyon cut into the ridge north of checkpoint 7 (z 310..326): ledges at y63, 66, 69, 73, a lava slot before each. Vents lift the runner straight up (`applyKnockback` vertical), then, once above the next ledge, a second knockback aimed 1.2 blocks behind its edge (strength = distance / 3.4) puts them down on the same spot from anywhere on the vent. Easy: the whole vent row fires when stood on. Medium / hard: one of three vents per level glows, turns red, fires (70 / 40 ticks), then another takes over. The top ledge is checkpoint 8.
- Room 9 Volcano Escape: per-lane trails (3 wide, y73) around the cone's south-west flank from the top ledge to the victory terrace (station 9 = finish). The floor behind the runner turns to magma with fire, one block of trail every 12 / 8 / 7 ticks; caught = fail. Medium / hard: rocks narrow the trail to 2 (a 4-connected path is checked for every level). Lane B's trail is shorter (17 against 29 steps). The world has `dofiretick` on: no fire block is placed within 2 blocks of a sign, and the fire is removed when nobody is on the trail.
- Lab: `sim_run5.py` full easy run on foot through all nine rooms (finished 1:51, 0 slips); geyser launches from both edges of every vent land on the next ledge, medium timed vents work; boat room walked on easy (A) and hard (B), hole fails, boats removed at the end, no item left; trail walked on easy (A, B), medium (A), hard (B). `sim_run3.py` 17/18: the one failure is its outdated expectation that the boat room is skipped.
- NOT verified: anything on a real client for rooms 2..6, 8, 9; riding the boat (the simulated player cannot); the hard trail in lane A (the simulated player, slower than a real one around rocks, was caught; the fire moves 2.9 blocks a second, walking is 4.3).
- Test trap: `fft:bye` only removes the latest simulated player of a name. Spawning the same name twice leaves an orphan that `ff:start` picks; restart the lab (`lab.sh packs`) to clear them.

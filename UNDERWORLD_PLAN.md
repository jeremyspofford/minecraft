# The Underworld - plan (2026-11-17)

## What we found first
The world already has a real **subway** under Metro Central (the original build): an E-W tunnel along z=0 at y44..50 (golden rails, 7 wide) and a **hub hall** under the Metro station
(x-21..5, z-13..13, floor y44, roof y51, stairs up in the NW and SE corners, a spur going south along x=-8). Below it the ground is natural: stone y7..43, deepslate y-61..6 (ores, tuff, diorite), bedrock y-64..-62.
So the Underworld is entered **from the hub: "Metro Underground"** - you board a train in the hub and ride down.

## The place
A huge hollow "interior of the world" under the south side of the city: cylinder, centre **(22,52)**, void radius 46, floor y-56, ceiling y~36 (8 blocks under the subway floor).
The track is a **helix around the outside of the void**: it leaves the hub heading east along the subway (flat 30 cells), is tangent to the cylinder at (22,0) and then spirals down clockwise
at grade 1:20 (a 3-wide bed in a 9-wide, 6-high groove cut into the wall, open to the void on the inner side with a low wall and lanterns). 5.9 turns, ~2150 cells, ~2.5 minutes at 17 blocks/s.
The first turn is still inside solid rock (closed tunnel) until the groove drops below the void ceiling and opens onto the cavern - the first view of the cavern is a reveal.

## Stops (flat 44-cell arcs, platform + hall behind it, sign at the entrance)
| # | Name | y | What |
|---|---|---|---|
| S0 | Metro Underground | 45 | the existing hub hall (add a proper platform + sign) |
| S1 | Lumen Terraces | 22 | lush garden district carved into the wall: moss, azalea, glow berries, giant mushrooms, a pond |
| S2 | Crystal Reach | -3 | amethyst/calcite geode district: crystal spires, market hall, glass walkways |
| S3 | Forgeheart | -27 | basalt/blackstone forge district: lava channels, smithies, lava falls into the void |
| S4 | Erebus | -52 | terminus; stairs down to the floor city |
Each district chamber (36 long x 24 deep x 14 high) is carved into the rock behind its platform (like Deepholm, smaller) and built with the town generators (deepslate/blackstone/tuff palettes).

## The floor: Erebus
City on the cavern floor (r<44): ring road, four avenues, central plaza at the foot of **the Spindle** (a basalt/crystal column r6, floor to ceiling, studded with sea lanterns),
districts: market, forge quarter, deep library, lakeside (underground lake + waterfall from a ceiling vent), tower houses in deepslate/blackstone with warm windows. A lava moat ring at the wall foot, safe bridges.

## Atmosphere (it must not be dark)
Invisible light blocks (level 11) on a 10-block lattice through the void, glowstone/sea-lantern "stars" in the ceiling, lantern posts on every ledge and street, lava glow,
amethyst clusters, dripstone stalactites/stalagmites, glow lichen/berries, huge mushrooms, waterfalls (ONE source block each), ore veins exposed in the walls (natural).

## Trains
New service **Underworld Line**: Metro Underground -> Lumen Terraces -> Crystal Reach -> Forgeheart -> Erebus (shuttle, 3-4 min per trip, dwell 12 s at the intermediate stops). Same car entity; cars tilt with the grade (pitch added to the runtime).
Path = hub line (z=0) + analytic helix; rails are vanilla blocks laid by the structure (3 wide bed, ascending rails at the 1:20 steps).

## Signs (every location)
Standing sign at the primary entrance (station / lift top / road entry): **name, kind, coordinates (X Z, Y underground), how to get there**. Script job `claude:sign` finds a free spot near a target, places the sign,
sets and waxes the text. Applies to Metro Central, Harbor City, Deepholm, Atlantis (landing + dome gate), the 17 towns/villages/hamlets and every Underworld stop.

## Build order
1. Signs (data + job + live run) - quick, independent.
2. Underworld skeleton: cavern carve, helix groove + rails, 5 stations, hub platform, lights, train service (+pitch), signs, audits, walk-tests.
3. Districts S1-S3 and the Erebus floor city, the Spindle, lava/water features, then fixes from your visit.
Verification each step as before: block-by-block audit (unloaded=0), walk-tests, forced train run, `claude:drain` if anything was placed into water.

## Risks / decisions
- Natural caves/ore/lava pockets exist underground: the carve replaces them (fine); water/lava seepage from natural pockets into the void gets drained/sealed after placement.
- Helix is 2150 cells: rails must be 4-connected; steps every 20 cells (ascending rail + stair).
- The existing south spur and the Atlantis line are above the void ceiling (y44+), untouched.

## Districts v2 (2026-11-17, live)
Each station now opens through its arch into a wide themed hall (111 blocks wide, 29-61 deep, 12-15 high), built by `tools/underworld_build.py` (`chamber2`, `f_*` features) with the strip planner in `tools/district.py`:
a boulevard runs from the arch to the far wall, rows of buildings (doors face south) with streets and lamps on both sides, and the far end holds the district's features.
| Station | Hall (x, z) | Theme and features |
|---|---|---|
| S1 Lumen Terraces (y20) | x-33..77, z113..141, 12 high | moss and grass, cottages; pond plaza with a ceiling waterfall (east), mushroom grove (west) |
| S2 Crystal Reach (y-4) | x-33..77, z-69..-10 | white/glass towers on diorite streets; market with 6 stalls and a fountain (east), amethyst crystal garden (west) |
| S3 Forgeheart (y-28) | x-33..77, z113..165 | blackstone towers; lava foundry with a basalt cross bridge (east), smithy yard with anvils/furnaces (west); lava kept 4+ blocks from buildings (it burns wooden fences) |
| S4 Erebus Gate (y-52) | x-33..77, z-69..-10 | deepslate towers; obsidian gate arch over the boulevard, night market (east), obsidian spire garden (west) |
Erebus floor city: Spindle plaza, ring road, a north avenue (the stairs from the platform), four quarters at r~30 (night market NE, library tower NW, forge pit SW, lake with waterfall SE) and densely packed towers/houses (`district.pack_city`).
Lessons: (1) the wall lining must stay inside the allowed tile range - a hall edge on the tile border has no lining and a natural cave/aquifer leaks in (S4 north wall, fixed by z1=-69); (2) `claude:scan` is limited to 80000 blocks - scan thin slices (floor-1..floor+4); (3) every building opens to +z, so layouts are strips.
Live scripts: `live_uw4.sh` (32 tiles), `live_uw5.sh` (12 tiles after the lining fix), `uw_hall_scan.py` (reachable area per hall). Named backups: `before-uw-districts`.

## Hell retheme (2026-11-19)
**DEPLOYED live 2026-11-19 (17:03-17:58), see fixes/underworld/APPLIED.md** - backups before-hell / after-hell. Not seen in a client yet.
Request: "the underworld should have more of a sinister theme, with dark colors, lava, etc., just what we'd assume hell would be like".  Geometry, lots, streets, lamp posts, rails, platforms, stops, train data and sign positions are unchanged;
what changed is the material palette, the features and the light.  Generator: `tools/underworld_build.py` (+ `tools/uw_hell.py` helpers; the pre-retheme generator is `tools/underworld_build.py.before_hell` and reproduces the old live pieces byte for byte),
checks: `tools/uw_hell_check.py` (lava containment, flammables, fire bases, light simulation, leftovers of the old palette), pictures: `tools/uw_hell_render.py`.  Staged pack and deploy steps: `/var/tmp/uw_hell_pack/README.md`, report: `reports/underworld-hell.md`.
| Place | Palette and features now |
|---|---|
| Cavern (void, groove, hall walls and vaults) | the exposed rock is blackstone / basalt / smooth basalt / cobbled deepslate / netherrack with glowing magma veins, nether gold + quartz ore flecks, a few gilded and crying-obsidian blocks (the 1-block lining of `seal()`); basalt stalactites with pointed-dripstone tips, glowstone and shroomlight "stars" in the vault; rail bed blackstone, ledges polished blackstone bricks / nether brick, red nether-brick safety stripe on the platforms, soul lanterns on the ledge wall, on chains in the station vaults; 8 lava falls from the vault into the lava moat (the moat now has a low wall on the city side) |
| S1 Lumen Terraces (hall x-33..77, z113..141) - the crimson gardens | crimson / warped nylium, soul soil, netherrack floor with roots, fungi and sprouts; 11 huge crimson/warped fungi (stem, wart-block cap, shroomlights, weeping vines); crimson / warped plank cottages, nether-brick and bone houses; a lava pool with a ceiling lava fall and 4 fire braziers (east); weeping vines under the vault; shroomlights on blackstone posts as street lamps |
| S2 Crystal Reach (y-4) - the soul cathedral quarter | polished blackstone / soul soil streets with crying-obsidian line, cyan-glassed cathedral towers with crying-obsidian ribs, obsidian towers, gothic ribs over the boulevard, soul lanterns; dark market (blackstone stalls) with a soul-fire fountain (soul fire on soul soil); crying-obsidian spire garden with 4 soul-fire braziers; soul lanterns on chains under the vault |
| S3 Forgeheart (y-28) - the fortress of fire | nether-brick / red-nether-brick towers and houses, gilded blackstone street lines, warm lanterns on nether-brick-wall posts; the foundry lava lake (east) with a railed basalt cross bridge, two ceiling lava falls and four obsidian pylons; a molten wall: a lava channel along the whole far wall in 4 segments (the boulevard keeps its gap) with 8 ceiling lava falls; the smithy yard with the two piston hammers (now part of the piece) |
| S4 Erebus Gate (y-52) + Erebus city | bone-and-blackstone hell gate over the boulevard, the Hellmouth (a bone skull with glowing shroomlight eyes; the boulevard runs through its mouth), bone ribs, black market with braziers, the ossuary (lava pit with a lava fall, bone spires); in the floor city: the Spindle as a basalt column wound by a spiral magma vein with shroomlight bands, a red-nether-brick pentagram in the plaza, 4 plaza braziers, red nether-brick roads, bone library (NW), black market (NE), forge pit with a lava fall (SW), a lava lake fed by a 90-block lava fall (SE), 8 lava falls into the walled moat |
Light: the invisible light blocks are now level **5** (was 12/13) and are not a regular lattice any more: `uw_hell.cover_lights` simulates block light (Manhattan flood fill, opaque blocks stop it, lava / lanterns / shroomlights / magma / crying obsidian emit) and adds a light block (level 5, serves a radius of 4) on every standable cell that would otherwise have block light 0.  Result in the model: 59 238 standable cells, 0 of them at light 0 (so hostile mobs, which need block light 0, cannot spawn on anything you can walk on; the server is on peaceful anyway), but 61 % of the cells are at light 1..5 - dark and ominous, with the red/orange pools of lava, magma, shroomlights and fire doing the real lighting.  Change `LIGHT_LEVEL` in underworld_build.py and rebuild to move the whole look (the cover recomputes itself).
Safety rules the generator keeps (and `uw_hell_check.py` proves on every build): every lava source is bounded on 4 sides and below by solid blocks, a vent is ONE walled source under the vault whose column lands on a lava source, every lava body outside the existing moat ring lies inside one 30x30 tile, nothing flammable within 4 blocks of lava or 3 of fire, fire only on netherrack / magma, soul fire only on soul soil / sand, nether woods and wart blocks (non-flammable) instead of overworld planks, no water anywhere.
Deploy trap found in the lab: structure loads leave the OLD water in the liquid layer under the new blocks, so the new lava turned to obsidian where the old S1 pond and the Erebus lake were - the water must be drained BEFORE the pieces are placed (`tools/uw_hell_drain.sh live`, water only; after the drain + re-place the pools are lava again).  Bedrock facts found in the lab (1.26): `magma` (not magma_block), `nether_brick` (not nether_bricks) are the block ids; plants (crimson / warped roots, fungi, nether sprouts) survive only on nylium / soul soil (not on netherrack, blackstone); `fire` stays on netherrack and magma, `soul_fire` on soul soil / soul sand, nowhere else; a standing lantern does NOT survive on a slab (hang it); `iron_chain` and `chain` both place; light blocks are the ids `light_block_<level>`; a 1-source ceiling lava vent falls into a lava basin and stays contained (20-block test fall).

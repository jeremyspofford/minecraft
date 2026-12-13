# World atlas - where everything is (2026-11-19)

Sources: `tools/world_plan.py` (settlement centres), the sign lists in `tools/*signs*.txt` (entrance signs), CHEATSHEET sections written after 2026-11-17, `reports/*.md`. Coordinates are x y z (y = standing level). Teleport coordinates marked (old) come from the first CHEATSHEET table and have NOT been re-checked against the current world. There is no map or directory inside the world yet (see the end).

## Layout in one picture (x east, z south) - region bounds are approximate, read off sign/teleport coordinates, not measured
- Main land: x -288..271, z -224..223, flat settlement pads, y 63. Metro Central in the middle (-8, 0).
- North (z < -100): Northgate, Skyport (Sky Lift base), Highmoor, Cairn, Stonecross (east), the Sky City floats above (y 180+, x ~100..230, z ~ -230..-120), Pandora Peaks floats north of it (z -380..-210).
- West (x < -100): Westfield, Lowmarsh, Fernhollow, Rushby; West Range mountains.
- East (x > 130): Deepholm (inside the East Ridge), Fairground, Tarn End, Eastvale, Windle; the Labyrinth (x 296..517, z -122..99) east of Tarn End.
- South: South Bay (sea), Atlantis at (-8, 176) on the bay floor, Pier 63 + Harbor City on the west shore (x -170..-50, z 84..260), the two islands far south-east: Verdant Isle (x 108..284, z 356..480) and Sunscar Island (x ~300..530, z 370..530).
- Underground: subway hub under Metro Central (-8, 45, 0); the Underworld spirals down from there (y 45 to -51) around (22, 0..100).

## Cities, towns, villages, hamlets (centre x,z; every one has an entrance sign with its name and coordinates, `tools/signs_data.py`)
| Place | Kind | Centre | Notes |
|---|---|---|---|
| Metro Central | large city | (-8, 0) | 21 tiles, central station + clock tower, 4 rail lines; neon Market plaza (52,64,-30), Metro Park (-41,64,-33) |
| Harbor City | large port city | (-150, 122) | terminus (-152,65,118), forecourt (-128,64,122), quay (-125,64,141), lighthouse (-143,64,160), docks (-150,64,172) |
| Deepholm | underground city | (141, 40) | station (140,65,36), market plaza (166,65,48), lake + falls (156,65,62) |
| Atlantis | undersea city | (-8, 176) | landing (-13,65,140), lift top (-8,64,171), dome plaza (-8,28,191); five domes along z 199: Observatory x-89, Coral Gardens x-53, Atlantis x-8, Pearl Market x37, Dive Dock x73 |
| Northgate | town | (-50, -150) | rail station |
| Skyport | town | (116, -140) | Sky Lift base `/tp @s 116 65 -154` (old) |
| Westfield | town | (-244, 0) | rail station |
| Fairground | town | (220, 0) | Grand Tour stop; Fair line from Deepholm |
| Southbridge | town | (40, 96) | |
| Highmoor | village | (-176, -120) | |
| Ashford | village | (-96, -72) | |
| Millbrook | village | (60, -70) | |
| Stonecross | village | (200, -90) | Grand Tour stop |
| Eastvale | village | (230, 96) | Grand Tour stop |
| Lowmarsh | village | (-220, 60) | |
| Fernhollow | village | (-208, 186) | |
| Cairn | hamlet | (20, -190) | |
| Oakhurst | hamlet | (-130, -8) | |
| Windle | hamlet | (214, 150) | |
| Rushby | hamlet | (-250, -90) | |
| Tarn End | hamlet | (255, -30) | next to the Labyrinth road |

## Attractions and special areas
| Place | Where | Teleport |
|---|---|---|
| Pier 63 (boardwalk, fair deck, Ferris wheel, carousel, swing, drop tower) | west cove, x -110..-40 z 100..160 | `/tp @s -60 66 112` |
| Leviathan roller coaster | Pier 63 | station `/tp @s -58 70 125` |
| Harbor Cruise Terminal + MS Atlantis Star wharf | Harbor City south | terminal `/tp @s -158 64 211`, wharf `/tp @s -146 64 252` |
| The Labyrinth (222 x 222 maze, 28 traps, secret tunnel) | x 296..517 z -122..99 | West Gate `/tp @s 288 66 -14`, Heart `/tp @s 400 66 -12`, Exit Hall `/tp @s 526 66 -11`; lit path from the Grand Tour stop (stair foot `/tp @s 232 64 -67`, corner `/tp @s 274 65 -65`) to the West Gate (2026-11-22) |
| Sky City (floating, y 180+) | NE of Metro | `/tp @s 160 182 -184` (old), lift call button (118,66,-158), `/tp @s 116 66 -158` |
| Pandora Peaks (floating islands) | north of the Sky City | gate `/tp @s 168 182 -213`, landing `/tp @s 168 198 -270`, Hometree `/tp @s 162 198 -275`, Spire `/tp @s 85 216 -352`, Banshee Roost `/tp @s 92 190 -262`, Crystal Grotto `/tp @s 216 188 -262` |
| Underworld = hell theme since 2026-11-19: black rock, lava falls, dark (Lumen Terraces crimson gardens, Crystal Reach soul cathedrals, Forgeheart fortress of fire, Erebus capital of hell) | under Metro, x ~22 z 0..100 | Hub `/tp @s -8 45 0`, Lumen `/tp @s 22 21 99`, Crystal `/tp @s 22 -3 5`, Forgeheart `/tp @s 22 -27 99`, Erebus `/tp @s 22 -51 5` |
| Port Liana (Verdant Isle berth) | north quay of Verdant | `/tp @s 190 64 388`; lighthouse `/tp @s 234 64 392`; Jungle Trail (205,405); Temple of the Jaguar (219,430) |
| Sandport (Sunscar Island berth) | north-west of Sunscar | `/tp @s 330 64 399` |
| Great Pyramid | Sunscar | `/tp @s 426 64 430` |
| Sun Pyramid / Moon Pyramid / Step Pyramid | Sunscar | signs at (507,428) / (462,508) / (429,374) |
| Sphinx + Avenue | Sunscar | `/tp @s 358 64 458` |
| Sunscar Oasis | Sunscar | `/tp @s 394 64 512` |

| Castle Stormhold (moat, wall weapons, keep, dungeon, secret tunnel) | meadow north of Highmoor, x -300..-181 z -408..-289; road south to Highmoor | bridge `/tp @s -240 69 -298` |
| Grand Hub (26 fast-travel gates, tappable world map, travel desk) | over the South line beside Central Station, x -20..4 z 11..73, floor y 71 | `/tp @s -8 72 21` |
| Castle deep dungeon (cells, lava bridge, dragon, vault) | under the castle courtyard, behind the old dungeon room, y 47..64 | `/tp @s -234 59 -334` |
| The Great Wall (5 towers, 219 blocks of wall walk) and the Jade Garden (pagoda, dragon, tea house, koi pond) | ridge and valley west of the castle, x -512..-352 z -462..-280; lane to the castle road | wall `/tp @s -441 108 -284`, garden `/tp @s -378 72 -284` |
| Galaxy Outpost (freighter, walker, cantina, crashed cruiser) | south-east desert, centre (820, 510) | `/tp @s 820 69 549` |
| Las Vegas Strip (13 casinos, Sphere, Eiffel Tower, wheel, The Strat) | south-east desert, x 882..978 z 478..646 | `/tp @s 930 67 646`, sky deck `/tp @s 959 145 486` |
| Neon City (16 towers, news tower, sky bridges) | south-east desert, centre (813, 618) | `/tp @s 813 70 662` |
| Santa's Village | Snowy island off the southwest shore, with the giant elf, workshops, Claus House and Reindeer Meadow | Village `/tp @s -336 64 305`, Claus House porch `/tp @s -387 70 293` |
| Northern Lights Bridge | Walk from the Fernhollow side of the mainland to Santa's Village | Mainland approach `/tp @s -283 64 217` |
| Frostfire Island | Obstacle course on a half-glacier, half-volcano island in the sea between Santa's Village and the cruise wharf (x -250..-166, z 262..436); two racing lanes, three difficulties, nine rooms (ice row north to south, boat track on the south plateau, lava row back north, geyser canyon and a trail round the cone to the terrace); see FROSTFIRE_PLAN.md | Lobby `/tp @s -221 64 290`, bridge from the mainland at -212 64 262 |

## Getting around
- **Grand Tour** (elevated line, 13 stops, ~3 min one way): Harbor City, Pier 63, Atlantis Landing, Metro Central, Northgate, Skyport, Stonecross, Labyrinth, Fairground, Eastvale, Sunscar Pyramids, Sandport, Verdant Isle. Platform and stair-foot teleports: CHEATSHEET "Grand Tour". Every stair foot has a ground sign.
- **Trains** (7 shuttles + Underworld Line + Atlantis lift): CHEATSHEET "Harbor City + passenger trains". End-stop platforms (built 2026-11-22): Westfield West (West line, x-230..-207 z4..7) `/tp @s -218 68 5`; Northgate North (North line, west side, z-136..-114) `/tp @s -47 66 -122`.
- **Cruise ship** MS Atlantis Star: Harbor -> Port Liana -> Sandport -> back, about 100 s in port, ~3 min per leg.

## What is NOT inside the world
- No map, atlas hall or directory board exists. The only things in-world are the entrance signs (name + coordinates) at each settlement, attraction, rail stop, Atlantis dome, Underworld stop, Pandora island, Labyrinth gate and Grand Tour stair foot, plus two decorative cartography tables in the Sky City.
- The first CHEATSHEET table ("Getting around (type in chat)": downtown, suspension bridge, theme park, hedge maze, stadium, water park, ground airfield...) is from the very first world and describes places that were never built into this one. Do not trust it.

#!/usr/bin/env python3
"""THE list of destinations in AtlantisMetro.  Everything that helps people get around is made from it: the Travel Guide menus, the gates in the Grand Hub, the wall map and the picture map.
Add a place here, run guide_build.py and hub_build.py, and check it with `scriptevent guide:check` (every arrival must be 'ok').
(id, name, category, x, y, z, look, text, train)      look = where to face on arrival (N/E/S/W), y = standing level, train = how to get there by rail/ship/foot, "" = no line"""
CATS = [  # key, menu title, colour on the maps, button picture
    ("city", "Cities and towns", (70, 130, 235)), ("ride", "Rides and fun", (240, 70, 140)), ("play", "Competitions and challenges", (250, 150, 30)), ("island", "Islands and beaches", (30, 180, 120)),
    ("sky", "Sky places", (120, 200, 250)), ("deep", "Underground and underwater", (150, 80, 220)), ("wonder", "Castles and wonders", (220, 180, 40)), ("station", "Stations and ports", (120, 120, 130)),
]
P = [
    # ---- cities and towns
    ("metro", "Metro Central", "city", -41, 64, -40, "S", "The big city in the middle: skyscrapers, the park with its fountain, and the central station.", "Central station: all lines start here."),
    ("market", "Market Plaza", "city", 55, 64, -30, "S", "Neon market in Metro Central. The lever on the pedestal switches the floor lights.", "Central station, then walk east."),
    ("harbor", "Harbor City", "city", -128, 64, 122, "E", "Port city with a glass station, cranes and ships.", "Grand Tour, or West line to Westfield and then the Harbor line."),
    ("northgate", "Northgate", "city", -33, 69, -106, "N", "Town in the north with its own station.", "North line, or Grand Tour."),
    ("skyport", "Skyport", "city", 115, 65, -158, "E", "Town under the floating city. The Sky Lift starts here.", "North line to Northgate, then the Sky line. Or Grand Tour."),
    ("westfield", "Westfield", "city", -218, 68, 5, "W", "Town behind the western hills.", "West line."),
    ("stonecross", "Stonecross", "city", 243, 64, -63, "W", "Village by a lake in the north-east.", "Grand Tour."),
    ("fairground", "Fairground", "city", 231, 64, -25, "S", "Town in the east.", "East line to Deepholm, then the Fair line. Or Grand Tour."),
    ("eastvale", "Eastvale", "city", 243, 65, 145, "N", "Quiet village in the south-east.", "Grand Tour."),
    ("vegas", "Las Vegas Strip", "city", 930, 67, 646, "N", "Thirteen casinos, the Sphere, the Eiffel Tower and a fountain show. All machines are free.", ""),
    ("neoncity", "Neon City", "city", 813, 70, 662, "N", "Cyberpunk city: billboards, news TVs, sky bridges and lifts to every roof.", ""),
    # ---- rides
    ("pier", "Pier 63", "ride", -60, 66, 112, "S", "Boardwalk with kiosks, neon and the fair.", "Grand Tour."),
    ("leviathan", "Leviathan Roller Coaster", "ride", -59, 70, 126, "S", "Walk into a car and hold on. Sneak to get off.", "Grand Tour to Pier 63."),
    ("fair", "Ferris Wheel and Fair", "ride", -70, 67, 150, "N", "Ferris wheel, carousel, swings and a drop tower.", "Grand Tour to Pier 63."),
    ("cruise", "Cruise Ship MS Atlantis Star", "ride", -146, 64, 252, "E", "Board at the wharf. The ship sails to Port Liana and Sandport.", "Grand Tour to Harbor City, then walk south."),
    ("tour", "Grand Tour Train", "ride", -35, 95, 10, "S", "High train line over the whole land and out to the islands, 13 stops.", "You are there: Metro Central stop."),
    # ---- competitions
    ("frostfire", "Frostfire Island", "play", -221, 64, 290, "S", "Obstacle race for two: ice, lava, boats, crushers and a volcano. Three levels, best times on the board.", ""),
    ("maze", "The Labyrinth", "play", 288, 66, -14, "E", "Giant maze with 28 traps and a secret tunnel. Find the Heart!", "Grand Tour to Labyrinth, then follow the lit path."),
    # ---- islands
    ("santa", "Santa's Village", "island", -336, 64, 305, "S", "Snowy island with workshops, reindeer and the giant elf.", ""),
    ("claus", "Claus House", "island", -387, 70, 293, "S", "Santa's own house, on the hill.", ""),
    ("liana", "Verdant Isle (jungle)", "island", 190, 64, 388, "S", "Jungle island. Follow the mossy trail: something is hidden in there.", "Cruise ship to Port Liana, or Grand Tour."),
    ("temple", "Temple of the Jaguar", "island", 221, 64, 434, "W", "Climb the temple and look for the jaguar button.", "Grand Tour to Verdant Isle."),
    ("oasis", "Sunscar Oasis", "island", 394, 64, 512, "W", "Palms and water in the desert.", "Grand Tour to Sunscar Pyramids."),
    # ---- sky
    ("skycity", "Sky City", "sky", 160, 181, -184, "N", "A city floating high in the air, with planes to fly.", "Sky line to Skyport, then the Sky Lift."),
    ("pandora", "Pandora Peaks", "sky", 168, 197, -270, "N", "Floating islands with rope bridges and waterfalls.", "Sky City, then the bridge at its north edge."),
    ("hometree", "Hometree", "sky", 162, 197, -275, "N", "A giant hollow tree. A lever lights the rune floor.", "From Pandora Peaks, on foot."),
    ("spire", "Hallelujah Spire", "sky", 92, 215, -354, "W", "The highest island of all.", "From Pandora Peaks, on foot."),
    ("roost", "Banshee Roost", "sky", 92, 189, -262, "N", "Landing pad for aircraft in the clouds.", "From Pandora Peaks, on foot."),
    ("grotto", "Crystal Grotto", "sky", 216, 187, -262, "E", "A cave of crystals with a light show.", "From Pandora Peaks, on foot."),
    # ---- underground / underwater
    ("atlantis", "Atlantis", "deep", -8, 28, 191, "S", "City under glass on the sea floor. Five domes joined by tunnels.", "South line to Atlantis, then the glass lift."),
    ("dive", "Dive Dock", "deep", 73, 28, 203, "N", "Jump into the moon pool and swim out into the sea.", "South line to Atlantis, then east through the tunnels."),
    ("observatory", "Observatory Dome", "deep", -89, 28, 203, "N", "The far west dome of Atlantis.", "South line to Atlantis, then west through the tunnels."),
    ("deepholm", "Deepholm", "deep", 169, 65, 51, "W", "City in a cave with a lake, a waterfall and crystals.", "East line."),
    ("underworld", "Underworld Line", "deep", -13, 45, 4, "E", "Hall under the city. The train spirals down to the Underworld.", "Stairs down under the central station."),
    ("lumen", "Lumen Terraces", "deep", 21, 21, 99, "S", "Glowing crimson gardens, first stop on the way down.", "Underworld Line, stop 1."),
    ("crystal", "Crystal Reach", "deep", 21, -3, 5, "N", "Soul fire cathedrals.", "Underworld Line, stop 2."),
    ("forge", "Forgeheart", "deep", 21, -27, 99, "S", "Fortress of fire with lava and piston hammers.", "Underworld Line, stop 3."),
    ("erebus", "Erebus", "deep", 21, -51, 5, "N", "The bottom of the Underworld. Careful, real lava.", "Underworld Line, last stop."),
    # ---- castles and wonders
    ("castle", "Castle Stormhold", "wonder", -240, 69, -298, "N", "Moat, throne room, dungeon, a secret tunnel, and weapons on the walls.", ""),
    ("dungeon", "Castle Dungeon", "wonder", -234, 59, -334, "W", "Cells, a lava bridge, a sleeping dragon and its treasure. On foot: stairs in the castle armoury.", ""),
    ("greatwall", "The Great Wall", "wonder", -441, 108, -284, "N", "Walk the ridge from tower to tower, five in all. Stairs go down to the Jade Garden.", ""),
    ("jadegarden", "Jade Garden and Pagoda", "wonder", -378, 72, -284, "N", "Seven-floor pagoda with a dragon round it, tea house and koi pond.", ""),
    ("outpost", "Galaxy Outpost", "wonder", 820, 69, 549, "N", "Desert spaceport: board the freighter, climb the walker, explore the crashed cruiser.", ""),
    ("stratdeck", "The Strat sky deck", "ride", 959, 145, 486, "S", "The top of the highest tower in Las Vegas. Tap the lift button to go down.", ""),
    ("pyramid", "Great Pyramid", "wonder", 426, 64, 432, "S", "The door is ahead. A secret vault hides inside.", "Grand Tour to Sunscar Pyramids."),
    ("sunpyramid", "Pyramid of the Sun", "wonder", 506, 64, 424, "W", "Hall of Pillars. Pull the lever by the sun discs.", "Grand Tour to Sunscar Pyramids."),
    ("moonpyramid", "Pyramid of the Moon", "wonder", 461, 64, 514, "E", "A burial chamber deep inside.", "Grand Tour to Sunscar Pyramids."),
    ("sphinx", "The Sphinx", "wonder", 358, 64, 458, "E", "At the end of the Avenue of Sphinxes.", "Grand Tour to Sandport."),
    # ---- stations and ports
    ("station", "Central Station platforms", "station", -15, 65, 6, "E", "West, North, East and South lines. Stairs lead up to the Grand Hub.", "You are there."),
    ("terminus", "Harbor Terminus", "station", -152, 65, 118, "E", "Glass station of Harbor City.", "Harbor line."),
    ("terminal", "Cruise Terminal", "station", -158, 64, 211, "S", "Hall for the cruise ship. The wharf is to the south.", "Grand Tour to Harbor City, then walk south."),
    ("sandport", "Sandport", "station", 330, 64, 399, "S", "Port of the desert island.", "Cruise ship, or Grand Tour."),
    ("landing", "Atlantis Landing", "station", -13, 65, 140, "S", "End of the South line, by the glass lift down to Atlantis.", "South line, or Grand Tour."),
]
HUB = ("hub", "Grand Hub", "station", -8, 72, 21, "S", "Fast travel to everywhere, the big map, and stairs down to the trains.", "Central station, up the stairs.")
IDS = {p[0]: p for p in P + [HUB]}
assert len(IDS) == len(P) + 1, "double id"
# the gates along the walls of the Grand Hub, from the entrance (north) to the map wall (south): west side, east side.  None = kept free for the next new area
GATES_W = ["harbor", "pier", "leviathan", "cruise", "frostfire", "santa", "castle", "tour", "northgate", "atlantis", "underworld", "greatwall", "outpost"]
GATES_E = ["skycity", "pandora", "skyport", "deepholm", "maze", "fairground", "liana", "temple", "pyramid", "sunpyramid", "sphinx", "vegas", "neoncity"]
for g in GATES_W + GATES_E: assert g is None or g in IDS, g

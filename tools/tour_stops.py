#!/usr/bin/env python3
"""GRAND TOUR - stop list (DATA ONLY).  To add an area: add ONE line below, then run   PYTHONPATH=tools/pylibs python3 tools/tour_build.py all   (see tools/tour_README.md).

The line is ONE shuttle (A -> B and back), an elevated coaster-like guideway on pylons.  The order of the entries is the order along the line.
  stop(name, x, z, facing, short=..., y=..., enabled=..., note=...)
        a station.  x,z = wanted position (the planner may slide it up to 40 blocks to the nearest free site), facing = direction of travel A->B through the station (N/E/S/W),
        short = text for the block-letter name board (<= 10 characters), y = minimum deck height of the platform (optional; the planner raises it when the surroundings need it),
        lock=True uses exactly x,z (no site search), r = site search radius in blocks (default 14), along=N slides the stop only N blocks along the track direction (to keep stops on one straight), enabled=False keeps the line in the file but out of the build (e.g. an area that is not built yet), note = text for signs/README.
  via(x, z, facing=None)   a shaping point the track must pass (facing = heading there, optional).  Use it to steer the line around mountains / through gaps.
Everything else (route spline, grades <= 1:5.5, radius >= 12, heights from the terrain/structure model, pylons, stations, stairs, signs, the service for trains_data.py) is generated."""
STOPS = []
def stop(name, x, z, facing, short=None, y=None, enabled=True, note="", sign=None, kind_label="Station", lock=False, r=14, along=None):
    STOPS.append(dict(kind="stop", name=name, x=x, z=z, facing=facing, short=(short or name.upper())[:10], y=y, enabled=enabled, note=note, sign=sign, label=kind_label, lock=lock, r=r, along=along))
def via(x, z, facing=None, enabled=True):
    STOPS.append(dict(kind="via", x=x, z=z, facing=facing, enabled=enabled))

# ---- west: Harbor City -> Pier 63 -> Atlantis (turn-around loop over the end of the causeway) -> back north to Metro Central
stop("Harbor City",     -150,  96, "E", short="HARBOR",   note="Harbor City north gate")
stop("Pier 63",          -72,  90, "E", short="PIER 63",  note="boardwalk, fair, Leviathan coaster")
stop("Atlantis Landing",  -10, 134, "S", short="ATLANTIS", note="causeway end, glass lift to the undersea city")
via(-10, 176, "S"); via(4, 190, "E"); via(18, 176, "N")                     # turn-around loop (radius 14) over the sea beyond the causeway end; the lift stands at x-10..-6 z173..177, the dome top is y60
via(18, 110, "N"); via(-38, 58, "N")
stop("Metro Central",    -38,   10, "N", short="METRO",    lock=True, note="west lawn south of the park next to the central station (the park pond-lights keep-out x-50..-27 z-41..-19 is respected: nothing of the tour stands on the ground there)")
# ---- north and east: Northgate -> Skyport / Sky Lift -> Stonecross -> Fairground -> Eastvale
# (Skyport is locked: the town is dense, this is the only free tower site; the Sky pillar at (84,-204) is a 15 wide stone-brick column, the canopy stays 4 blocks from it)
via(-8, -46, "N"); via(-8, -74, "N")                                       # north of Metro the straight line x=-38 has no free ground for 74 blocks (park keep-out + Metro tiles): swing east to the free strip x-8..2 and back
stop("Northgate",        -38, -128, "N", short="NORTHGATE", note="town on the Sky line")
via(-16, -180, "E")
stop("Skyport",           72, -185, "E", short="SKYPORT", lock=True, note="Sky Lift base: lift at 116,-160 up to the Sky City")
# stop("Pandora Peaks", 190, -300, "N", y=172, short="PANDORA", enabled=False, note="floating islands north of the Sky City (needs the Pandora pack placed + a spur up from the Sky City)")
via(132, -173, "E"); via(160, -169, "E"); via(198, -168, "E"); via(224, -144, "S")
# Stonecross -> Labyrinth -> Fairground stand on ONE straight guideway (x=238, E/X nodes of neighbours coincide: no curve between them). There is only 82 blocks between the Stonecross and the old Fairground
# site, so a new stop cannot be squeezed in with a curve on each side; the three stops are site-locked on the same axis instead (the planner cannot slide a stop inside a zero-gap chain; Labyrinth/Fairground
# towers are chosen against each other). The maze keep-out starts at x263 (tour_obst.MAZE_X0), the East Road z-19..-9 runs under the Fairground platform, the West Gate (288,66,-14) is 50 blocks east of the platform axis.
stop("Stonecross",       238,  -86, "S", short="STONECROSS", lock=True)
stop("Labyrinth",        238,  -44, "S", short="LABYRINTH", lock=True, sign=("Labyrinth gate", "288,66,-14 east", "Stairs up"), note="Labyrinth West Gate (288,66,-14): 77 blocks east-south-east of the stair foot (Tarn End streets, then the East Road)")
stop("Fairground",       238,   -2, "S", short="FAIRGROUND", lock=True, note="fun park; Deepholm East Portal is 40 blocks west; Labyrinth West Gate 58 blocks east along the East Road")
stop("Eastvale",         238, 122, "S", short="EASTVALE")
# ---- south-east over the natural land bridge to Sunscar and Verdant
via(228, 236); via(300, 300); via(370, 338, "E"); via(392, 366, "S")
stop("Sunscar Pyramids", 392, 408, "S", short="PYRAMIDS", note="Step Pyramid, Great Pyramid, Sphinx")
via(372, 452, "W")
stop("Sandport",         326, 452, "W", short="SANDPORT", note="Sunscar west quay, cruise-ship berth to the north")
via(232, 481, "W")                                   # approach Verdant from the south: the only free N-S corridor is the temple trail x206..212, the platform axis is x=203
stop("Verdant Isle",     203, 438, "N", short="VERDANT",  note="Port Liana / Temple of the Jaguar (treetop station over the temple trail)")

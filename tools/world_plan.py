#!/usr/bin/env python3
"""WORLD PLAN (single source of truth).  World frame: x -288..271 (west->east), z -224..223 (north->south), flat ground y=63.
Existing, fixed: Sky City at y>=180 over x56..264 z-216..-120 (Sky Lift at x116 z-160); underground subway at y~45 along z=0 from x=-244 to 220,
hub (-8,0), Atlantis line south along x=-8 to the deep station at (-8,158) y14.
usage: world_plan.py render <out.png>      (needs numpy+PIL: PYTHONPATH=.../pylibs)"""
import math, sys

X0, X1, Z0, Z1 = -288, 271, -224, 223
GROUND = 63

# ---------------------------------------------------------------- settlements: (name, x, z, kind, radius)
# kind drives style/progression:  city (towers core -> mid-rise -> suburbs) | town (brick/stone, main street, plaza) | village (timber, farms, well)
#                                 | hamlet (a handful of cottages) | special (underground / undersea)
SETTLEMENTS = [
    ("Metro Central", -8,    0, "city",    62),
    ("Harbor City", -150,  122, "city",    44),
    ("Deepholm",     141,   40, "underground", 55),
    ("Atlantis",      -8,  176, "undersea", 52),
    ("Northgate",    -50, -150, "town",    24),
    ("Skyport",      116, -140, "town",    22),      # below the Sky Lift
    ("Westfield",   -244,    0, "town",    24),      # over the existing Village subway station
    ("Fairground",   220,    0, "town",    22),      # over the existing Fun Park subway station
    ("Southbridge",   40,   96, "town",    20),
    ("Highmoor",    -176, -120, "village", 14),
    ("Ashford",      -96,  -72, "village", 12),
    ("Millbrook",     60,  -70, "village", 12),
    ("Stonecross",   200,  -90, "village", 12),
    ("Eastvale",     230,   96, "village", 12),
    ("Lowmarsh",    -220,   60, "village", 12),
    ("Fernhollow",  -208,  186, "village", 11),
    ("Cairn",         20,  -190, "hamlet",  7),
    ("Oakhurst",    -130,   -8, "hamlet",  7),
    ("Windle",       214,  150, "hamlet",  7),
    ("Rushby",      -250,  -90, "hamlet",  7),
    ("Tarn End",     255,  -30, "hamlet",  7),
]

# ---------------------------------------------------------------- terrain: mountain ranges (polyline spine, half-width, peak height above ground)
RANGES = [
    ("West Range", [(-170, -215), (-158, -130), (-150, -40), (-156, 40), (-168, 68)], 34, 95),
    ("East Ridge", [(112, -80), (150, -30), (162, 40), (150, 110), (132, 175)], 38, 105),
    ("North Hills", [(-120, -222), (-40, -205), (30, -215)], 24, 48),
]
# sea (south bay): centre, radii, coastline wobble; floor depth in blocks below ground
SEA = dict(cx=-8, cz=215, rx=165, rz=100, floor_y=26)

# ---------------------------------------------------------------- transport corridors
RAIL = [   # mainline (surface/tunnel/bridge decided by terrain); each is a polyline through stations
    ("West line",   [(-8, 0), (-90, 8), (-158, 4), (-244, 0)]),                      # Metro -> Westfield, tunnel under West Range
    ("Harbor line", [(-244, 0), (-236, 70), (-186, 122), (-142, 122)]),   # v3c: straight 32-cell run into the waterfront terminus (was a diagonal end at (-150,122))
    ("South line",  [(-8, 0), (-8, 80), (-8, 158)]),                                 # Metro -> Atlantis (existing subway tunnel)
    ("East line",   [(-8, 0), (60, 4), (84, 9), (108, 40), (158, 40)]),    # v3d: straight 43-cell run (x108..150) into the Deepholm station                       # Metro -> Deepholm, tunnel into the East Ridge
    ("Fair line",   [(158, 40), (172, 32), (192, 0), (246, 0)]),                  # v3d: starts at the Deepholm station east end                  # v3: approaches Fairground along the E-W axis so the station has a straight run
    ("North line",  [(-8, 0), (-30, -80), (-50, -150)]),
    ("Sky line",    [(-50, -150), (20, -150), (116, -140)]),
]
ROADS = [  # (name, polyline, class) class: highway / road / lane / track(dirt)
    ("Ring Road", [(-8, -90), (50, -80), (76, -22), (78, 45), (55, 98), (-60, 100), (-98, 68), (-100, 20), (-88, -15), (-78, -60), (-8, -90)], "road"),   # v3: the west side keeps to the EAST bank of the river (v2 ran along/in it on a long deck)
    ("Harbor Road",  [(-98, 68), (-125, 96), (-148, 104)], "road"),   # v3c: stops at the north edge of the city (the grid streets take over)
    ("Westfield Rd", [(-100, 20), (-190, 10), (-244, 0)], "road"),
    ("North Road",   [(-8, -90), (-50, -150)], "road"),
    ("Sky Road",     [(-50, -150), (30, -146), (116, -140)], "road"),
    ("East Road",    [(77, -10), (118, -10), (182, -12), (214, -14), (246, -14)], "road"),   # v3: leaves the Ring Road north of the East line and crosses the ridge in its own tunnel
    ("Deep Road",    [(110, 20), (128, 40)], "road"),
    ("South Road",   [(60, 100), (40, 96)], "road"),
    ("Village lanes", [(-100, -70), (-96, -72)], "lane"),
]
SKY_CITY = (56, -216, 264, -120)

def ridge_height(x, z):
    h = 0.0
    for _, pts, w, peak in RANGES:
        best = 1e9
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            dx, dz = bx - ax, bz - az
            t = max(0, min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
            d = math.hypot(x - (ax + t * dx), z - (az + t * dz))
            best = min(best, d)
        k = math.exp(-(best / w) ** 2 * 1.6)
        # cheap deterministic roughness
        n = 0.82 + 0.18 * math.sin(x * 0.11 + z * 0.07) * math.cos(z * 0.13 - x * 0.05)
        h = max(h, peak * k * n)
    return h

def sea_depth(x, z):
    s = SEA
    wob = 1 + 0.10 * math.sin(x * 0.045) + 0.07 * math.sin(z * 0.06 + 1.3)
    d = math.hypot((x - s["cx"]) / (s["rx"] * wob), (z - s["cz"]) / (s["rz"] * wob))
    if d >= 1: return 0.0
    return (GROUND - s["floor_y"]) * min(1.0, (1 - d) * 3.0)

def render(path, scale=2):
    from PIL import Image, ImageDraw
    W, H = (X1 - X0 + 1) * scale, (Z1 - Z0 + 1) * scale
    im = Image.new("RGB", (W, H)); px = im.load()
    for ix in range(W):
        for iz in range(H):
            x, z = X0 + ix / scale, Z0 + iz / scale
            sd = sea_depth(x, z); h = ridge_height(x, z)
            if sd > 0:
                v = max(0, 1 - sd / 40.0); px[ix, iz] = (int(30 + 40 * v), int(70 + 80 * v), int(150 + 60 * v))
            elif h > 4:
                g = min(1.0, h / 100.0); px[ix, iz] = (int(110 + 110 * g), int(100 + 110 * g), int(80 + 120 * g))
            else:
                px[ix, iz] = (116, 170, 92)
    d = ImageDraw.Draw(im)
    T = lambda x, z: ((x - X0) * scale, (z - Z0) * scale)
    # existing subway (dotted blue) + sky city outline
    for a, b in (((-244, 0), (220, 0)), ((-8, 0), (-8, 158))):
        d.line([T(*a), T(*b)], fill=(40, 60, 180), width=1)
    d.rectangle([T(SKY_CITY[0], SKY_CITY[1]), T(SKY_CITY[2], SKY_CITY[3])], outline=(255, 255, 255), width=2)
    for name, pts, cls in ROADS:
        col = {"highway": (60, 60, 60), "road": (90, 90, 90), "lane": (150, 120, 80), "track": (170, 140, 100)}[cls]
        d.line([T(*p) for p in pts], fill=col, width={"highway": 4, "road": 3, "lane": 2, "track": 2}[cls])
    for name, pts in RAIL:
        d.line([T(*p) for p in pts], fill=(0, 0, 0), width=3)
        d.line([T(*p) for p in pts], fill=(255, 255, 255), width=1)
    rad = {"city": 1.0, "undersea": 1.0, "underground": 1.0, "town": 1.0, "village": 1.0, "hamlet": 1.0}
    col = {"city": (230, 60, 60), "town": (240, 170, 40), "village": (250, 230, 90), "hamlet": (255, 255, 255), "underground": (150, 60, 200), "undersea": (60, 220, 220)}
    for name, x, z, kind, r in SETTLEMENTS:
        cx, cz = T(x, z); rr = r * scale
        d.ellipse([cx - rr, cz - rr, cx + rr, cz + rr], outline=col[kind], width=2)
        d.ellipse([cx - 4, cz - 4, cx + 4, cz + 4], fill=col[kind])
        d.text((cx + 6, cz - 14), name, fill=(0, 0, 0))
    im.save(path)

if __name__ == "__main__":
    if sys.argv[1] == "render": render(sys.argv[2]); print("rendered", sys.argv[2])

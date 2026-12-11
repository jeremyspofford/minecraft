#!/usr/bin/env python3
"""Metro Central station tile (30x30, ground y=G).  A raised concourse hall (deck at local y=G+8) stands over the rail crossing; trains run beneath it.
Platforms = paving at bed height (G+1) beside the track beds; four stairways (2 wide, 7 steps) climb from the platforms to the deck; clock tower on top.
`bed` = set of (lx,lz) tile-local cells that are track bed / rail and must never be touched (void) up to rail height (local y <= G+2).
Local y: G = street surface block, G+1 = bed/platform block (world y64), G+2 = rails."""
import math
from mcstruct import Struct
from bldg import B, stair, slab

def make_station(blk, H, rng, bed, G, street, oak):
    st = Struct(30, H, 30); st.fill_all("void"); b = B(st)
    PV = G + 1                     # platform / bed block level
    DECK = G + 8                   # concourse deck block level (clearance: rails G+2, free G+3..G+7)
    FL = DECK + 1                  # concourse floor walking level (blocks stand here)
    X0, X1, Z0, Z1 = 4, 25, 4, 25  # hall footprint = platform area
    # ---- ground: everything except bed cells gets dirt body + (street level) grass; air above
    for x in range(30):
        for z in range(30):
            if (x, z) in bed: continue
            st.fill(x, 0, z, x, G - 1, z, "dirt"); st.set(x, G, z, "grass_block"); st.fill(x, G + 1, z, x, H - 1, z, "air")
    street(b, rng)
    for (x, z) in bed:                                                       # clear the air above the beds (trees etc.) but leave rails/bed
        if 0 <= x < 30 and 0 <= z < 30: st.fill(x, G + 3, z, x, H - 1, z, "air")
    # ---- platform paving at PV, perimeter stair ring up from the street
    for x in range(3, 27):
        for z in range(3, 27):
            if (x, z) in bed: continue
            ring = x in (3, 26) or z in (3, 26)
            if ring:
                asc = "E" if x == 3 else "W" if x == 26 else "S" if z == 3 else "N"
                st.fill(x, G, z, x, G, z, "stone_bricks"); st.set(x, PV, z, stair("stone_brick", asc))
            else:
                st.fill(x, G, z, x, G, z, "stone_bricks"); st.set(x, PV, z, "polished_andesite" if (x + z) % 7 else "smooth_stone")
    for x in range(X0, X1 + 1):                                              # yellow safety line next to the beds
        for z in range(Z0, Z1 + 1):
            if (x, z) in bed: continue
            if any((x + dx, z + dz) in bed for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))): st.set(x, PV, z, "yellow_concrete")
    # ---- stairways: (z0, ascending direction, first x)  2 wide, 7 steps (k=0..6), rise 7 -> deck surface
    stairs = [(7, "E", 4), (22, "E", 4), (7, "W", 25), (22, "W", 25)]
    holes = set(); tops = set()
    for (zc, asc, xs) in stairs:
        for k in range(7):
            x = xs + k if asc == "E" else xs - k
            for z in (zc, zc + 1):
                if k: st.fill(x, PV + 1, z, x, PV + k, z, "smooth_quartz")
                st.set(x, PV + 1 + k, z, stair("quartz", asc))
                if k < 6: holes.add((x, z))
                else: tops.add((x, z))
    # ---- columns (skip cells inside the bed), deck
    cols = []
    for a in (4, 11, 18, 25):
        for p in ((4, a), (25, a), (a, 4), (a, 25)):
            x, z = p
            while (x, z) in bed or any(abs(x - hx) < 1 and abs(z - hz) < 1 for hx, hz in holes): x += 1 if x < 15 else -1
            cols.append((x, z))
    for (x, z) in set(cols):
        st.fill(x, PV + 1, z, x, DECK - 1, z, "quartz_pillar"); st.set(x, PV, z, "stone_bricks") if (x, z) not in bed else None
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            if (x, z) in holes or (x, z) in tops:
                continue
            st.set(x, DECK, z, "smooth_quartz" if (x + z) % 2 else "polished_diorite")
    for x in range(X0, X1 + 1):                                              # deck edge trim
        for z in (Z0, Z1):
            if (x, z) not in holes: st.set(x, DECK, z, "quartz_block")
    for z in range(Z0, Z1 + 1):
        for x in (X0, X1):
            if (x, z) not in holes: st.set(x, DECK, z, "quartz_block")
    for (x, z) in holes:                                                     # railing around stair holes (not the top end)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, z + dz)
            if n in holes or n in tops or not (X0 <= n[0] <= X1 and Z0 <= n[1] <= Z1): continue
            if st.get(n[0], DECK, n[1]) != "air" and (n[0], n[1]) not in holes:
                st.set(n[0], FL, n[1], "iron_bars")
    # lanterns hanging under the deck over the platforms
    for x in range(X0 + 2, X1, 5):
        for z in range(Z0 + 2, Z1, 5):
            if (x, z) not in holes and st.get(x, DECK, z) != "air": st.set(x, DECK - 1, z, 'lantern ["hanging"=true]')
    # ---- hall: glass walls between pillars, cornice, roof with skylight, clerestory, clock tower
    WT = FL + 6                                                              # last wall level
    RF = WT + 1                                                              # roof level
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            edge = x in (X0, X1) or z in (Z0, Z1)
            if not edge: continue
            along = z if x in (X0, X1) else x
            pier = (along - X0) % 4 == 0 or (x in (X0, X1) and z in (Z0, Z1))
            st.fill(x, FL, z, x, WT, z, "quartz_pillar" if pier else "light_blue_stained_glass")
            st.set(x, FL, z, "quartz_block")                                  # sill course
    # doorways at the head of each stairway are open (holes), plus a gap so the hall is enterable from the stairs only; fine
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            st.set(x, RF, z, "smooth_quartz")
    for x in range(X0, X1 + 1):
        for z in (Z0, Z1): st.set(x, RF + 1, z, slab("quartz"))
    for z in range(Z0, Z1 + 1):
        for x in (X0, X1): st.set(x, RF + 1, z, slab("quartz"))
    for x in range(10, 20):                                                    # skylight over the concourse centre
        for z in range(10, 20): st.set(x, RF, z, "glass")
    CL0, CL1 = 8, 21                                                           # clerestory walls
    CW = RF + 3
    for x in range(CL0, CL1 + 1):
        for z in range(CL0, CL1 + 1):
            if x in (CL0, CL1) or z in (CL0, CL1):
                along = z if x in (CL0, CL1) else x
                pier = (along - CL0) % 3 == 0 or (x in (CL0, CL1) and z in (CL0, CL1))
                st.fill(x, RF + 1, z, x, CW, z, "quartz_pillar" if pier else "glass")
    for x in range(CL0, CL1 + 1):
        for z in range(CL0, CL1 + 1):
            st.set(x, CW + 1, z, "smooth_quartz")
    # clock tower 5x5 centred on the track crossing (15,15)
    TW0, TW1 = 13, 17; TB = CW + 2; TT = TB + 13
    st.fill(TW0, CW + 2, TW0, TW1, TT, TW1, "smooth_quartz")
    for k in (TW0, TW1):
        for y in range(CW + 2, TT + 1):
            st.set(k, y, TW0, "quartz_pillar"); st.set(k, y, TW1, "quartz_pillar")
    cy = TB + 6
    for (cx, cz, face) in ((15, TW0, "N"), (15, TW1, "S"), (TW0, 15, "W"), (TW1, 15, "E")):   # clock faces
        for d in (-1, 0, 1):
            for e in (-1, 0, 1):
                px, pz = (cx + d, cz) if face in "NS" else (cx, cz + d)
                st.set(px, cy + e, pz, "white_concrete")
        px, pz = (cx, cz)
        st.set(px, cy, pz, "black_concrete"); st.set(px, cy + 1, pz, "black_concrete")
    for k in range(3):                                                         # hip roof
        lo, hi = TW0 - 1 + k, TW1 + 1 - k
        for x in range(lo, hi + 1):
            for z in range(lo, hi + 1):
                edge = x in (lo, hi) or z in (lo, hi)
                if edge: st.set(x, TT + 1 + k, z, stair("dark_oak", "S" if z == lo else "N" if z == hi else "E" if x == lo else "W"))
                else: st.set(x, TT + 1 + k, z, "dark_oak_planks")
    st.set(15, TT + 4, 15, "dark_oak_planks"); st.fill(15, TT + 5, 15, 15, TT + 8, 15, "iron_bars"); st.set(15, TT + 9, 15, "sea_lantern")
    # ---- interior furnishing (on the floor level FL)
    for x in range(11, 20): st.set(x, FL, 7, "dark_oak_planks")                                    # ticket counter
    for x in range(11, 20):
        if (x - 11) % 3 == 1: st.set(x, FL + 1, 7, "lantern")
    for x in range(9, 22):                                                    # departure board
        for y in (FL + 3, FL + 4, FL + 5):
            st.set(x, y, 5, "black_concrete" if (x + y) % 3 else rng.choice(["lime_concrete", "yellow_concrete", "orange_concrete"]))
    for (bx, bz) in ((9, 17), (9, 22), (19, 17), (19, 22), (12, 20), (17, 20)):      # benches, back to back, facing out
        for x in range(bx, bx + 3):
            if not any(c in holes or c in tops for c in ((x, bz), (x, bz + 1), (x, bz - 1), (x, bz + 2))): st.set(x, FL, bz, stair("spruce", "N")); st.set(x, FL, bz + 1, stair("spruce", "S"))
    for (px, pz) in ((5, 5), (24, 5), (5, 24), (24, 24), (11, 11), (19, 11), (11, 19), (19, 19)):
        if (px, pz) in holes or (px, pz) in tops: continue
        st.set(px, FL, pz, "spruce_planks"); st.set(px, FL + 1, pz, "flowering_azalea")
    for x in range(X0 + 1, X1):                                              # red carpet runner across the hall
        if (x, 15) not in holes: st.set(x, FL, 15, "red_carpet")
    for x in range(6, 24, 4):
        for z in range(6, 24, 4):
            if (x, z) not in holes and (x, z) != (15, 15): st.set(x, RF - 1, z, 'lantern ["hanging"=true]')
    # ---- the beds are never touched up to rail height
    for (x, z) in bed:
        if 0 <= x < 30 and 0 <= z < 30:
            for y in range(0, G + 3): st.set(x, y, z, "void")
    return st, [dict(hall="station")], []

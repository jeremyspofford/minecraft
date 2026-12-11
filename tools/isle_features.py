#!/usr/bin/env python3
"""Cool features for the two islands (called from desert_build.py / jungle_build.py, so a re-generation keeps them).
  sun_discs(p)      Sun Pyramid, Hall of Pillars: three gold-framed 'sun discs' (redstone lamps) in the far wall, driven by ONE lever beside them.  Hidden wiring inside the pyramid body:
                    lever -> wall block (strongly powered) -> dust behind the wall -> bus along the wall -> 'T stubs' -> lamps.  (Bedrock facts from the pier agent's lab tests: a dust cell with ONE
                    connection also powers the block at its opposite end; a lever powers the block it is attached to; lever_direction = the way the lever FACES, i.e. away from its wall.)
  eye_lamps(p)      Temple of the Jaguar, Hall of the Serpent: a redstone lamp under each carved eye block - touching the jaguar eye (stone button, strongly powers its eye block) makes the eye flash.
  neon_marquee(sc)  Sandport: a gantry over the quay promenade with a neon 'SANDPORT' board (froglight letters on black concrete, sea-lantern bulb frame, both faces readable).
  lighthouse(sc)    Port Liana: a striped lighthouse at the east end of the quay (ladder inside, glass lantern room, iron-pyramid + beacon on top: a real beam).
All builders only write cells; every one returns an info dict used by the lab test and the report."""
import isle_fix

# ------------------------------------------------------------------------------------------------------------ Sun Pyramid sun discs
SUN_LEVEL = 8                                                  # hall floor is h6, so h8 is a hand above the floor (lever height)
SUN_DISCS = (1, 4, 7)                                          # u of the disc centres on the hall's far wall (local v = 7); the sarcophagus ramp opening is at u -7..-3

def sun_discs(p):
    LV = SUN_LEVEL; info = dict(discs=[], lever=None, dust=[])
    for u in SUN_DISCS:
        for du in (-1, 0, 1):
            for dh in (-1, 0, 1):
                if du == 0 and dh == 0: p.set(u, 7, LV, "redstone_lamp"); info["discs"].append(p.w(u, 7) + (p.G + LV,))
                else: p.set(u + du, 7, LV + dh, "gold_block")
    for u in SUN_DISCS: p.set(u, 8, LV, "redstone_wire"); info["dust"].append(p.w(u, 8) + (p.G + LV,))           # T stubs (one connection: the bus) power the lamp at their far end
    for u in range(-1, SUN_DISCS[-1] + 1): p.set(u, 9, LV, "redstone_wire"); info["dust"].append(p.w(u, 9) + (p.G + LV,))        # the bus behind the wall
    p.set(-1, 8, LV, "redstone_wire"); info["dust"].append(p.w(-1, 8) + (p.G + LV,))                               # picks up the power of the lever's wall block
    face = p.ld((0, -1))                                                                                            # the lever faces into the hall (local -v)
    d = {"N": "north", "S": "south", "E": "east", "W": "west"}[face]
    p.set(-1, 6, LV, f'lever ["lever_direction"="{d}","open_bit"=false]'); info["lever"] = p.w(-1, 6) + (p.G + LV,); info["lever_dir"] = d
    p.set(0, 5, 6, "smooth_stone")                                                                                  # a plain floor tile: the sign job (signs.js okBase) only stands signs on its allow-list of ground blocks, not on smooth_sandstone
    info["sign_at"] = p.w(0, 5) + (p.G + 7,)                                                                        # feet level next to the lever, for the sign job
    return info

# ------------------------------------------------------------------------------------------------------------ Temple jaguar eyes
def eye_lamps(p, eyes):
    """eyes = [(u, v, h, (fu, fv))]: button cell, button faces (fu, fv); the eye block sits behind it at (u-fu, v-fv); put a lamp in the wall cell right under it"""
    out = []
    for (u, v, h, fc) in eyes:
        p.set(u - fc[0], v - fc[1], h - 1, "redstone_lamp"); out.append(p.w(u - fc[0], v - fc[1]) + (p.G + h - 1,))
    return out

# ------------------------------------------------------------------------------------------------------------ neon letters
FONT = {"S": ["111", "1..", "111", "..1", "111"], "A": ["111", "1.1", "111", "1.1", "1.1"], "N": ["1.1", "111", "111", "111", "1.1"], "D": ["11.", "1.1", "1.1", "1.1", "11."],
        "P": ["111", "1.1", "111", "1..", "1.."], "O": ["111", "1.1", "1.1", "1.1", "111"], "R": ["111", "1.1", "11.", "1.1", "1.1"], "T": ["111", ".1.", ".1.", ".1.", ".1."],
        "L": ["1..", "1..", "1..", "1..", "111"], "I": ["111", ".1.", ".1.", ".1.", "111"], "E": ["111", "1..", "11.", "1..", "111"], "H": ["1.1", "1.1", "111", "1.1", "1.1"],
        "U": ["1.1", "1.1", "1.1", "1.1", "111"], "G": ["111", "1..", "1.1", "1.1", "111"], "B": ["11.", "1.1", "11.", "1.1", "11."], "Z": ["111", "..1", ".1.", "1..", "111"]}

def word_pixels(word):
    px, x = [], 0
    for ch in word:
        g = FONT[ch]
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                if v == "1": px.append((x + c, r))
        x += len(g[0]) + 1
    return px, x - 1

def neon_marquee(sc, word="SANDPORT", cx=335, z=399, y0=71, ground=63):
    """3-thick board (z-1 front/north face, z core, z+1 back/south face) on two 2x3 posts.  Letters: first letter on the EAST end for readers on the north side (the ship / the gangway),
    first letter on the WEST end for readers on the south side (the town)."""
    px, tw = word_pixels(word); half = tw // 2 + 2
    x1, x2 = cx - half, cx + half; yb0, yb1 = y0 + 1, y0 + 7
    for post in (x1 - 2, x2 + 1):
        sc.fill(post, ground + 1, z - 1, post + 1, yb1 + 1, z + 1, "light_gray_concrete")
        for yy in range(ground + 3, yb1 + 1, 4): sc.fill(post, yy, z - 1, post + 1, yy, z - 1, "sea_lantern"); sc.fill(post, yy, z + 1, post + 1, yy, z + 1, "sea_lantern")
        sc.fill(post, ground + 1, z - 1, post + 1, ground + 1, z + 1, "gray_concrete")
    sc.fill(x1 - 2, y0, z - 1, x2 + 2, y0, z + 1, "gray_concrete"); sc.fill(x1 - 2, yb1 + 1, z - 1, x2 + 2, yb1 + 1, z + 1, "gray_concrete")
    sc.fill(x1, yb0, z - 1, x2, yb1, z + 1, "black_concrete")
    for zz in (z - 1, z + 1):                                                                         # bulb frame on both faces
        for x in range(x1, x2 + 1):
            for y in (yb0, yb1): sc.set(x, y, zz, "sea_lantern" if x % 2 == 0 else "light_gray_concrete")
        for y in range(yb0, yb1 + 1):
            for x in (x1, x2): sc.set(x, y, zz, "sea_lantern" if y % 2 == 0 else "light_gray_concrete")
    cols = ["ochre_froglight", "pearlescent_froglight", "verdant_froglight"]
    # which letter does a pixel column belong to?  (letters are 3 wide + 1 gap)
    for (c, r) in px:
        k = c // 4; mat = cols[k % 3]
        sc.set(cx + tw // 2 - c, yb1 - 1 - r, z - 1, mat)                                             # north face: first letter east
        sc.set(cx - tw // 2 + c, yb1 - 1 - r, z + 1, mat)                                             # south face: first letter west
    return dict(board=(x1, x2), y=(yb0, yb1), z=z, posts=(x1 - 2, x2 + 1))

# ------------------------------------------------------------------------------------------------------------ Port Liana lighthouse
def lighthouse(sc, x0=232, z0=384, ground=63, height=19):
    """5x5 tower on the promenade at the east end of the quay (door in the south wall facing the town): white concrete with red bands, a ladder inside, a glass lantern room on a gallery deck
    with an iron railing, an iron pyramid + beacon on the roof (a real white beam over the bay)."""
    x1, x2, z1, z2 = x0, x0 + 4, z0, z0 + 4; cxm, czm = x0 + 2, z0 + 2
    W, R = "white_concrete", "red_concrete"
    top = ground + height                                                                           # last wall row
    sc.fill(x1, ground, z1, x2, ground, z2, "smooth_stone")                                         # floor (flush with the promenade)
    for y in range(ground + 1, top + 1):
        band = ((y - ground - 1) // 3) % 2 == 1
        sc.fill(x1, y, z1, x2, y, z2, R if band else W)                                             # shell
        sc.fill(x1 + 1, y, z1 + 1, x2 - 1, y, z2 - 1, "air")                                        # hollow 3x3
    for y in range(ground + 1, top + 1): sc.set(cxm, y, z1 + 1, 'ladder ["facing_direction"=3]')    # ladder on the north wall (faces south, attached to the wall block behind it)
    sc.fill(cxm, ground + 1, z2, cxm, ground + 2, z2, "air")                                        # the door (south wall, 1 wide x 2 high)
    sc.set(cxm, ground + 3, z2, "chiseled_stone_bricks")
    for (lx, lz) in ((x1 + 1, z2 - 1), (x2 - 1, z2 - 1)): sc.set(lx, ground + 1, lz, "stone_bricks"); sc.set(lx, ground + 2, lz, 'lantern ["hanging"=false]')       # lamps by the door
    for y in (ground + 6, ground + 11, ground + 16):                                                # slit windows (not on the ladder wall)
        for (wx, wz) in ((x1, czm), (x2, czm)): sc.set(wx, y, wz, "glass_pane")
    fy = top + 1                                                                                    # gallery deck, two blocks wider all round: a 1-wide walkway + the railing on the outer ring
    sc.fill(x1 - 2, fy, z1 - 2, x2 + 2, fy, z2 + 2, "smooth_stone")
    sc.fill(x1 - 1, fy + 1, z1 - 1, x2 + 1, fy + 3, z2 + 1, "air")                                  # walkway headroom (clears anything an earlier version put here)
    sc.set(cxm, fy, z1 + 1, "air")                                                                  # ladder hatch: the ladder comes up into the lantern room
    for x in range(x1 - 2, x2 + 3):                                                                 # railing on the outer ring
        for z in range(z1 - 2, z2 + 3):
            if x in (x1 - 2, x2 + 2) or z in (z1 - 2, z2 + 2): sc.fill(x, fy + 1, z, x, fy + 1, z, "iron_bars")
    sc.fill(x1, fy + 1, z1, x2, fy + 4, z2, "glass")                                                # lantern room: glass shell ...
    sc.fill(x1, fy + 1, z1, x2, fy + 1, z2, W)                                                      # ... on a white base course
    sc.fill(x1 + 1, fy + 1, z1 + 1, x2 - 1, fy + 4, z2 - 1, "air")                                  # hollow 3x3
    sc.fill(cxm, fy + 1, z2, cxm, fy + 2, z2, "air")                                                # door out to the gallery (south)
    sc.set(cxm, fy + 4, czm, "sea_lantern")                                                         # the lamp, hung from the roof
    sc.fill(x1 - 1, fy + 5, z1 - 1, x2 + 1, fy + 5, z2 + 1, R)                                      # roof (overhangs the walkway)
    sc.fill(x1, fy + 6, z1, x2, fy + 6, z2, W)
    sc.fill(cxm - 1, fy + 7, czm - 1, cxm + 1, fy + 7, czm + 1, "iron_block")                       # beacon base (3x3 iron) + beacon
    sc.set(cxm, fy + 8, czm, "beacon")
    return dict(door=(cxm, ground + 1, z2), ladder=(cxm, z1 + 1), beacon=(cxm, fy + 8, czm), top=fy + 8, box=(x1 - 2, ground, z1 - 2, x2 + 2, fy + 8, z2 + 2))

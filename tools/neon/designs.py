"""Names shared by neon_build.py (pictures) and the area generators (which sign or advert goes where)."""
GLOW = {"pink": (255, 60, 170), "cyan": (40, 235, 255), "purple": (160, 70, 255), "lime": (130, 255, 60), "yellow": (255, 225, 50), "orange": (255, 140, 30), "red": (255, 45, 50), "blue": (50, 100, 255), "white": (245, 248, 255)}
#      id, big text, small text, background, text colour, picture
ADS = [("cola", "NOVA COLA", "Taste the stars", (70, 0, 20), (255, 70, 90), "can"), ("burger", "BYTE BURGER", "8 bits of beef", (70, 30, 0), (255, 200, 60), "burger"), ("taxi", "SKY TAXI", "Beat the traffic", (0, 30, 60), (90, 220, 255), "car"),
       ("robo", "ROBO PETS", "Never needs a walk", (20, 0, 60), (200, 130, 255), "robot"), ("moon", "MOON TOURS", "Back by dinner", (6, 6, 30), (240, 240, 200), "moon"), ("creeper", "CREEPER CAFE", "Coffee with a bang", (0, 40, 10), (120, 255, 110), "creeper"),
       ("kart", "NEON GP", "Race tonight", (50, 0, 50), (255, 80, 220), "flag"), ("ramen", "RAMEN 24H", "Hot and fast", (60, 10, 0), (255, 150, 60), "bowl"), ("gems", "GEM BANK", "Shiny savings", (0, 45, 50), (80, 255, 230), "gem"), ("dragon", "DRAGON AIR", "Fly with fire", (45, 0, 0), (255, 110, 40), "dragon")]
#        id, text, text colour, second colour
SIGNS = [("welcome", "WELCOME TO\nLAS VEGAS", (255, 60, 60), (255, 225, 80)), ("luxor", "LUXOR", (255, 200, 60), (255, 120, 30)), ("excalibur", "EXCALIBUR", (90, 150, 255), (255, 70, 70)), ("newyork", "NEW YORK\nNEW YORK", (255, 255, 255), (255, 60, 60)),
         ("mgm", "MGM GRAND", (80, 255, 140), (255, 215, 70)), ("paris", "PARIS", (120, 190, 255), (255, 215, 90)), ("bellagio", "BELLAGIO", (255, 235, 180), (90, 200, 255)), ("caesars", "CAESARS\nPALACE", (255, 215, 90), (255, 90, 60)),
         ("venetian", "THE\nVENETIAN", (255, 200, 110), (90, 220, 220)), ("treasure", "TREASURE\nISLAND", (255, 90, 60), (255, 220, 80)), ("flamingo", "FLAMINGO", (255, 90, 180), (255, 170, 60)), ("circus", "CIRCUS\nCIRCUS", (255, 80, 140), (255, 230, 80)),
         ("strat", "THE STRAT", (255, 70, 70), (255, 255, 255)), ("sphere", "SPHERE", (190, 110, 255), (60, 230, 255)), ("fremont", "FREMONT\nSTREET", (110, 255, 130), (255, 90, 200)), ("casino", "CASINO", (255, 220, 70), (255, 60, 60)),
         ("neoncity", "NEON CITY", (60, 240, 255), (255, 60, 190)), ("arcade", "ARCADE", (180, 255, 70), (170, 80, 255)), ("news", "NEWS 63", (255, 60, 60), (255, 255, 255)), ("hotel", "HOTEL", (255, 80, 200), (80, 220, 255))]
NEWS = [("BREAKING", "CREEPER ESCAPES FROM CAFE", "NOBODY HURT, ONE CAKE LOST", (190, 20, 30), "creeper"), ("SKY REPORT", "DRAGON SEEN OVER THE CASTLE", "GUARDS SAY IT WAS ONLY HUNGRY", (120, 40, 170), "dragon"),
        ("WEATHER", "SUNNY, THEN BLOCKY", "SNOW ONLY AT SANTA'S VILLAGE", (20, 90, 190), "moon"), ("SPORTS", "FROSTFIRE RECORD BROKEN", "WINNER FORGOT TO STOP RUNNING", (20, 130, 70), "flag")]
AD = {a[0]: i for i, a in enumerate(ADS)}; SIGN = {s[0]: i for i, s in enumerate(SIGNS)}
AW, AH, SW, SH = 4, 3, 6, 2                                       # blocks wide and high: adverts and TVs 4 x 3, signs 6 x 2
def screen(S, x, y, z, d, kind, design=0):
    """put up a screen: (x, z) = its left end as seen by the viewer, y = bottom row, d = the side it faces"""
    w, h = (SW, SH) if kind == "sign" else (AW, AH); dx, dz = {"N": (-1, 0), "S": (1, 0), "E": (0, -1), "W": (0, 1)}[d]; f = {"N": "north", "S": "south", "E": "east", "W": "west"}[d]
    if kind == "sign" and design > 15: kind, design, w, h = "sign_b", design - 16, SW, SH                                  # a block state has at most 16 values
    for i in range(w):
        for j in range(h):
            t = j * w + i; S.set(x + dx * i, y + h - 1 - j, z + dz * i, f'neon:{kind} ["minecraft:cardinal_direction"="{f}","neon:t"={t}' + ("" if kind == "tv" else f',"neon:d"={design}') + "]")
def lift(S, x, ys, z, d):
    """lift panels at every height in ys (same column): tap = next floor up (from the top: down to the lowest), sneak + tap = one floor down"""
    for y in ys: S.set(x, y, z, f'neon:lift ["minecraft:cardinal_direction"="{dict(N="north", S="south", E="east", W="west")[d]}"]')

import re, glob, os
def parse_fixfile(path):
    """returns list of (kind, box, block) for setblock/fill with block name (no states); ignores everything else"""
    out = []
    for line in open(path):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("AREA") or line == "ENDAREA": continue
        t = line.split()
        try:
            if t[0] == "setblock":
                x, y, z = int(t[1]), int(t[2]), int(t[3]); out.append(((x, y, z, x, y, z), t[4].replace("minecraft:", "")))
            elif t[0] == "fill":
                x1, y1, z1, x2, y2, z2 = (int(v) for v in t[1:7]); blk = t[7].replace("minecraft:", "")
                out.append(((min(x1, x2), min(y1, y2), min(z1, z2), max(x1, x2), max(y1, y2), max(z1, z2)), blk))
        except (ValueError, IndexError):
            pass
    return out

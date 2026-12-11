import struct, sys
tiles = set()
for path in sys.argv[1:]:
    raw = open(path, "rb").read()
    for i in range(0, len(raw), 7):
        x, z = struct.unpack("<hh", raw[i:i + 4]); tiles.add(((x + 288) // 64, (z + 224) // 64))
for tx, tz in sorted(tiles, key=lambda k: (k[1], k[0])):
    x1, z1 = tx * 64 - 288, tz * 64 - 224
    print(x1, z1, min(x1 + 63, 271), min(z1 + 63, 223))

#!/usr/bin/env python3
"""Turn on the 'Beta APIs' experiment in a Bedrock level.dat (LAB worlds only: the lab test pack needs @minecraft/server-gametest for simulated players).
usage: leveldat.py <level.dat>"""
import struct, sys

def rd(b, i, t):
    if t == 1: return b[i], i + 1
    if t == 2: return struct.unpack_from("<h", b, i)[0], i + 2
    if t == 3: return struct.unpack_from("<i", b, i)[0], i + 4
    if t == 4: return struct.unpack_from("<q", b, i)[0], i + 8
    if t == 5: return struct.unpack_from("<f", b, i)[0], i + 4
    if t == 6: return struct.unpack_from("<d", b, i)[0], i + 8
    if t == 7: n = struct.unpack_from("<i", b, i)[0]; return b[i + 4:i + 4 + n], i + 4 + n
    if t == 8: n = struct.unpack_from("<H", b, i)[0]; return b[i + 2:i + 2 + n], i + 2 + n
    if t == 9:
        et = b[i]; n = struct.unpack_from("<i", b, i + 1)[0]; i += 5; out = []
        for _ in range(n): v, i = rd(b, i, et); out.append(v)
        return (et, out), i
    if t == 10:
        out = []
        while True:
            tt = b[i]; i += 1
            if tt == 0: return out, i
            n = struct.unpack_from("<H", b, i)[0]; name = b[i + 2:i + 2 + n]; i += 2 + n
            v, i = rd(b, i, tt); out.append([tt, name, v])
    if t in (11, 12):
        n = struct.unpack_from("<i", b, i)[0]; w = 4 if t == 11 else 8; return b[i + 4:i + 4 + n * w], i + 4 + n * w
    raise ValueError(t)

def wr(t, v):
    if t == 1: return bytes([v & 255])
    if t == 2: return struct.pack("<h", v)
    if t == 3: return struct.pack("<i", v)
    if t == 4: return struct.pack("<q", v)
    if t == 5: return struct.pack("<f", v)
    if t == 6: return struct.pack("<d", v)
    if t == 7: return struct.pack("<i", len(v)) + v
    if t == 8: return struct.pack("<H", len(v)) + v
    if t == 9: return bytes([v[0]]) + struct.pack("<i", len(v[1])) + b"".join(wr(v[0], x) for x in v[1])
    if t == 10: return b"".join(bytes([tt]) + struct.pack("<H", len(n)) + n + wr(tt, x) for tt, n, x in v) + b"\x00"
    if t == 11: return struct.pack("<i", len(v) // 4) + v
    if t == 12: return struct.pack("<i", len(v) // 8) + v

def main(path):
    d = open(path, "rb").read(); ver, ln = struct.unpack_from("<ii", d, 0); body = d[8:8 + ln]
    assert body[0] == 10; n = struct.unpack_from("<H", body, 1)[0]; root, _ = rd(body, 3 + n, 10)
    assert wr(10, root) == body[3 + n:], "round trip mismatch"
    exp = next((e for e in root if e[1] == b"experiments"), None)
    if exp is None: exp = [10, b"experiments", []]; root.append(exp)
    def put(k, val):
        for e in exp[2]:
            if e[1] == k: e[2] = val; return
        exp[2].append([1, k, val])
    put(b"gametest", 1); put(b"experiments_ever_used", 1); put(b"saved_with_toggled_experiments", 1)
    out = body[:3 + n] + wr(10, root)
    open(path, "wb").write(struct.pack("<ii", ver, len(out)) + out)
    print("level.dat: Beta APIs experiment on (%d -> %d bytes)" % (ln, len(out)))
if __name__ == "__main__": main(sys.argv[1])

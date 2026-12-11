#!/usr/bin/env python3
"""Roller coaster 'Leviathan' track: closed centripetal Catmull-Rom spline through control points (x, y, z) -> samples every ~0.5 block, arc length, pitch, curvature, speed profile.
Physics (deterministic, shared with the add-on runtime):  chain lift at LIFT_V while pitch > 12 deg on the lift section; afterwards energy: v^2 = v0^2 + 2 G_EFF (y0 - y) - drag, min speed 2.5, brake zone back into the station.
usage: coaster_path.py [out.json]"""
import json, math, sys

G_EFF = 6.0                      # blocks / s^2 (slower than real gravity so hills feel big but the car stays in render distance)
LIFT_V = 3.2
STATION_V = 4.0
# control points (x, y, z): station on the north side over the main pier heading east, lift hill down the east edge, over the south edge, west side, back along the north side
CP = [
    (-72, 70, 128), (-58, 70, 128), (-44, 70, 128), (-32, 70, 128),                # station (x -70..-46), straight, heading east
    (-24, 71, 131),                                                                 # turn south, chain lift starts
    (-22, 78, 140), (-22, 88, 150), (-22, 98, 159),                                # lift hill (about 38 degrees)
    (-27, 101, 164),                                                                # crest (top turn)
    (-38, 94, 164), (-50, 78, 162),                                                 # first drop along the south edge
    (-58, 75, 161), (-68, 86, 161), (-78, 88, 161),                                 # camelback
    (-90, 74, 161), (-98, 75, 157),                                                 # drop + banked turn at the south-west corner
    (-104, 84, 148), (-105, 92, 141),                                               # hill on the west side
    (-104, 78, 134), (-98, 71, 128),                                                # drop and turn onto the north side
    (-86, 70, 126),
]

def catmull(points, n_per=40):
    """closed centripetal Catmull-Rom"""
    pts = points; N = len(pts); out = []
    for i in range(N):
        p0, p1, p2, p3 = pts[(i - 1) % N], pts[i], pts[(i + 1) % N], pts[(i + 2) % N]
        def d(a, b): return max(1e-3, math.dist(a, b) ** 0.5)
        t0, t1, t2, t3 = 0.0, d(p0, p1), d(p0, p1) + d(p1, p2), d(p0, p1) + d(p1, p2) + d(p2, p3)
        for k in range(n_per):
            t = t1 + (t2 - t1) * k / n_per; r = []
            for c in range(3):
                A1 = (t1 - t) / (t1 - t0) * p0[c] + (t - t0) / (t1 - t0) * p1[c]
                A2 = (t2 - t) / (t2 - t1) * p1[c] + (t - t1) / (t2 - t1) * p2[c]
                A3 = (t3 - t) / (t3 - t2) * p2[c] + (t - t2) / (t3 - t2) * p3[c]
                B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
                B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
                r.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
            out.append(tuple(r))
    return out

def resample(pts, step=0.5):
    out = [pts[0]]; acc = 0.0; n = len(pts)
    seq = pts + [pts[0]]
    for a, b in zip(seq, seq[1:]):
        d = math.dist(a, b)
        while acc + d >= step:
            t = (step - acc) / d; a = tuple(a[i] + (b[i] - a[i]) * t for i in range(3)); out.append(a); d = math.dist(a, b); acc = 0.0
        acc += d
    return out

def build():
    pts = resample(catmull(CP, 60), 0.5)
    n = len(pts); L = n * 0.5
    # smooth the heights a little (kills spline wiggles between control points) with a small moving average
    ys = [p[1] for p in pts]; k = 6
    sm = [sum(ys[(i + j) % n] for j in range(-k, k + 1)) / (2 * k + 1) for i in range(n)]
    pts = [(p[0], sm[i], p[2]) for i, p in enumerate(pts)]
    # pitch / curvature
    info = []
    for i in range(n):
        a, b = pts[(i - 3) % n], pts[(i + 3) % n]
        h = math.hypot(b[0] - a[0], b[2] - a[2]); dy = b[1] - a[1]
        pitch = math.degrees(math.atan2(dy, h)); yaw = math.degrees(math.atan2(-(b[0] - a[0]), b[2] - a[2]))
        c, d = pts[(i - 10) % n], pts[(i + 10) % n]
        v1 = (pts[i][0] - c[0], pts[i][2] - c[2]); v2 = (d[0] - pts[i][0], d[2] - pts[i][2])
        turn = math.atan2(v1[0] * v2[1] - v1[1] * v2[0], v1[0] * v2[0] + v1[1] * v2[1]); rad = 10.0 / max(1e-6, abs(turn))
        info.append((pitch, yaw, rad))
    # section markers: station = first 5% of points where the track is flat at y=70 and x within the station; lift = pitch > 18 deg ascending up to the crest
    ymax = max(p[1] for p in pts); icrest = max(range(n), key=lambda i: pts[i][1])
    ilift0 = icrest
    while ilift0 > 0 and info[ilift0 - 1][0] > 8: ilift0 -= 1                 # walk back to where the climb starts
    # the ride starts at the station stop point (x = -52), runs the whole loop and brakes into the station
    istart = min(range(n), key=lambda i: (pts[i][0] + 54) ** 2 + (pts[i][2] - 128) ** 2 + (0 if info[i][1] < -45 and info[i][1] > -135 else 1e6))
    order = [(istart + i) % n for i in range(n)]
    # speed profile along the loop, in `order`
    pitch_o = [info[i][0] for i in order]; jcrest = max(range(n), key=lambda j: pts[order[j]][1])
    jfirst = next(j for j in range(n) if pitch_o[j] > 15); jl0 = max(0, jfirst - 10)
    v = []; vcur = STATION_V
    for j, i in enumerate(order):
        y = pts[i][1]
        if jl0 <= j <= jcrest: vcur = LIFT_V                                    # chain lift
        elif j > 0:
            y0 = pts[order[j - 1]][1]
            vcur = math.sqrt(max(vcur * vcur + 2 * G_EFF * (y0 - y) - 0.0004 * vcur * vcur, 2.5 * 2.5))
        v.append(vcur)
    # brake: the last 14 blocks slow down to 0.6 b/s; the first 12 blocks accelerate from 0.6 to the station speed
    nb = int(14 / 0.5)
    for j in range(n - nb, n):
        f = (j - (n - nb)) / nb; v[j] = min(v[j], STATION_V * (1 - f) + 0.6 * f) if v[j] > 0.6 else v[j]
    for j in range(0, 24): v[j] = min(v[j], 0.6 + (STATION_V - 0.6) * j / 24)
    # time table
    t = [0.0]
    for j in range(1, n): t.append(t[-1] + 0.5 / (0.5 * (v[j] + v[j - 1])))
    return dict(pts=[pts[i] for i in order], info=[info[i] for i in order], v=v, t=t, L=L, n=n, ilift=(jl0, jcrest), ymax=ymax)

if __name__ == "__main__":
    d = build(); pts = d["pts"]; info = d["info"]
    print(f"track {d['L']:.0f} blocks, {d['n']} samples, ride time {d['t'][-1]:.1f} s, lift samples {d['ilift']}, y range {min(p[1] for p in pts):.1f}..{max(p[1] for p in pts):.1f}")
    print("max pitch up/down: %.1f / %.1f deg" % (max(i[0] for i in info), min(i[0] for i in info)), "| min turn radius: %.1f blocks" % min(i[2] for i in info), "| top speed %.1f b/s" % max(d['v']))
    xs = [p[0] for p in pts]; zs = [p[2] for p in pts]; print("bbox x %.0f..%.0f  z %.0f..%.0f" % (min(xs), max(xs), min(zs), max(zs)))
    for j in range(0, d["n"], 40): print(f"{j * 0.5:6.1f}  ({pts[j][0]:7.1f},{pts[j][1]:6.1f},{pts[j][2]:7.1f})  pitch {info[j][0]:6.1f}  rad {info[j][2]:6.1f}  v {d['v'][j]:5.1f}  t {d['t'][j]:5.1f}")
    if len(sys.argv) > 1: json.dump(d, open(sys.argv[1], "w"))

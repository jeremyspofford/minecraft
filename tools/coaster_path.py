#!/usr/bin/env python3
"""Roller coaster 'Leviathan' track (Pier 63), v2.
The track is designed as PLAN + PROFILE: a closed plan made of straights and circular arcs (clockwise on the map: east along the north side through the station, south up the east edge, west along the
south edge, north up the west edge, back east), and a vertical profile T(u) (height of the RAIL TOP) built from grade lines joined by parabolic vertical curves.  This keeps straights exactly straight,
turn radii and pitches under control, and puts every straight leg on block centres (x/z = k + 0.5) so rails (lateral +-1.0) sit exactly on block columns.
The car entity origin is ORG above the rail top (wheel bottoms are 0.125 below the origin, see cw_coaster_car geometry).
Outputs (build()): samples every `step` (~0.5) blocks of 3D arc length, speed profile (chain lift, gravity with drag, brake run), time table, pitch/yaw/roll, section markers.
`Track` (bottom of this file) is the pose logic that scripts/coaster.js implements too; the clearance checker imports it, so Python and JS share one definition (see coaster_pose_test.js).
usage: coaster_path.py [out.json]"""
import json, math, sys

ORG = 0.22                       # car origin height above the rail top (wheels 0.125 below the origin -> 0.095 hover over the rail)
G_EFF = 2.7                      # blocks / s^2 (smaller than real gravity so the hills feel big and the cars stay in render distance)
LIFT_V = 2.3                     # chain lift speed (blocks/s)
STATION_V = 2.3                  # (unused) speed leaving the station = chain speed
V_MIN, V_MAX = 2.4, 17.0
DRAG = 0.0006
BRAKE_A = 2.6                    # braking deceleration (blocks/s^2) in the final run, stop speed V_STOP
V_STOP = 0.5
SPACING = 3.95                   # car-to-car distance (car is 3.75 long)
NCARS = 5

STOP = (-52.0, 128.5)            # head of the train stops here (platform x -72..-46)
# plan: ("L", length) straight, ("A", radius, +-degrees)  (+ = turn right = clockwise on the map)
PLAN = [("L", 21.5), ("A", 8.0, 90), ("L", 20.0), ("A", 6.0, 90), ("L", 64.0), ("A", 11.0, 90), ("L", 15.0), ("A", 8.0, 90), ("L", 43.5)]
# profile: PVIs (u, T, vertical curve length); T = rail top height; u = plan distance from the stop.  The last straight (to the stop) is flat at y70.
PVI = [(8.0, 70.0, 14.0),        # start of the climb: leaves the station on a ramp that steepens
       (61.0, 108.0, 22.0),      # crest of the lift (rounded top at about y103 over the south-east corner)
       (99.0, 65.5, 22.0),       # bottom of the first drop (rail top about y71: people can walk under the low parts of the track on the deck)
       (121.0, 85.0, 14.0),      # airtime hill (crest about y82)
       (139.0, 68.6, 14.0),      # valley in the south-west corner (about y71)
       (158.0, 81.0, 14.0),      # west hill (over the water, west of the deck), crest about y79
       (180.0, 70.0, 24.0)]      # run-out: flat from the north-west corner into the brake run / station
LIFT_U = (14.0, 57.0)            # chain engaged between these plan distances (while the grade is steep)
BRAKE_U0 = 180.0                 # start of the brake run

def plan_samples(step=0.05):
    x, z = STOP; hx, hz = 1.0, 0.0; u = 0.0; out = [(u, x, z, hx, hz, 0.0)]   # last = signed curvature (+ right)
    for seg in PLAN:
        if seg[0] == "L":
            n = max(1, int(round(seg[1] / step))); d = seg[1] / n
            for _ in range(n):
                x += hx * d; z += hz * d; u += d; out.append((u, x, z, hx, hz, 0.0))
        else:
            R, ang = seg[1], math.radians(seg[2]); sgn = 1 if ang > 0 else -1
            rx, rz = -hz * sgn, hx * sgn                                       # unit vector from the centre... toward the centre: right (+) or left (-) of the heading
            cx, cz = x + rx * R, z + rz * R
            a0 = math.atan2(z - cz, x - cx); n = max(1, int(round(R * abs(ang) / step))); da = ang / n          # + angle = clockwise on the map (x east, z south)
            for k in range(1, n + 1):
                a = a0 + da * k; px, pz = cx + R * math.cos(a), cz + R * math.sin(a)
                # heading = derivative direction
                ha = a + math.pi / 2 * sgn; hx, hz = math.cos(ha), math.sin(ha)
                u += R * abs(da); x, z = px, pz; out.append((u, x, z, hx, hz, sgn / R))
    return out

def profile(Lp):
    """T(u) for u in [0, Lp): grade lines between PVIs joined by parabolic vertical curves, flat 70 at both ends"""
    pv = [(0.0, 70.0, 0.0)] + PVI + [(Lp, 70.0, 0.0)]
    def T(u):
        u = max(0.0, min(Lp, u))
        for j in range(1, len(pv) - 1):                                          # inside a vertical curve?
            uj, tj, Lv = pv[j]
            if Lv > 0 and abs(u - uj) <= Lv / 2:
                g1 = (tj - pv[j - 1][1]) / (uj - pv[j - 1][0]); g2 = (pv[j + 1][1] - tj) / (pv[j + 1][0] - uj)
                s = u - (uj - Lv / 2)                                            # 0..Lv
                return tj - g1 * (Lv / 2) + g1 * s + (g2 - g1) * s * s / (2 * Lv)
        for i in range(len(pv) - 1):                                             # plain grade line
            u0, t0, _ = pv[i]; u1, t1, _ = pv[i + 1]
            if u0 <= u <= u1: return t0 + (t1 - t0) * (u - u0) / (u1 - u0)
        return 70.0
    return T

def build(step=0.5):
    ps = plan_samples(0.05); Lp = ps[-1][0]; T = profile(Lp)
    # closing check
    close = math.hypot(ps[-1][1] - STOP[0], ps[-1][2] - STOP[1])
    pts3 = [(p[1], T(p[0]) + ORG, p[2]) for p in ps]
    # 3D arc length, resample at exactly L/N spacing
    cum = [0.0]
    for a, b in zip(pts3, pts3[1:]): cum.append(cum[-1] + math.dist(a, b))
    L = cum[-1]; N = int(round(L / step)); st = L / N
    out = []; plan_idx = []; j = 0
    for i in range(N):
        d = i * st
        while cum[j + 1] < d: j += 1
        f = (d - cum[j]) / ((cum[j + 1] - cum[j]) or 1)
        a, b = pts3[j], pts3[j + 1]; out.append(tuple(a[k] + (b[k] - a[k]) * f for k in range(3))); plan_idx.append(j + f)
    # plan frame at each sample (heading, curvature, u)
    def lerp(a, b, f): return a + (b - a) * f
    hd, kap, uu, TT = [], [], [], []
    for pi_ in plan_idx:
        j = int(pi_); f = pi_ - j; j2 = min(j + 1, len(ps) - 1)
        hx, hz = lerp(ps[j][3], ps[j2][3], f), lerp(ps[j][4], ps[j2][4], f); l = math.hypot(hx, hz); hd.append((hx / l, hz / l))
        kap.append(ps[j][5]); uu.append(lerp(ps[j][0], ps[j2][0], f)); TT.append(out[len(TT)][1] - ORG)
    n = N
    # pitch (nose down positive) / yaw exactly as coaster.js pose(): chord +-1.2 blocks
    def at(s):
        f = (s % (n * st)) / st; i = int(f) % n; k = (i + 1) % n; u = f - int(f); a, b = out[i], out[k]; return tuple(a[c] + (b[c] - a[c]) * u for c in range(3))
    info = []
    for i in range(n):
        s = i * st; a, b = at(s - 1.2), at(s + 1.2); h = math.hypot(b[0] - a[0], b[2] - a[2]) or 1
        pitch = max(-75.0, min(75.0, math.degrees(math.atan2(-(b[1] - a[1]), h)))); yaw = math.degrees(math.atan2(-(b[0] - a[0]), b[2] - a[2]))
        info.append((pitch, yaw))
    # bank angle (+ = right side down): proportional to the plan curvature, smoothed over ~8 blocks, max 26 degrees
    bank_raw = [max(-26.0, min(26.0, k * 215.0)) for k in kap]; w = int(round(5.0 / st))
    roll = [sum(bank_raw[(i + j) % n] for j in range(-w, w + 1)) / (2 * w + 1) for i in range(n)]
    roll = [sum(roll[(i + j) % n] for j in range(-w // 2, w // 2 + 1)) / (w // 2 * 2 + 1) for i in range(n)]
    # speed profile in `order` (the stop is sample 0)
    jl0 = next(i for i in range(n) if uu[i] >= LIFT_U[0]); jl1 = next(i for i in range(n) if uu[i] >= LIFT_U[1]); jb0 = next(i for i in range(n) if uu[i] >= BRAKE_U0)
    v = []; vcur = V_STOP
    for i in range(n):
        y = out[i][1]
        if i <= jl1:
            vcur = min(LIFT_V, math.sqrt(V_STOP * V_STOP + 2 * 0.5 * i * st))                          # accelerate out of the station straight onto the chain (no jump at the lift)
        else:
            y0 = out[i - 1][1]; vcur = math.sqrt(max(vcur * vcur + 2 * G_EFF * (y0 - y) - DRAG * vcur * vcur * st * 2, V_MIN * V_MIN))
            vcur = min(vcur, V_MAX)
        v.append(vcur)
    for i in range(n):                                                                                     # braking: v <= sqrt(v_stop^2 + 2 a d_remaining) from the brake zone on
        if i >= jb0:
            d_rem = (n - i) * st - 0.0
            v[i] = min(v[i], math.sqrt(V_STOP * V_STOP + 2 * BRAKE_A * d_rem))
    # the head must also not exceed what the lift can feed: smooth forward pass so |dv| per sample is sane (hills: speed may only rise by gravity)
    t = [0.0]
    for i in range(1, n): t.append(t[-1] + st / (0.5 * (v[i] + v[i - 1])))
    t.append(t[-1] + st / (0.5 * (v[-1] + v[0])))                                                          # closing step (back to the stop point)
    return dict(pts=out, info=info, roll=roll, v=v, t=t[:n + 1], L=L, n=n, step=st, plan_u=uu, rail_top=TT, curv=kap, heading=hd,
                sections=dict(lift=(jl0, jl1), brake=(jb0, n), station_u=(Lp - 20.0, 8.0)), close_err=close, plan_len=Lp)

# ------------------------------------------------------------------------------------------------ pose logic shared with scripts/coaster.js
class Track:
    """pose of a car whose origin is at path distance s.  Same maths as coaster.js pose(): chord +-1.2, yaw/pitch from the chord, roll from data (bank, + = right side down)."""
    def __init__(self, data):
        self.pts = data["pts"]; self.N = len(self.pts); self.step = data["step"]; self.L = self.N * self.step; self.roll = data["roll"]
    def _at(self, arr, s, dim):
        f = (s % self.L) / self.step; i = int(math.floor(f)) % self.N; j = (i + 1) % self.N; u = f - math.floor(f)
        if dim == 1: return arr[i] + (arr[j] - arr[i]) * u
        return tuple(arr[i][c] + (arr[j][c] - arr[i][c]) * u for c in range(3))
    def pt(self, s): return self._at(self.pts, s, 3)
    def rollat(self, s): return self._at(self.roll, s, 1)
    def pose(self, s):
        """-> dict(pos, yaw (deg, minecraft), pitch (deg, + = nose down), roll (deg, + = right side down))"""
        p = self.pt(s); a = self.pt(s - 1.2); b = self.pt(s + 1.2)
        dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]; h = math.hypot(dx, dz) or 1.0
        return dict(pos=p, yaw=math.degrees(math.atan2(-dx, dz)), pitch=max(-75.0, min(75.0, math.degrees(math.atan2(-dy, h)))), roll=self.rollat(s))
    def basis(self, s, nopitch=False, noroll=False):
        """world axes of the car at s: pos, right (model +x), up (model +y), forward (model -z).  Roll: + = right side down (the up vector leans to the right)."""
        q = self.pose(s); yaw = math.radians(q["yaw"]); pr = 0.0 if nopitch else math.radians(q["pitch"]); rl = 0.0 if noroll else math.radians(q["roll"])
        hx, hz = -math.sin(yaw), math.cos(yaw)
        F = (hx * math.cos(pr), -math.sin(pr), hz * math.cos(pr)); U = (hx * math.sin(pr), math.cos(pr), hz * math.sin(pr))
        R = (F[1] * U[2] - F[2] * U[1], F[2] * U[0] - F[0] * U[2], F[0] * U[1] - F[1] * U[0])                  # F x U = right
        if rl:
            U2 = tuple(U[i] * math.cos(rl) + R[i] * math.sin(rl) for i in range(3)); R2 = tuple(R[i] * math.cos(rl) - U[i] * math.sin(rl) for i in range(3)); U, R = U2, R2
        return q["pos"], R, U, F

if __name__ == "__main__":
    d = build(); pts = d["pts"]; info = d["info"]; n = d["n"]
    print(f"plan {d['plan_len']:.1f} blocks (closing error {d['close_err']:.3f}), track {d['L']:.1f} blocks, {n} samples, ride time {d['t'][n - 1]:.1f} s")
    print(f"rail top range {min(d['rail_top']):.1f}..{max(d['rail_top']):.1f} | max pitch up/down: {max(-i[0] for i in info):.1f} / {-min(-i[0] for i in info):.1f} deg (pitch>0 = nose down) | top speed {max(d['v']):.1f} b/s")
    pu = max(-i[0] for i in info); pd = max(i[0] for i in info); print(f"max climb {pu:.1f} deg, max dive {pd:.1f} deg, max bank {max(abs(r) for r in d['roll']):.1f} deg, min turn radius {1 / max(abs(k) for k in d['curv']):.1f}")
    xs = [p[0] for p in pts]; zs = [p[2] for p in pts]; print("bbox x %.1f..%.1f  z %.1f..%.1f" % (min(xs), max(xs), min(zs), max(zs)))
    for j in range(0, n, 20): print(f"{j * d['step']:6.1f} u={d['plan_u'][j]:6.1f} ({pts[j][0]:7.1f},{pts[j][1]:6.2f},{pts[j][2]:7.1f}) pitch {info[j][0]:6.1f} roll {d['roll'][j]:5.1f} v {d['v'][j]:5.1f} t {d['t'][j]:5.1f}")
    if len(sys.argv) > 1: json.dump(d, open(sys.argv[1], "w"))

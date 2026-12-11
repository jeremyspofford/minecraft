#!/usr/bin/env python3
"""LAB ONLY: drive a simulated player (testpack) through the Frostfire lab server and read what the game logged.
   from simlib import *;  spawn("Kid", x, y, z);  goto("Kid", x, z);  press("Kid", x, y, z);  logs("FF]")"""
import subprocess, time, re, os, json
LOG = "/var/tmp/mc-lab-ff/console.log"; SES = "fflab"
def _size(): return os.path.getsize(LOG)
def _read(off):
    with open(LOG, "rb") as f: f.seek(off); d = f.read().decode("utf8", "replace")
    d = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", d).replace("\r", "")
    return [re.sub(r"^\[[^\]]*\] (\[Scripting\] )?", "", l) for l in d.split("\n") if l.strip()]
def cmd(c, wait=0.35):
    off = _size(); subprocess.run(["screen", "-S", SES, "-p", "0", "-X", "stuff", c + "\r"]); time.sleep(wait); return _read(off)
MARK = [0]
def mark(): MARK[0] = _size()
def logs(pat="FF\\]", since=None):
    return [l for l in _read(MARK[0] if since is None else since) if re.search(pat, l)]
def where(name):
    for _ in range(8):
        for l in cmd(f"scriptevent fft:where {name}", 0.25):
            m = re.match(rf"\[FFT\] {name} (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) gm=(\w+) hp=(\S+) ground=(\w+)", l)
            if m: return dict(x=float(m.group(1)), y=float(m.group(2)), z=float(m.group(3)), gm=m.group(4), hp=m.group(5), ground=m.group(6) == "true")
    raise RuntimeError("no answer from fft:where")
def spawn(name, x, y, z): cmd("execute positioned -200 200 300 run gametest run fft:sim", 3); return cmd(f"scriptevent fft:spawn {name} {x} {y} {z}", 2)
def press(name, x, y, z): return cmd(f"scriptevent fft:press {name} {x} {y} {z}", 1.0)
def tp(name, x, y, z, yaw=0): cmd(f"scriptevent fft:tp {name} {x} {y} {z} {yaw}", 0.6)
def goto(name, x, z, y=64, speed=1.0, tol=0.7, timeout=12, quiet=False):
    """walk in a straight line; returns the final position dict (key 'ok' tells whether the target was reached)"""
    cmd(f"scriptevent fft:moveto {name} {x} {y} {z} {speed}", 0.2); t0 = time.time(); w = None
    while time.time() - t0 < timeout:
        w = where(name)
        if abs(w["x"] - x) <= tol and abs(w["z"] - z) <= tol: w["ok"] = True; break
        time.sleep(0.15)
    else: w["ok"] = False
    if not quiet: print(f"  goto {x:.1f},{z:.1f} -> {w['x']:.2f} {w['y']:.2f} {w['z']:.2f} {'ok' if w['ok'] else 'NOT REACHED'}")
    return w
def stop(name): cmd(f"scriptevent fft:stop {name}", 0.2)
def layout(): return json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "layout.json")))

# ---- shared helpers for the room tests
def dbg(room, lane="A"): return [l for l in cmd(f"scriptevent ff:{room} {lane}", 0.5) if "[FF] " + room in l][-1]
def begin(name, diff, st, lane="A"):
    """fresh run, placed in the checkpoint before room st+1"""
    F = layout(); cmd(f"scriptevent ff:end {name}", 0.5); sp = F["lanes"][lane]["stations"][0]["spawn"]; tp(name, sp[0], sp[1], sp[2] - 3); cmd(f"scriptevent ff:start {name} {lane} {diff}", 0.8)
    sp = F["lanes"][lane]["stations"][st]["spawn"]; tp(name, *sp[:3]); time.sleep(0.7)
def wait_log(pat, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        l = logs(pat)
        if l: return l
        time.sleep(0.3)
    return []
def track(name, seconds, dt=0.12):
    """sampled positions [(x, y, z, ground)]"""
    out = []; t0 = time.time()
    while time.time() - t0 < seconds: w = where(name); out.append((w["x"], w["y"], w["z"], w["ground"])); time.sleep(dt)
    return out

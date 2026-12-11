#!/usr/bin/env python3
"""LAB-ONLY hammer test (lab hellab): presses each Forgeheart button by setting its pressed bit, reads the piston head cell above the anvil, releases (method of fixes/deep-atlantis/analysis/live_hammer_test.py)"""
import re, subprocess, time
LOG = "/var/tmp/mc-lab-hell/console.log"
def send(c, d=0.4): subprocess.run(["screen", "-S", "hellab", "-X", "stuff", c + "\r"]); time.sleep(d)
def clean(): return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", open(LOG, errors="replace").read()).replace("\r", "")
def probe(x, y, z, b):
    n = len(clean().split("\n")); send(f"testforblock {x} {y} {z} {b}", 0.55); return "Successfully found" in "\n".join(clean().split("\n")[n:])
if __name__ == "__main__":
    send('tickingarea add -40 0 140 0 0 170 lht true', 1); time.sleep(20)
    for name, (ax, ay, az), (bx, by, bz) in (("A", (-25, -27, 153), (-26, -25, 154)), ("B", (-10, -27, 159), (-11, -25, 160))):
        r = {}
        r['anvil'] = probe(ax, ay, az, 'anvil'); r['piston'] = probe(ax, ay + 2, az, 'piston'); r['button'] = probe(bx, by, bz, 'stone_button'); r['head_air_before'] = probe(ax, ay + 1, az, 'air')
        send(f'setblock {bx} {by} {bz} stone_button ["facing_direction"=3,"button_pressed_bit"=true]', 2.0)
        r['head_extended'] = probe(ax, ay + 1, az, 'piston_arm_collision')
        send(f'setblock {bx} {by} {bz} stone_button ["facing_direction"=3,"button_pressed_bit"=false]', 2.0)
        r['head_retracted'] = probe(ax, ay + 1, az, 'air'); r['anvil_after'] = probe(ax, ay, az, 'anvil')
        print('hammer', name, r, flush=True)
    send('tickingarea remove lht', 1)

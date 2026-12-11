#!/usr/bin/env python3
"""Feed console commands (one per line) into a server running inside a screen session.
usage: mc_feed.py <screen-session> <commands-file> [delay-seconds]
Blank lines and lines starting with # are skipped.  Paced so the console is never flooded."""
import subprocess, sys, time

session, path = sys.argv[1], sys.argv[2]
delay = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
cmds = [l.rstrip("\n") for l in open(path) if l.strip() and (not l.lstrip().startswith("#") or l.startswith("#sleep"))]
for i, c in enumerate(cmds, 1):
    if c.startswith("#sleep"):                      # "#sleep N" = pause N seconds (e.g. to let a ticking area load)
        time.sleep(float(c.split()[1])); continue
    if "\\" in c or "^" in c:                       # screen's `stuff` treats these specially; none of our commands should have them
        sys.exit(f"refusing command with special char: {c}")
    subprocess.run(["screen", "-S", session, "-X", "stuff", c + "\r"], check=True)
    time.sleep(delay)
    if i % 100 == 0:
        print(f"  sent {i}/{len(cmds)}", flush=True)
print(f"sent {len(cmds)} commands to '{session}'")

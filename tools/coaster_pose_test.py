#!/usr/bin/env python3
"""Checks that scripts/coaster.js pose() (run in node on the real coaster_data.js) gives the same numbers as coaster_path.Track.pose (which the clearance checker uses).
usage: PYTHONPATH=pylibs python3 coaster_pose_test.py [coaster_data.js]   -> prints the max differences; exit 0 if < 1e-6 (position) / 1e-4 (angles)"""
import sys, os, json, random, subprocess, re, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import coaster_path as CP
dpath = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "claude-chat-bridge-pack/scripts/coaster_data.js")
data = json.loads(open(dpath).read().split("export const COASTER =", 1)[1].rstrip().rstrip(";"))
js = open(os.path.join(HERE, "claude-chat-bridge-pack/scripts/coaster.js")).read()
code = js[js.index("// BEGIN-POSE"):js.index("// END-POSE")]
rnd = random.Random(7); S = [rnd.uniform(-60, 600) for _ in range(400)]
harness = "const C=%s;const N=C.n,STEP=C.step,L=N*STEP;\n%s\nconst S=%s;console.log(JSON.stringify(S.map(s=>{const q=pose(s);return [q.x,q.y,q.z,q.yaw,q.pitch,q.roll];})));" % (json.dumps(data), code, json.dumps(S))
open("/var/tmp/coaster/pose_harness.js", "w").write(harness)
out = json.loads(subprocess.check_output(["node", "/var/tmp/coaster/pose_harness.js"]))
trk = CP.Track(data); dp = da = 0.0
for s, row in zip(S, out):
    q = trk.pose(s); dp = max(dp, max(abs(q["pos"][i] - row[i]) for i in range(3)))
    dy = (q["yaw"] - row[3] + 180) % 360 - 180; da = max(da, abs(dy), abs(q["pitch"] - row[4]), abs(q["roll"] - row[5]))
print("pose JS vs python over %d samples: max position diff %.2e blocks, max angle diff %.2e deg" % (len(S), dp, da))
sys.exit(0 if dp < 1e-6 and da < 1e-4 else 1)

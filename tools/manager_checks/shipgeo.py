import sys, json
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ov, numpy as np
R = json.load(open("/home/jeremy/mc-bedrock/tools/ship_route.json"))
def expand(start, ops, patch=False):
    ops = [dict(o) for o in ops]
    if patch and ops[0].get("n") == 16 and ops[2].get("n") == 224: ops[0]["n"] = 38; ops[2]["n"] = 202
    x, z, o = start; poses = [(x, z, o)]
    D = {"E": (1, 0), "W": (-1, 0), "N": (0, -1), "S": (0, 1)}
    for op in ops:
        if op["op"] == "move":
            dx, dz = D[op["dir"]]
            for i in range(op["n"]): x += dx; z += dz; poses.append((x, z, o))
        else:
            o2 = (o + op["d"]) % 4
            poses.append((x, z, "rot"))      # union of both orientations + the 88 x 88 square
            o = o2; poses.append((x, z, o))
    return poses
def hull(x, z, o):
    if o == "rot": return (x - 44, x + 44, z - 44, z + 44)
    return (x - 44, x + 44, z - 9, z + 9) if o in (0, 2) else (x - 9, x + 9, z - 44, z + 44)

#!/usr/bin/env python3
"""scripts/ship_data.js from ship_meta.json (structure parts + offsets, produced by ship_build.py) and ship_route.json (ports_build.py).  usage: gen_ship_js.py <ship_pack_dir>"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); d = sys.argv[1]
meta = json.load(open(os.path.join(d, "ship_meta.json"))); route = json.load(open(os.path.join(H, "ship_route.json")))
open(os.path.join(H, "claude-chat-bridge-pack", "scripts", "ship_data.js"), "w").write("export const SHIP = " + json.dumps({"meta": meta, "route": route}, separators=(",", ":")) + ";\n")
print("ship_data.js:", os.path.getsize(os.path.join(H, "claude-chat-bridge-pack", "scripts", "ship_data.js")), "bytes")

#!/usr/bin/env python3
"""merge tools/secrets_*.json into the add-on data module scripts/secrets_data.js"""
import glob, json, os
H = os.path.dirname(os.path.abspath(__file__)); allv = []
for f in sorted(glob.glob(os.path.join(H, "secrets_*.json"))): allv += json.load(open(f))
open(os.path.join(H, "claude-chat-bridge-pack", "scripts", "secrets_data.js"), "w").write("export const SECRETS = " + json.dumps(allv) + ";\n")
print(len(allv), "secret doors")

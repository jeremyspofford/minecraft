"""Remove player records from a Bedrock world's database and replace names given on the command line.
usage: scrub.py WORLD_DB "Name One=Same-length replacement" ...   (runs inside the container in publish_world.sh)"""
import sys
from leveldb import LevelDB
db = LevelDB(sys.argv[1])
pairs = [a.split("=", 1) for a in sys.argv[2:]]
for old, new in pairs:
    if len(old) != len(new): sys.exit(f"replacement for {old!r} must be the same length")
gone = renamed = 0
for k, v in list(db.iterate()):
    if k.startswith((b"player", b"~local_player")):
        db.delete(k); gone += 1; continue
    nv = v
    for old, new in pairs: nv = nv.replace(old.encode(), new.encode())
    if nv != v: db.put(k, nv); renamed += 1
left = sum(1 for k, v in db.iterate() for old, _ in pairs if old.encode() in v)
db.close()
print(f"removed {gone} player records, renamed in {renamed} records, {left} left")
sys.exit(1 if left else 0)

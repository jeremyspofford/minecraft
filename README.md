# Minecraft world tools

Python generators, a scripted add-on and audit tools for building large Minecraft Bedrock worlds on a Bedrock Dedicated Server: cities, rail lines, a ship and a coaster, obstacle courses and custom TNT.

This is the working folder of one server. The world, the server binary and the backups are not included, so treat it as a set of tools and examples to adapt, not an install.

## What's here

| Path | What it is |
|---|---|
| `restore.sh` | Start, stop, back up and restore the server; send console commands; report where players are |
| `tools/mcstruct.py` | Writes `.mcstructure` files; the block `"void"` leaves the world untouched |
| `tools/*.py` | Generators for terrain, roads, rail, cities, the harbor and the Underworld |
| `tools/claude-chat-bridge-pack/` | The behavior-pack scripts for trains, the ship, the coaster, lifts and live scans, run with `scriptevent claude:<job>` |
| `tools/frostfire/` | An obstacle course in nine rooms, built for an iPad player |
| `tools/boom/`, `tools/santas-village/boom-packs/` | Boom TNT: 15 self-made TNT kinds, and a layer that puts TNT under the surface |
| `tools/elf/`, `tools/santas-village/` | A Christmas village with characters |
| `tools/live_scan.sh`, `tools/pieces_job.sh`, `tools/apply_fix.sh` | Read-only scans of the live world, a placed-vs-file audit, and small live fixes |
| `tools/README.md` | Every tool, in date order |
| `tools/AGENT_BRIEF.md` | Rules for AI agents working on a live server |
| `WORLD_PLAN.md`, `WORLD_ATLAS.md`, `*_PLAN.md`, `*.png` | What was built and where |

## Setup

- Python 3 with `pip install -r requirements.txt`. The scripts look for the libraries in `tools/pylibs`, so either install them there (`pip install --target tools/pylibs -r requirements.txt`) or drop the `PYTHONPATH` lines.
- Paths in the scripts assume the folder is `~/mc-bedrock` with the server in `server/` and a `screen` session named `mcbedrock`.
- Optional `local.env` next to `restore.sh` (not in git), for example `MC_OPERATOR="YourGamertag"` so `restore.sh tell` messages only you.

## Workflow

Generate pieces, test them on a separate lab server (`tools/lab_up.sh`), back up, place them live with `structure load`, then audit with `tools/pieces_job.sh`. Blocks only respond in loaded chunks, so use ticking areas while placing.

## License

MIT

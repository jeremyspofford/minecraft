The original (pre-redesign, deployed up to fix1) Leviathan coaster build, kept so that tools/coaster_clearance.py --old can reproduce the "before" numbers and tools/coaster_clear.py can compute which old blocks
must be removed from the live world.  boardwalk_build.py + coaster_path.py are the files as they were; they are imported ONLY by those two tools (never by the normal build).

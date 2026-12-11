// Atlantis fauna: a living sea around the underwater city (dolphins, glow squid, turtles, nautiluses, schools of fish).
//   scriptevent claude:fauna status | on | off | respawn | clear
// Every 5 s, for each player within NEAR blocks of the city, the keeper counts the tagged animals (tag "atl_fauna") within LOCAL blocks of that player and tops each species up to its local
// quota (spawns only in open water inside BOX, never inside the domes); animals that wandered out of BOX are teleported back, extras are removed.  Animals far from every player simply stay
// where they are (unloaded chunks), so the sea is dense where someone is looking and nothing is simulated elsewhere.
import { system, world } from "@minecraft/server";
const TAG = "[CLAUDE-FAUNA]";
const BOX = { x1: -118, x2: 92, z1: 180, z2: 226, y1: 31, y2: 57 };      // the bay around Atlantis (water only: spots are checked block by block)
const HOME = { x: -12, z: 203 }, NEAR = 190, LOCAL = 70;
// [type, quota within LOCAL blocks of a player, where: "water" = anywhere in the column, "floor" = on the sea floor]
const SPECIES = [["minecraft:dolphin", 3, "water"], ["minecraft:glow_squid", 6, "water"], ["minecraft:squid", 3, "water"], ["minecraft:turtle", 2, "floor"], ["minecraft:nautilus", 2, "water"],
                 ["minecraft:tropicalfish", 8, "water"], ["minecraft:cod", 4, "water"], ["minecraft:salmon", 4, "water"]];
const NAMES = { "minecraft:dolphin": ["Coral", "Finn", "Pearl", "Marlin", "Nerida", "Triton"] };
let enabled = true, tick = 0; const bad = new Set(), spawned = {};
const dim = () => world.getDimension("overworld");
const rnd = (a, b) => a + Math.floor(Math.random() * (b - a + 1));
const hd = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
const inBox = (l, m = 0) => l.x >= BOX.x1 - m && l.x <= BOX.x2 + m && l.z >= BOX.z1 - m && l.z <= BOX.z2 + m && l.y <= 62;
const isW = (b) => b && b.typeId === "minecraft:water";

function spotNear(c, where) {                                    // a free water spot inside BOX within LOCAL blocks of c (any y), or null
  for (let k = 0; k < 30; k++) {
    const x = Math.round(c.x + rnd(-LOCAL, LOCAL)), z = Math.round(c.z + rnd(-LOCAL, LOCAL));
    if (x < BOX.x1 || x > BOX.x2 || z < BOX.z1 || z > BOX.z2 || Math.hypot(x - c.x, z - c.z) < 12) continue;      // not on top of the player
    try {
      if (where === "floor") {                                   // walk down the column to the first solid block
        for (let y = BOX.y2; y >= BOX.y1 - 4; y--) {
          const b = dim().getBlock({ x, y, z });
          if (!b) break;
          if (!isW(b) && !b.isAir) { const up = dim().getBlock({ x, y: y + 1, z }); if (isW(up) && b.isSolid) return { x: x + 0.5, y: y + 1, z: z + 0.5 }; break; }
        }
      } else {
        const y = rnd(BOX.y1, BOX.y2), b = dim().getBlock({ x, y, z }), b2 = dim().getBlock({ x, y: y + 1, z }), b3 = dim().getBlock({ x, y: y - 1, z });
        if (isW(b) && isW(b2) && isW(b3)) return { x: x + 0.5, y, z: z + 0.5 };
      }
    } catch (e) {}
  }
  return null;
}
function anySpot() {                                             // anywhere in the bay (strays are brought back here)
  for (let k = 0; k < 40; k++) {
    const x = rnd(BOX.x1, BOX.x2), z = rnd(BOX.z1, BOX.z2), y = rnd(BOX.y1, BOX.y2);
    try { if (isW(dim().getBlock({ x, y, z })) && isW(dim().getBlock({ x, y: y + 1, z }))) return { x: x + 0.5, y, z: z + 0.5 }; } catch (e) {}
  }
  return null;
}
function keeper() {
  if (!enabled) return;
  const players = world.getAllPlayers().filter((p) => { try { return p.dimension.id === "minecraft:overworld" && hd(p.location, HOME) < NEAR; } catch (e) { return false; } });
  if (!players.length) return;
  tick++;
  for (const p of players) {
    const pc = p.location;
    for (const [id, quota, where] of SPECIES) {
      if (bad.has(id)) continue;
      let list;
      try { list = dim().getEntities({ type: id, tags: ["atl_fauna"], location: pc, maxDistance: LOCAL }); } catch (e) { continue; }
      for (const e of list) { try { if (!inBox(e.location, 6)) { const s = anySpot(); if (s) e.teleport(s); } } catch (x) {} }          // strays
      for (let n = list.length, made = 0; n < quota && made < 2; n++, made++) {
        const s = spotNear(pc, where); if (!s) break;
        try {
          const e = dim().spawnEntity(id, s); e.addTag("atl_fauna"); spawned[id] = (spawned[id] || 0) + 1;
          if (NAMES[id]) e.nameTag = NAMES[id][rnd(0, NAMES[id].length - 1)];
        } catch (e) { bad.add(id); console.warn(TAG + " cannot spawn " + id + ": " + e); break; }
      }
      for (let k = list.length - 1; k >= Math.ceil(quota * 1.6); k--) { try { list[k].remove(); } catch (e) {} }                 // too many (two keepers' worth after a restart) -> trim
    }
  }
}
system.runInterval(keeper, 100);
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:fauna") return;
  const a = String(ev.message || "").trim().split(/\s+/);
  if (a[0] === "on") { enabled = true; console.warn(TAG + " on"); }
  else if (a[0] === "off") { enabled = false; console.warn(TAG + " off"); }
  else if (a[0] === "clear") { let n = 0; for (const e of dim().getEntities({ tags: ["atl_fauna"] })) { try { e.remove(); n++; } catch (x) {} } console.warn(TAG + " removed " + n); }
  else if (a[0] === "respawn") { tick = 0; keeper(); console.warn(TAG + " keeper pass done"); }
  else {                                                                                                                      // status
    const out = [];
    for (const [id] of SPECIES) { try { out.push(id.replace("minecraft:", "") + "=" + dim().getEntities({ type: id, tags: ["atl_fauna"] }).length); } catch (e) { out.push(id + "=?"); } }
    console.warn(TAG + " " + (enabled ? "on" : "off") + " loaded: " + out.join(" ") + " | spawned so far " + JSON.stringify(spawned) + " | bad ids " + [...bad].join(",") + " | players near " + world.getAllPlayers().filter((p) => hd(p.location, HOME) < NEAR).length);
  }
});
console.warn(TAG + " ready: " + SPECIES.map((s) => s[0].replace("minecraft:", "") + " x" + s[1]).join(", "));

// Secret doors: a hidden stone button opens a wall (air) for a few seconds, then the wall closes again.
//   data: secrets_data.js -> [{id, btn:[x,y,z], box:[x1,y1,z1,x2,y2,z2], closed:"cut_sandstone", seconds}]   (puzzle doors: btns:[[x,y,z],...] + window)
//   A door never closes while somebody stands in the passage (they would be buried in the wall); doors that are open when the server stops are remembered (world property cw_secret_open)
//   and closed again after the restart as soon as their chunks are loaded.
//   scriptevent claude:secret status | open <id> | close <id> | closeall
import { system, world } from "@minecraft/server";
import { SECRETS } from "./secrets_data.js";
const TAG = "[CLAUDE-SECRET]";
const dim = () => world.getDimension("overworld");
const state = new Map();                                        // id -> { open: bool, closeAt: tick }
const fillCmd = (b, blk) => `fill ${b[0]} ${b[1]} ${b[2]} ${b[3]} ${b[4]} ${b[5]} ${blk}`;
function setDoor(s, open) {
  try { dim().runCommand(fillCmd(s.box, open ? "air" : s.closed)); return true; } catch (e) { return false; }
}
const same = (b, l) => b[0] === l.x && b[1] === l.y && b[2] === l.z;
function persist() { try { world.setDynamicProperty("cw_secret_open", JSON.stringify([...state].filter(([, st]) => st.open).map(([id]) => id))); } catch (e) {} }
function occupied(s) {                                          // a player in (or touching) the doorway: x/z of the box +-0.7 block, feet from 1.9 below the lowest block to the top
  const b = s.box;
  for (const p of world.getAllPlayers()) {
    try {
      if (p.dimension.id !== "minecraft:overworld") continue;
      const l = p.location;
      if (l.x > b[0] - 0.7 && l.x < b[3] + 1.7 && l.z > b[2] - 0.7 && l.z < b[5] + 1.7 && l.y > b[1] - 1.9 && l.y < b[4] + 1.0) return true;
    } catch (e) {}
  }
  return false;
}
world.afterEvents.buttonPush.subscribe((ev) => {
  try {
    const l = ev.block.location;
    const s = SECRETS.find((d) => (d.btn && same(d.btn, l)) || (d.btns && d.btns.some((b) => same(b, l))));
    if (!s) return;
    const st = state.get(s.id) || { open: false, closeAt: 0 };
    if (s.btns) {                                                // puzzle door: every button must be pressed within `window` seconds
      const now = system.currentTick; st.pressed = st.pressed || {};
      st.pressed[s.btns.findIndex((b) => same(b, l))] = now;
      for (const k of Object.keys(st.pressed)) if (now - st.pressed[k] > 20 * (s.window || 30)) delete st.pressed[k];
      const n = Object.keys(st.pressed).length;
      state.set(s.id, st);
      try { ev.source.onScreenDisplay.setActionBar("§6Jaguar eye " + n + " of " + s.btns.length + " awakened"); } catch (e) {}
      if (n < s.btns.length) return;
      st.pressed = {};
    }
    if (!st.open && setDoor(s, true)) {
      st.open = true; st.closeAt = system.currentTick + 20 * (s.seconds || 14); state.set(s.id, st); persist();
      try { dim().runCommand(`playsound random.door_open @a ${l.x} ${l.y} ${l.z} 1 0.6`); ev.source.onScreenDisplay.setActionBar("§6A hidden passage grinds open..."); } catch (e) {}
    } else if (st.open) st.closeAt = system.currentTick + 20 * (s.seconds || 14);
  } catch (e) { console.warn(TAG + " button error " + e); }
});
try {
  world.afterEvents.worldLoad.subscribe(() => {                  // doors that were open when the server stopped: close them (retried every 10 s until their chunks are loaded)
    try {
      const v = world.getDynamicProperty("cw_secret_open");
      if (typeof v !== "string") return;
      for (const id of JSON.parse(v)) if (SECRETS.some((s) => s.id === id)) state.set(id, { open: true, closeAt: system.currentTick + 100 });
      if (state.size) console.warn(TAG + " doors open at the last shutdown, closing: " + [...state.keys()].join(","));
    } catch (e) { console.warn(TAG + " load error " + e); }
  });
} catch (e) { console.warn(TAG + " worldLoad hook failed: " + e); }
system.runInterval(() => {
  for (const s of SECRETS) {
    const st = state.get(s.id);
    if (st && st.open && system.currentTick >= st.closeAt) {
      if (occupied(s)) { st.closeAt = system.currentTick + 40; continue; }                      // somebody stands in the passage: stay open a little longer
      if (setDoor(s, false)) { st.open = false; persist(); try { const c = s.btn || s.btns[0]; dim().runCommand(`playsound random.door_close @a ${c[0]} ${c[1]} ${c[2]} 1 0.6`); } catch (e) {} }
      else st.closeAt = system.currentTick + 200;                                               // chunk not loaded (nobody near): try again in 10 s
    }
  }
}, 20);
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:secret") return;
  const a = String(ev.message || "").trim().split(/\s+/);
  if (a[0] === "open" || a[0] === "close") {
    const s = SECRETS.find((d) => d.id === a[1]);
    if (s) { const ok = setDoor(s, a[0] === "open"); if (ok) { const st = state.get(s.id) || { open: false, closeAt: 0 }; st.open = a[0] === "open"; st.closeAt = system.currentTick + 20 * (s.seconds || 14); state.set(s.id, st); persist(); } console.warn(TAG + " " + a[0] + " " + s.id + ": " + ok); }
    else console.warn(TAG + " unknown id");
  }
  else if (a[0] === "closeall") { let n = 0; for (const s of SECRETS) if (setDoor(s, false)) { n++; const st = state.get(s.id); if (st) st.open = false; } persist(); console.warn(TAG + " closed " + n + " of " + SECRETS.length); }
  else console.warn(TAG + " " + SECRETS.length + " doors: " + SECRETS.map((s) => { const st = state.get(s.id); return s.id + ":" + (st?.open ? "open(" + Math.max(0, Math.round((st.closeAt - system.currentTick) / 20)) + "s)" : "closed"); }).join(" "));
});
console.warn(TAG + " ready: " + SECRETS.length + " secret doors");

// Roller coaster "Leviathan" (Pier 63).  A train of NCARS cars (entity cw:coaster_car, 2 seats each) runs a fixed cycle: dwell at the station (board by right-click), chain lift, drops, hills, back to the station.
// The track data (path samples every 0.5 block + the speed profile + the time table, computed by tools/coaster_path.py) is in coaster_data.js, so the cycle needs no saved state: position = f(server clock).
// The cars exist only while a player is within NEAR blocks of the station; they are moved by teleporting them along the path every tick (riders ride along).
//   scriptevent claude:coaster status | force | off | test
import { system, world } from "@minecraft/server";
import { COASTER } from "./coaster_data.js";
const TAG = "[CLAUDE-COASTER]";
const C = COASTER, N = C.pts.length, STEP = 0.5, L = N * STEP, RIDE = C.t[N - 1];
const NCARS = 5, SPACING = 3.4, DWELL = 28, CYCLE = DWELL + RIDE + 1, NEAR = 140;
const CENTER = { x: -62, z: 148 };
let cars = null, force = false, enabled = true, errs = 0;
const dim = () => world.getDimension("overworld");
function nearPlayer() { for (const p of world.getAllPlayers()) { try { if (p.dimension.id !== "minecraft:overworld") continue; if (Math.hypot(p.location.x - CENTER.x, p.location.z - CENTER.z) <= (cars ? NEAR + 30 : NEAR)) return true; } catch (e) {} } return false; }
function tAt(j) { return C.t[Math.max(0, Math.min(N - 1, j))]; }
function headS(tr) {                                           // head distance along the path (blocks) at ride time tr (0..RIDE)
  let lo = 0, hi = N - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (C.t[m] <= tr) lo = m; else hi = m; }
  const f = (tr - C.t[lo]) / ((C.t[hi] - C.t[lo]) || 1); return (lo + f) * STEP;
}
function pt(s) {                                               // [x,y,z] at distance s (closed loop)
  s = ((s % L) + L) % L; const f = s / STEP, i = Math.floor(f) % N, j = (i + 1) % N, u = f - Math.floor(f), a = C.pts[i], b = C.pts[j];
  return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
}
function pose(s) {
  const p = pt(s), a = pt(s - 1.2), b = pt(s + 1.2);
  const yaw = Math.atan2(-(b[0] - a[0]), b[2] - a[2]) * 180 / Math.PI, h = Math.hypot(b[0] - a[0], b[2] - a[2]) || 1;
  const pitch = Math.max(-75, Math.min(75, Math.atan2(-(b[1] - a[1]), h) * 180 / Math.PI));
  return { x: p[0], y: p[1] - 0.05, z: p[2], yaw, pitch };
}
function state(T) {
  const c = ((T % CYCLE) + CYCLE) % CYCLE;
  if (c < DWELL) return { s: 0, riding: false, left: DWELL - c, v: 0 };
  const tr = Math.min(RIDE, c - DWELL); let lo = 0, hi = N - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (C.t[m] <= tr) lo = m; else hi = m; }
  return { s: headS(tr), riding: tr < RIDE, left: 0, v: C.v[lo], h: C.pts[lo][1] };
}
function spawn() {
  const out = [];
  try { for (let k = 0; k < NCARS; k++) { const q = pose(-k * SPACING), e = dim().spawnEntity("cw:coaster_car", { x: q.x, y: q.y, z: q.z }); e.addTag("cw_coaster"); out.push(e); } }
  catch (e) { for (const c of out) { try { c.remove(); } catch (x) {} } return null; }
  return out;
}
function despawn() { if (cars) for (const c of cars) { try { if (c.isValid) c.remove(); } catch (e) {} } cars = null; }
function riders() { let n = 0; if (cars) for (const c of cars) { try { if (c.isValid) n += c.getComponent("rideable")?.getRiders().length ?? 0; } catch (e) {} } return n; }
function tick() {
  if (!enabled) { if (cars) despawn(); return; }
  const near = force || nearPlayer();
  if (!near) { if (cars && riders() === 0) despawn(); return; }
  const T = system.currentTick / 20, st = state(T);
  if (!cars) { cars = spawn(); if (!cars) return; }
  try {
    for (let k = 0; k < NCARS; k++) {
      const e = cars[k]; if (!e || !e.isValid) { despawn(); return; }
      const q = pose(st.s - k * SPACING); e.teleport({ x: q.x, y: q.y, z: q.z }, { rotation: { x: q.pitch, y: q.yaw }, keepVelocity: false });
    }
  } catch (e) { if (errs++ < 5) console.warn(TAG + " tick error " + e); despawn(); }
}
function hud() {
  if (!cars) return;
  const T = system.currentTick / 20, st = state(T);
  for (const p of world.getAllPlayers()) {
    let ent; try { ent = p.getComponent("riding")?.entityRidingOn; } catch (e) { continue; }
    if (!ent || ent.typeId !== "cw:coaster_car") continue;
    if (st.riding) p.onScreenDisplay.setActionBar("§c§lLEVIATHAN§r   " + Math.round(st.v * 3.6) + " km/h   height " + Math.round(st.h) + "   - hold on!");
    else p.onScreenDisplay.setActionBar("§e§lLEVIATHAN§r   the ride starts in §a" + Math.ceil(st.left) + " s§r   (stay seated, sneak to get off)");
  }
}
function cleanup() {
  try { const keep = new Set(); if (cars) for (const c of cars) { try { keep.add(c.id); } catch (e) {} } for (const e of dim().getEntities({ type: "cw:coaster_car" })) if (!keep.has(e.id)) { try { e.remove(); } catch (x) {} } } catch (e) {}
}
system.runInterval(tick, 1); system.runInterval(hud, 10); system.runInterval(cleanup, 200);
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:coaster") return;
  const a = String(ev.message || "").trim().split(/\s+/)[0];
  if (a === "force") { force = true; console.warn(TAG + " forced on"); } else if (a === "off") { force = false; enabled = false; despawn(); console.warn(TAG + " off"); } else if (a === "on") { enabled = true; force = false; console.warn(TAG + " on"); }
  else { const T = system.currentTick / 20, st = state(T); console.warn(TAG + " " + (enabled ? "on" : "off") + " cars=" + (cars ? cars.length : 0) + " riders=" + riders() + " cycle " + CYCLE.toFixed(1) + "s ride " + RIDE.toFixed(1) + "s state s=" + st.s.toFixed(1) + " riding=" + st.riding + " track " + L.toFixed(0) + " blocks"); }
});
console.warn(TAG + " ready: " + N + " samples, ride " + RIDE.toFixed(1) + " s, cycle " + CYCLE.toFixed(1) + " s");

// Cruise ship "MS Atlantis Star".  The ship is built from blocks and sails by block shifting: every STEP_TICKS ticks the add-on loads a precomputed 1-block shift of the whole ship (only the cells that change;
// tools/ship_build.py), and teleports everybody aboard by the same offset, so the decks stay walkable while it moves.  Turns re-render the ship rotated by 90 degrees about its centre (players are rotated too).
// Route: Harbor Cruise Terminal <-> Port Liana (Verdant Isle) <-> Sandport (Sunscar Island), dwell at every port; state is saved in a world dynamic property.
// Boarding: a docked ship waits until a player comes within 220 blocks; the 100 s boarding window then starts (announced, counted down on the action bar and on a sign at the berth).
// Chunks: the chunks around a sailing ship are held by script-API ticking areas (not saved with the world, not counted in the 10 command ticking areas) that follow the ship; they are dropped when it docks.
// A rider who logs out aboard is put back on the ship (at the same deck position) when they log in again within 10 minutes.
//   scriptevent claude:ship status | go | stop | resume | place <harbor|liana|sandport> | speed <ticks per block> | force on|off | forget | boards | cleanareas | fake <x> <z>|off | eta
import { system, world, BlockPermutation } from "@minecraft/server";
import { SHIP } from "./ship_data.js";
const TAG = "[CLAUDE-SHIP]";
const META = SHIP.meta, ROUTE = SHIP.route, BERTH = ROUTE.berths, YW = META.yw;
const PORTS = ["harbor", "liana", "sandport"];
const PORT_NAME = { harbor: "Harbor Cruise Terminal", liana: "Port Liana (Verdant Isle)", sandport: "Sandport (Sunscar Island)" };
const PORT_SHORT = { harbor: "Harbor", liana: "Port Liana", sandport: "Sandport" };
// legs: [from, to, ops] ; the way back reverses the ops
// ROUTE FIX (found by overlaying the ship structure on the finished wharf): the planned route turned the ship at x=-118, where the turned hull (x -162..-74, z 247..265) covers the berth wharf and the gangway (x -149..-144):
// 254 ship blocks inside the wharf columns, and the shift/clear steps would have left holes in the wharf for good.  The turn is moved to x=-96 (hull x -140..-52; 0 overlap, natural deep water, planner rot_ok true);
// the data stays as it is (ship_data.js), only the two distances are adjusted here: E 16 / E 224 -> E 38 / E 202 (same end point).
function fixHarbor(ops) {
  const o = ops.map((q) => ({ ...q }));
  if (o.length > 2 && o[0].op === "move" && o[0].dir === "E" && o[0].n === 16 && o[1].op === "rot" && o[2].op === "move" && o[2].dir === "E" && o[2].n === 224) { o[0].n = 38; o[2].n = 202; }
  return o;
}
const LEGS = [["harbor", "liana", fixHarbor(ROUTE["H->L"])], ["liana", "sandport", ROUTE["L->S"]]];
const DWELL_S = 100, STEP_TICKS_DEFAULT = 4, NEAR_ARM = 220, NEAR_RUN = 400, AREA_R = 72, REJOIN_TICKS = 12000;
// boarding boards (standing signs at the gangway of every berth, text refreshed by the script while a player is within 100 blocks); the sign is created on first use if the block is free air on solid ground
const BOARDS = { harbor: { x: -147, y: 64, z: 250, dir: 4 }, liana: { x: 193, y: 64, z: 386, dir: 0 }, sandport: { x: 334, y: 64, z: 399, dir: 0 } };
const GANG = { harbor: [-144, 256], liana: [190, 382], sandport: [330, 396] };         // gangway centres (tools/ports_build.py): somebody still crossing delays the departure (3 x 10 s at most)
let stepTicks = STEP_TICKS_DEFAULT;
const dim = () => world.getDimension("overworld");
const DIRS = { E: [1, 0], W: [-1, 0], S: [0, 1], N: [0, -1] };
const OPP = { E: "W", W: "E", S: "N", N: "S" };
let S = null;            // { x, z, o, port, mode: "dock"|"sail"|"idle", until, plan:[ops], opi, left, dest, dirn }
let holds = 0, busy = false, paused = false, lastStep = 0, errs = 0, FORCE = false, goOnce = false, armed = false, verified = false, verifyWait = 0, waitSteps = 0, fake = null;
// world-coordinate footprint of the hull for each orientation, relative to the centre cell: [x1, x2) x [z1, z2)   (from the structure parts, so it always matches what ship_build.py made)
const FOOT = [0, 1, 2, 3].map((o) => {
  let x1 = 1e9, x2 = -1e9, z1 = 1e9, z2 = -1e9;
  for (const p of META["ship_full_" + o]) { x1 = Math.min(x1, p.off[0]); x2 = Math.max(x2, p.off[0] + p.size[0]); z1 = Math.min(z1, p.off[2]); z2 = Math.max(z2, p.off[2] + p.size[2]); }
  return { x1, x2, z1, z2 };
});

function save() { try { world.setDynamicProperty("cw_ship", JSON.stringify(S)); } catch (e) {} }
function load() { try { const v = world.getDynamicProperty("cw_ship"); if (v) S = JSON.parse(v); } catch (e) { S = null; } }
function cmd(c) { try { dim().runCommand(c); return true; } catch (e) { if (errs++ < 8) console.warn(TAG + " cmd failed: " + c + " : " + e); return false; } }
function loadParts(name, cx, cz) {                                // every part is a fixed 'new state' of its cells, so loading the parts again after a partial failure is harmless (idempotent)
  const parts = META[name]; if (!parts) { console.warn(TAG + " no structure " + name); return false; }
  let ok = true;
  for (const p of parts) ok = cmd(`structure load cw:${p.name} ${cx + p.off[0]} ${YW + p.off[1]} ${cz + p.off[2]}`) && ok;
  return ok;
}
// who is aboard: inside the hull footprint (exact, +-0.2 block) and above the keel.  A player on the wharf, on the gangway or in the water beside the hull is NOT aboard and is never dragged along.
function onShip(l, cx, cz, o, m = 0.2) {
  const f = FOOT[o];
  return l.x >= cx + f.x1 - m && l.x < cx + f.x2 + m && l.z >= cz + f.z1 - m && l.z < cz + f.z2 + m && l.y >= YW - 0.5 && l.y <= YW + 52;
}
function aboard(cx, cz, o) {
  const out = [];
  for (const p of world.getAllPlayers()) { try { if (p.dimension.id !== "minecraft:overworld") continue; if (onShip(p.location, cx, cz, o)) out.push(p); } catch (e) {} }
  return out;
}
function nearPlayer(cx, cz, r) { for (const p of world.getAllPlayers()) { try { if (p.dimension.id !== "minecraft:overworld") continue; if (Math.hypot(p.location.x - cx, p.location.z - cz) <= r) return true; } catch (e) {} } return false; }
function nearAny(cx, cz, r) { return (fake !== null && Math.hypot(fake[0] - cx, fake[1] - cz) <= r) || nearPlayer(cx, cz, r); }
function say(m, ...centres) {                                    // chat line for the players within 320 blocks of the ship / the port it is heading for (not the whole server)
  for (const p of world.getAllPlayers()) { try { if (p.dimension.id !== "minecraft:overworld") continue; const l = p.location; if (centres.some((c) => Math.hypot(l.x - c[0], l.z - c[1]) <= 320)) p.sendMessage(m); } catch (e) {} }
}
function bar(players, m) { for (const p of players) { try { p.onScreenDisplay.setActionBar(m); } catch (e) {} } }

// ---------------------------------------------------------------------------------- chunks
// Script-API ticking areas (Bedrock keeps them out of the 10-area command budget and does not save them: nothing is left behind by a restart or a crash).  createTickingArea() resolves when the chunks are in.
let cur = null, areaSeq = 0;
const RUN = Date.now().toString(36).slice(-4);
function addArea(cx, cz) {
  const name = "cwship_" + RUN + "_" + (++areaSeq);
  try {
    world.tickingAreaManager.createTickingArea(name, { dimension: dim(), from: { x: cx - AREA_R, y: 0, z: cz - AREA_R }, to: { x: cx + AREA_R - 1, y: 100, z: cz + AREA_R - 1 } })
      .catch((e) => { if (errs++ < 8) console.warn(TAG + " ticking area " + name + " failed: " + e); if (cur && cur.name === name) cur = null; });
    return name;
  } catch (e) { if (errs++ < 8) console.warn(TAG + " ticking area " + name + " failed: " + e); return null; }
}
function dropArea(name, ticks, tries = 0) { system.runTimeout(() => { try { world.tickingAreaManager.removeTickingArea(name); } catch (e) { if (tries < 5) dropArea(name, 40, tries + 1); } }, ticks); }   // (retried: an area that is still being created cannot be removed yet)
function holdArea(cx, cz, ticks) { const n = addArea(cx, cz); if (n) dropArea(n, ticks); }
function ticking(cx, cz) {                                       // keep the chunks around a sailing ship loaded: a box (+-72 blocks) re-made every 16 blocks (the ship is 88 long, its leading end must always be inside); the old one is dropped when the new one is loaded
  if (cur && Math.hypot(cx - cur.cx, cz - cur.cz) < 16) return;
  if (cur && !cur.ready) return;                                 // the previous one is still loading: never more than two areas at a time (budget 300 chunks, one area up to 100)
  const old = cur, mine = { name: "cwship_" + RUN + "_" + (++areaSeq), cx, cz, ready: false };
  try {
    world.tickingAreaManager.createTickingArea(mine.name, { dimension: dim(), from: { x: cx - AREA_R, y: 0, z: cz - AREA_R }, to: { x: cx + AREA_R - 1, y: 100, z: cz + AREA_R - 1 } })
      .then(() => { mine.ready = true; if (old) dropArea(old.name, 10); })
      .catch((e) => { if (errs++ < 8) console.warn(TAG + " ticking area " + mine.name + " failed: " + e); if (cur === mine) cur = old; });
    cur = mine;
  } catch (e) { if (errs++ < 8) console.warn(TAG + " ticking area " + mine.name + " failed: " + e); }
}
function releaseArea(ticks) { if (cur) { dropArea(cur.name, ticks); cur = null; } }
function boxReady(x1, z1, x2, z2) {                              // are all the chunk columns of the box loaded?  (a half-loaded box would half-move the ship)
  const d = dim();
  for (let x = x1; ; x = Math.min(x + 16, x2)) {
    for (let z = z1; ; z = Math.min(z + 16, z2)) {
      let b = null; try { b = d.getBlock({ x, y: YW + 10, z }); } catch (e) { b = null; }
      if (!b) return false;
      if (z >= z2) break;
    }
    if (x >= x2) break;
  }
  return true;
}
function shipReady(cx, cz, o, m) { const f = FOOT[o]; return boxReady(cx + f.x1 - m, cz + f.z1 - m, cx + f.x2 + m - 1, cz + f.z2 + m - 1); }
function* cleanJob() {                                           // the previous add-on version made command ticking areas cwship<N> and never removed the last one: remove those leftovers
  let n = 0;
  for (let i = 1; i <= 600; i++) {
    try { const r = dim().runCommand("tickingarea remove cwship" + i); if (r && r.successCount > 0) n++; } catch (e) {}
    if (i % 25 === 0) yield;
  }
  console.warn(TAG + " legacy ticking areas removed: " + n);
}

// ---------------------------------------------------------------------------------- deck chairs
// The hull jumps a whole block at a time, and teleporting a walking player with it fights the client's own movement (worst on an iPad).  So everybody standing aboard while the ship sails is given a deck chair
// (entity cw:deck_chair) that glides at the ship's average speed, like the train cars do.  Sneak / dismount = get up and walk (then the old block-by-block teleport carries you); tap the chair to sit down again.
const CHAIR = "cw:deck_chair", chairs = new Map();              // player id -> { e, rx, ry, rz, yaw, t }   (rx/rz/yaw = place on the ship, turned back to orientation 0)
let lastShift = 0, chairErr = 0;
const turn = (x, z, o) => { for (let k = ((o % 4) + 4) % 4; k > 0; k--) { const nx = -z; z = x; x = nx; } return [x, z]; };   // k quarter turns clockwise: (x, z) -> (-z, x)
const chairOf = (p) => { try { const e = p.getComponent("riding")?.entityRidingOn; return e && e.typeId === CHAIR ? e : null; } catch (x) { return null; } };
const onDeck = (p) => { try { return !p.isFlying && !!p.dimension.getBlockFromRay({ x: p.location.x, y: p.location.y + 0.2, z: p.location.z }, { x: 0, y: -1, z: 0 }, { maxDistance: 1.5 }); } catch (e) { return false; } };
function glide() {                                             // how far (blocks) the chairs are ahead of the hull on its way to the next shift
  if (!S || S.mode !== "sail" || !S.plan) return [0, 0];
  const op = S.plan[S.opi]; if (!op || op.op !== "move") return [0, 0];
  const f = Math.max(0, Math.min(1, (system.currentTick - lastShift) / stepTicks)), d = DIRS[op.dir]; return [d[0] * f, d[1] * f];
}
function chairPose(c) { const [x, z] = turn(c.rx, c.rz, S.o), g = glide(); let yaw = c.yaw + 90 * S.o; yaw = ((yaw + 180) % 360 + 360) % 360 - 180; return { l: { x: S.x + 0.5 + x + g[0], y: c.ry, z: S.z + 0.5 + z + g[1] }, yaw }; }
function seat(p) {
  if (chairs.has(p.id) || !onDeck(p)) return false;
  try {
    if (p.getComponent("riding")?.entityRidingOn) return false;
    const l = p.location, g = glide(), [rx, rz] = turn(l.x - g[0] - (S.x + 0.5), l.z - g[1] - (S.z + 0.5), -S.o);
    const c = { e: null, rx, ry: l.y, rz, yaw: p.getRotation().y - 90 * S.o, t: system.currentTick, up: false }, q = chairPose(c);
    c.e = dim().spawnEntity(CHAIR, q.l); c.e.teleport(q.l, { rotation: { x: 0, y: q.yaw } });
    chairs.set(p.id, c);
    if (!c.e.getComponent("rideable")?.addRider(p)) c.up = true;
    p.sendMessage("§b[Cruise]§r Enjoy the view from your deck chair. Sneak (or the dismount button) to get up and walk around, tap the chair to sit down again.");
    return true;
  } catch (e) { if (chairErr++ < 5) console.warn(TAG + " chair: " + e); return false; }
}
function dropChair(id) {                                       // take a chair away; whoever sits in it is left standing at that spot
  const c = chairs.get(id); if (!c) return; chairs.delete(id);
  try {
    const sitting = c.e.isValid ? c.e.getComponent("rideable").getRiders().filter((r) => r.typeId === "minecraft:player") : [], q = S ? chairPose(c) : null;
    if (c.e.isValid) c.e.remove();
    if (q) for (const p of sitting) system.run(() => { try { p.teleport({ x: q.l.x, y: q.l.y + 0.1, z: q.l.z }, { keepVelocity: false }); } catch (e) {} });
  } catch (e) { if (chairErr++ < 5) console.warn(TAG + " chair: " + e); }
}
function moveChairs() {
  if (!chairs.size) return;
  if (!S || S.mode !== "sail") { for (const id of [...chairs.keys()]) dropChair(id); return; }
  for (const [id, c] of chairs) {
    try {
      if (!c.e.isValid) { chairs.delete(id); continue; }
      const q = chairPose(c); c.e.teleport(q.l, { rotation: { x: 0, y: q.yaw }, keepVelocity: false });
      const sitting = c.e.getComponent("rideable").getRiders().length > 0;
      if (!sitting && c.sit) {                                   // just got up: the game leaves a dismounting player at seat height, a little INSIDE the deck, and they would sink through the ship -> back on their feet
        const p = world.getAllPlayers().find((x) => x.id === id);
        if (p) { const up = () => { try { const [x, z] = turn(c.rx, c.rz, S.o); if (!chairOf(p)) p.teleport({ x: S.x + 0.5 + x, y: c.ry + 0.1, z: S.z + 0.5 + z }, { keepVelocity: false }); } catch (e) {} }; up(); system.runTimeout(up, 2); }
      }
      c.sit = sitting;
    } catch (e) { if (chairErr++ < 5) console.warn(TAG + " chair: " + e); }
  }
}
function seatEverybody() { if (S && S.mode === "sail") for (const p of aboard(S.x, S.z, S.o)) seat(p); }
function sweepChairs() { try { const keep = new Set([...chairs.values()].map((c) => { try { return c.e.id; } catch (e) { return ""; } })); for (const e of dim().getEntities({ type: CHAIR })) if (!keep.has(e.id)) e.remove(); } catch (e) {} }
system.runInterval(sweepChairs, 200);
try { world.beforeEvents.playerLeave.subscribe((ev) => { const id = ev.player.id; system.run(() => dropChair(id)); }); } catch (e) { console.warn(TAG + " chair leave hook failed: " + e); }

// ---------------------------------------------------------------------------------- moves
let nShift = 0, msShift = 0;
function shift(dir, pl) {                                        // one block in a world direction (ship keeps its orientation).  -> "ok" | "wait" (chunks not loaded) | "fail"
  const [dx, dz] = DIRS[dir];
  if (!shipReady(S.x + dx, S.z + dz, S.o, 3)) return "wait";
  const t0 = Date.now(); const ok = loadParts(`ship_d_${S.o}_${dir}`, S.x, S.z);
  msShift += Date.now() - t0; if (++nShift % 100 === 0) { console.warn(TAG + " avg load time per shift: " + (msShift / 100).toFixed(1) + " ms over 100 shifts"); msShift = 0; }
  if (!ok) return "fail";
  S.x += dx; S.z += dz; lastShift = system.currentTick;
  // (keepVelocity must be false: with true the teleport silently does nothing for a player in 1.26.70, the ship sailed away under its passengers)
  for (const p of pl) { try { const l = p.location; p.teleport({ x: l.x + dx, y: l.y, z: l.z + dz }, { keepVelocity: false }); } catch (e) {} }
  return "ok";
}
function rotate(d, pl) {                                         // +1 clockwise (E->S), -1 counter-clockwise.  -> "ok" | "wait" | "fail"
  const no = (S.o + d + 4) % 4, f = FOOT[S.o], g = FOOT[no];
  if (!boxReady(S.x + Math.min(f.x1, g.x1) - 3, S.z + Math.min(f.z1, g.z1) - 3, S.x + Math.max(f.x2, g.x2) + 2, S.z + Math.max(f.z2, g.z2) + 2)) return "wait";
  const st = pl.map((p) => { try { return { p, l: p.location, r: p.getRotation() }; } catch (e) { return null; } }).filter((q) => q);
  if (!loadParts(`ship_clear_${S.o}`, S.x, S.z)) return "fail";
  if (!loadParts(`ship_full_${no}`, S.x, S.z)) { loadParts(`ship_full_${S.o}`, S.x, S.z); return "fail"; }    // put the old pose back, the step is retried
  S.o = no;
  for (const { p, l, r } of st) {
    try {
      const rx = l.x - (S.x + 0.5), rz = l.z - (S.z + 0.5);
      const nx = d > 0 ? -rz : rz, nz = d > 0 ? rx : -rx;                   // clockwise: (x, z) -> (-z, x)
      p.teleport({ x: S.x + 0.5 + nx, y: l.y, z: S.z + 0.5 + nz }, { rotation: { x: r.x, y: r.y + 90 * d }, keepVelocity: false });
    } catch (e) {}
  }
  return "ok";
}
function place(port) {                                          // (re)render the full ship at a berth
  const b = BERTH[port]; if (!b) return false;
  if (S && S.x !== undefined) loadParts(`ship_clear_${S.o}`, S.x, S.z);
  verified = true; armed = false; releaseArea(20);
  S = { x: b[0], z: b[1], o: b[2], port, mode: "dock", until: world.getAbsoluteTime() + 20 * 8, dest: nextPort(port, 1), dirn: 1 };
  const ok = loadParts(`ship_full_${S.o}`, S.x, S.z); save(); return ok;
}
function nextPort(port, dirn) { const i = PORTS.indexOf(port); const j = i + dirn; return PORTS[j]; }
function legFor(from, to) {                                     // ops from `from` to `to` (adjacent ports on the line harbor - liana - sandport)
  for (const [a, b, ops] of LEGS) {
    if (a === from && b === to) return ops.map((o) => ({ ...o }));
    if (a === to && b === from) return ops.slice().reverse().map((o) => o.op === "move" ? { op: "move", dir: OPP[o.dir], n: o.n } : { op: "rot", d: -o.d });
  }
  return null;
}
function legSecs(a, b) { const ops = legFor(a, b); if (!ops) return 0; let n = 0; for (const o of ops) n += o.n || 1; return n * stepTicks / 20; }
function remainingSteps() { if (!S || !S.plan) return 0; let n = 0; for (let i = S.opi; i < S.plan.length; i++) n += (i === S.opi ? (S.left || 0) : (S.plan[i].n || 1)); return n; }
function etaTo(port) {                                          // seconds until the ship is at `port` (assuming a player stays near: it only leaves a berth then), null if unknown
  if (!S) return null;
  let t = 0, at, dirn = S.dirn;
  if (S.mode === "sail") { t = remainingSteps() * stepTicks / 20; at = S.dest; if (at === port) return t; t += DWELL_S; }
  else if (S.mode === "dock") { if (S.port === port) return 0; t = armed ? Math.max(0, (S.until - world.getAbsoluteTime()) / 20) : DWELL_S; at = S.port; }
  else return null;
  for (let i = 0; i < 6; i++) {
    let d = nextPort(at, dirn); if (!d) { dirn = -dirn; d = nextPort(at, dirn); }
    t += legSecs(at, d); if (d === port) return t; t += DWELL_S; at = d;
  }
  return null;
}
const fmt = (s) => s < 100 ? Math.ceil(s) + " s" : Math.round(s / 60) + " min";
function depart() {
  let dirn = S.dirn; let dest = nextPort(S.port, dirn);
  if (!dest) { dirn = -dirn; dest = nextPort(S.port, dirn); }                // end of the line: turn round
  const ops = legFor(S.port, dest); if (!ops) { console.warn(TAG + " no leg " + S.port + "->" + dest); S.mode = "idle"; save(); return; }
  S.mode = "sail"; S.plan = ops; S.opi = 0; S.left = ops.length ? (ops[0].n || 1) : 0; S.dest = dest; S.dirn = dirn; save();
  armed = false; goOnce = false; waitSteps = 0; holds = 0; lastShift = system.currentTick;
  console.warn(TAG + " departing " + S.port + " -> " + dest + " at " + S.x + "," + S.z + " (" + ops.length + " ops, " + remainingSteps() + " steps)");
  const pl = aboard(S.x, S.z, S.o);
  say(`§b[Cruise]§r The §lMS Atlantis Star§r is leaving ${PORT_NAME[S.port]} for ${PORT_NAME[dest]} (about ${fmt(etaTo(dest) ?? 0)}).`, [S.x, S.z], [BERTH[dest][0], BERTH[dest][1]]);
  bar(pl, "§bAll aboard! Sailing to §a" + PORT_NAME[dest]);
  try { dim().playSound("horn.call.1", { x: S.x, y: YW + 30, z: S.z }, { volume: 8, pitch: 0.6 }); } catch (e) {}
  seatEverybody();
}
function arrive() {
  S.port = S.dest; S.mode = "dock"; S.until = world.getAbsoluteTime() + 20 * DWELL_S; S.plan = null; save();
  armed = nearAny(S.x, S.z, NEAR_ARM); waitSteps = 0; holds = 0;
  console.warn(TAG + " arrived at " + S.port + " " + S.x + "," + S.z + " o=" + S.o + " armed=" + armed);
  releaseArea(200);                                              // a docked ship needs no ticking area (players near it load their own chunks)
  say(`§b[Cruise]§r The §lMS Atlantis Star§r has arrived at ${PORT_NAME[S.port]}. Gangway is open for about ${DWELL_S} s - doors amidships.`, [S.x, S.z]);
}
function onGangway(port) {                                      // somebody within 6 blocks of the gangway who is not aboard (yet)
  const g = GANG[port]; if (!g) return false;
  for (const p of world.getAllPlayers()) { try { if (p.dimension.id !== "minecraft:overworld") continue; const l = p.location; if (Math.hypot(l.x - g[0], l.z - g[1]) <= 6 && !onShip(l, S.x, S.z, S.o)) return true; } catch (e) {} }
  return false;
}
function announceBoarding() {
  const nx = nextPort(S.port, S.dirn) || nextPort(S.port, -S.dirn);
  for (const p of world.getAllPlayers()) {
    try { if (p.dimension.id === "minecraft:overworld" && Math.hypot(p.location.x - S.x, p.location.z - S.z) <= NEAR_ARM) p.sendMessage(`§b[Cruise]§r The §lMS Atlantis Star§r is boarding at ${PORT_NAME[S.port]} - leaves in about ${Math.max(0, Math.ceil((S.until - world.getAbsoluteTime()) / 20))} s for ${PORT_NAME[nx]}. Cross the gangway to the doors amidships.`); } catch (e) {}
  }
}
function stepOnce() {
  if (S.mode === "dock") {
    if (paused) return;
    if (!(goOnce || FORCE || nearAny(S.x, S.z, NEAR_ARM))) { S.until = world.getAbsoluteTime() + 20 * DWELL_S; armed = false; return; }   // nobody around: the ship waits, with a full boarding window in hand for whoever shows up
    if (!armed) { armed = true; holds = 0; S.until = Math.max(S.until, world.getAbsoluteTime() + 20 * DWELL_S); console.warn(TAG + " boarding window open at " + S.port + ", departs in " + Math.max(0, Math.ceil((S.until - world.getAbsoluteTime()) / 20)) + " s"); announceBoarding(); }                                                                     // first player in range: the window is (at least) the full dwell time, announced
    if (!goOnce && S.until - world.getAbsoluteTime() > 0) return;                                                         // (FORCE only replaces the 'player nearby' test, the dwell is kept)
    if (!goOnce && !FORCE && holds < 3 && onGangway(S.port)) { holds++; S.until = world.getAbsoluteTime() + 200; return; }  // somebody is still on the gangway: 10 s more (3 times at most)
    depart(); return;
  }
  if (S.mode !== "sail") return;
  ticking(S.x, S.z);
  if (S.opi >= S.plan.length) { arrive(); return; }
  const op = S.plan[S.opi], pl = aboard(S.x, S.z, S.o).filter((p) => !chairOf(p));
  let r;
  if (op.op === "rot") { r = rotate(op.d, pl); if (r === "ok") { lastShift = system.currentTick; S.opi++; S.left = S.opi < S.plan.length ? (S.plan[S.opi].n || 1) : 0; save(); } }
  else {
    r = shift(op.dir, pl);
    if (r === "ok") { S.left--; if (S.left <= 0) { S.opi++; S.left = S.opi < S.plan.length ? (S.plan[S.opi].n || 1) : 0; } save(); }
  }
  if (r === "ok") waitSteps = 0;
  else {
    waitSteps++;
    if (waitSteps === 25 || waitSteps % 250 === 0) console.warn(TAG + " " + (r === "wait" ? "waiting for chunks" : "step failed") + " at " + S.x + "," + S.z + " o=" + S.o + " (" + waitSteps + " steps)");
    if (r === "wait" && waitSteps % 100 === 0) { if (cur) dropArea(cur.name, 20); cur = null; }                       // the ticking area never came: make a new one
  }
}
const MARK = [22, 38, 0];                                      // local offset (from the centre cell, orientation 0) of the radar-mast lantern: world (x+22, y95, z) for orientation 0
function markerAt(x, z, o) { const m = [[22, 0], [0, 22], [-22, 0], [0, -22]][o]; return { x: x + m[0], y: YW + MARK[1], z: z + m[1] }; }
function isMarker(x, z, o) { try { const p = markerAt(x, z, o), b = dim().getBlock(p); if (!b) return null; return b.typeId === "minecraft:sea_lantern"; } catch (e) { return null; } }
function verifyPose() {                                         // after a restart the saved pose can lag the world by a step or two: look for the mast lantern around the saved position.  true = go on
  const r = isMarker(S.x, S.z, S.o);
  if (r === null) {                                             // chunks not loaded yet
    if (S.mode === "sail") ticking(S.x, S.z);                   // a ship that was mid-voyage holds its own chunks, then it can be checked
    else if (!nearPlayer(S.x, S.z, 100)) return false;          // docked with nobody around: nothing moves, nothing to check
    if (++verifyWait > 200) { console.warn(TAG + " pose check: chunks around " + S.x + "," + S.z + " did not load, carrying on unverified"); verified = true; return true; }
    return false;
  }
  if (r) { verified = true; return true; }
  for (let d = 1; d <= 6; d++) for (const [dx, dz] of [[d, 0], [-d, 0], [0, d], [0, -d]]) { if (isMarker(S.x + dx, S.z + dz, S.o)) { console.warn(TAG + " pose corrected by " + dx + "," + dz); S.x += dx; S.z += dz; save(); verified = true; return true; } }
  console.warn(TAG + " pose check failed at " + S.x + "," + S.z + " o=" + S.o + " (no mast lantern within 6 blocks) - the ship is NOT where the saved state says; run `claude:ship place <port>` to rebuild it at a berth. Carrying on with the saved pose.");
  verified = true; return true;
}
function tick() {
  if (busy || !SHIP) return;
  if (!S) { load(); if (!S) { /* first run: put the ship at the harbor berth */ if (nearAny(BERTH.harbor[0], BERTH.harbor[1], 200) || FORCE) { busy = true; try { place("harbor"); say("§b[Cruise]§r The MS Atlantis Star is in port at the Harbor Cruise Terminal.", [BERTH.harbor[0], BERTH.harbor[1]]); } finally { busy = false; } } return; } }
  if (S.mode !== "sail" && S.mode !== "dock") return;
  if (system.currentTick - lastStep < stepTicks) return;
  lastStep = system.currentTick; busy = true;
  try {
    if (!verified && !verifyPose()) return;
    if (S.mode === "dock" && !FORCE && !goOnce && !nearAny(S.x, S.z, NEAR_RUN)) { armed = false; return; }
    stepOnce();
  } catch (e) { if (errs++ < 8) console.warn(TAG + " tick error " + e); } finally { busy = false; }
}
system.runInterval(() => { tick(); moveChairs(); }, 1);

// ---------------------------------------------------------------------------------- action bar, berth boards, riders that log out aboard
const lastRel = new Map(), boardCache = {};
function rememberRider(p, l) {                                  // position relative to the ship's centre (turned with the ship), kept in the player's own data
  p.setDynamicProperty("cw_ship_rel", JSON.stringify({ o: S.o, x: Math.round((l.x - (S.x + 0.5)) * 10) / 10, y: Math.round(l.y * 10) / 10, z: Math.round((l.z - (S.z + 0.5)) * 10) / 10, t: world.getAbsoluteTime() }));
  lastRel.set(p.id, 1);
}
function forgetRider(p) { if (lastRel.delete(p.id)) p.setDynamicProperty("cw_ship_rel", undefined); }
function restoreRider(p, tries) {                               // a player who logged in with a 'was aboard' note: put them back on the ship, wherever it is now
  try {
    if (!p.isValid) return;
    const v = p.getDynamicProperty("cw_ship_rel"); if (typeof v !== "string") return;
    const clear = () => { try { p.setDynamicProperty("cw_ship_rel", undefined); } catch (e) {} };
    const r = JSON.parse(v);
    if (!S || S.x === undefined || (S.mode !== "sail" && S.mode !== "dock") || world.getAbsoluteTime() - r.t > REJOIN_TICKS) { clear(); return; }
    let rx = r.x, rz = r.z;
    for (let k = (((S.o - r.o) % 4) + 4) % 4; k > 0; k--) { const nx = -rz; rz = rx; rx = nx; }   // the ship may have turned since
    const tx = S.x + 0.5 + rx, tz = S.z + 0.5 + rz, l = p.location;
    if (Math.hypot(l.x - tx, l.z - tz) < 3 && Math.abs(l.y - r.y) < 3) { clear(); return; }      // the ship is where they left it
    if (!boxReady(Math.floor(tx) - 2, Math.floor(tz) - 2, Math.floor(tx) + 2, Math.floor(tz) + 2)) {
      if (tries === 0) holdArea(S.x, S.z, 400);
      if (tries < 40) system.runTimeout(() => restoreRider(p, tries + 1), 10); else clear();
      return;
    }
    p.teleport({ x: tx, y: r.y + 0.1, z: tz }, { keepVelocity: false }); clear();
    p.sendMessage("§b[Cruise]§r Welcome back aboard the §lMS Atlantis Star§r.");
  } catch (e) { if (errs++ < 8) console.warn(TAG + " restore error " + e); }
}
try { world.afterEvents.playerLeave.subscribe((ev) => { lastRel.delete(ev.playerId); }); } catch (e) { console.warn(TAG + " playerLeave hook failed: " + e); }     // (the note stays in the player's data, only the 'seen aboard this session' flag goes)
try {
  world.afterEvents.playerSpawn.subscribe((ev) => {
    try {
      if (ev.initialSpawn) system.runTimeout(() => restoreRider(ev.player, 0), 40);
      else { ev.player.setDynamicProperty("cw_ship_rel", undefined); lastRel.delete(ev.player.id); }      // respawned after dying: not aboard any more
    } catch (e) {}
  });
} catch (e) { console.warn(TAG + " playerSpawn hook failed: " + e); }

function boardLines(port, left) {
  const nm = "Atlantis Star";               // (a sign line holds about 15 characters)
  if (S.mode === "dock" && S.port === port) {
    const nx = nextPort(S.port, S.dirn) || nextPort(S.port, -S.dirn);
    if (armed || FORCE) return [nm, "BOARDING NOW", "Leaves in " + fmt(left), "Next: " + PORT_SHORT[nx]];
    return [nm, "In port", "Leaves ~" + DWELL_S + " s", "after you arrive"];
  }
  const e = etaTo(port), eta = e === null ? "" : "Here in ~" + fmt(e);
  if (S.mode === "sail") return [nm, "Sailing to", PORT_SHORT[S.dest], eta];
  return [nm, "Docked at", PORT_SHORT[S.port] || "?", eta];
}
function writeBoard(port, lines, force) {                       // -> "ok" | "unloaded" | "blocked"
  const b = BOARDS[port], key = lines.join("|");
  if (!force && boardCache[port] === key) return "ok";
  const blk = dim().getBlock({ x: b.x, y: b.y, z: b.z }); if (!blk) return "unloaded";
  if (blk.typeId !== "minecraft:standing_sign") {
    if (!blk.isAir) return "blocked";
    const base = dim().getBlock({ x: b.x, y: b.y - 1, z: b.z }); if (!base || !base.isSolid) return "blocked";
    blk.setPermutation(BlockPermutation.resolve("minecraft:standing_sign", { ground_sign_direction: b.dir }));
  }
  const s = blk.getComponent("minecraft:sign"); if (!s) return "blocked";
  const text = lines.join("\n"); s.setText(text, "Front"); try { s.setText(text, "Back"); } catch (e) {} try { s.setWaxed(true); } catch (e) {}
  boardCache[port] = key; return "ok";
}
function updateBoards(left) {
  for (const port of PORTS) {
    const b = BOARDS[port]; if (!nearPlayer(b.x, b.z, 100)) continue;
    try { writeBoard(port, boardLines(port, left), false); } catch (e) { if (errs++ < 8) console.warn(TAG + " board " + port + ": " + e); }
  }
}
function hud() {
  if (!S || S.x === undefined) return;
  const now = world.getAbsoluteTime(), left = Math.max(0, Math.ceil((S.until - now) / 20));
  const sailing = S.mode === "sail", eta = sailing ? Math.round(remainingSteps() * stepTicks / 20) : 0;
  for (const p of world.getAllPlayers()) {
    try {
      if (p.dimension.id !== "minecraft:overworld") continue;
      const l = p.location, on = onShip(l, S.x, S.z, S.o);
      if (on) rememberRider(p, l); else forgetRider(p);
      if (sailing) { if (on) p.onScreenDisplay.setActionBar("§bMS Atlantis Star§r - sailing to §a" + PORT_NAME[S.dest] + "§r - about " + fmt(eta)); }
      else if (S.mode === "dock" && (armed || FORCE) && (on || Math.hypot(l.x - S.x, l.z - S.z) < 70)) {
        const nx = nextPort(S.port, S.dirn) || nextPort(S.port, -S.dirn);
        p.onScreenDisplay.setActionBar(`§bMS Atlantis Star§r at §a${PORT_NAME[S.port]}§r - ${on ? "departs" : "boarding, departs"} in §e${fmt(left)}§r (next: ${PORT_NAME[nx]})`);
      }
    } catch (e) { if (errs++ < 8) console.warn(TAG + " hud error " + e); }
  }
  seatEverybody();                                              // somebody who landed on deck, or rejoined, while the ship is sailing
  updateBoards(left);
}
system.runInterval(hud, 20);

// ---------------------------------------------------------------------------------- console
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:ship") return;
  const a = String(ev.message || "").trim().split(/\s+/);
  if (a[0] === "place") { for (const id of [...chairs.keys()]) dropChair(id); busy = true; try { console.warn(TAG + " place " + a[1] + ": " + place(a[1])); } finally { busy = false; } }
  else if (a[0] === "go") { if (S && S.mode === "dock") { S.until = 0; goOnce = true; console.warn(TAG + " departing now (this once)"); } }
  else if (a[0] === "stop") { paused = true; console.warn(TAG + " docked ships stay (paused)"); } else if (a[0] === "resume") { paused = false; FORCE = false; goOnce = false; console.warn(TAG + " resumed"); }
  else if (a[0] === "force") { FORCE = a[1] !== "off"; console.warn(TAG + " force " + FORCE); }
  else if (a[0] === "speed") { stepTicks = Math.max(1, Number(a[1]) || STEP_TICKS_DEFAULT); console.warn(TAG + " step every " + stepTicks + " ticks"); }
  else if (a[0] === "forget") { try { world.setDynamicProperty("cw_ship", undefined); } catch (e) {} S = null; armed = false; releaseArea(20); console.warn(TAG + " state cleared"); }
  else if (a[0] === "fake") { fake = a[1] === "off" || a[1] === undefined ? null : [Number(a[1]), Number(a[2])]; console.warn(TAG + " pretend player at " + (fake ? fake.join(",") : "none")); }
  else if (a[0] === "boards") { if (!S) console.warn(TAG + " no ship"); else for (const port of PORTS) { let r; try { r = writeBoard(port, boardLines(port, Math.max(0, Math.ceil((S.until - world.getAbsoluteTime()) / 20))), true); } catch (e) { r = "error " + e; } console.warn(TAG + " board " + port + " (" + BOARDS[port].x + "," + BOARDS[port].y + "," + BOARDS[port].z + "): " + r); } }
  else if (a[0] === "cleanareas") system.runJob(cleanJob());
  else if (a[0] === "eta") { console.warn(TAG + " eta (s): " + PORTS.map((p) => p + "=" + (S ? (etaTo(p) ?? "?") : "?")).join(" ")); }
  else console.warn(TAG + " " + (S ? `ship at ${S.x},${S.z} o=${S.o} mode=${S.mode} port=${S.port} dest=${S.dest} opi=${S.opi}/${S.plan ? S.plan.length : 0} left=${S.left} until=${S.until} now=${world.getAbsoluteTime()} step=${stepTicks}t armed=${armed} verified=${verified} area=${cur ? cur.name : "-"} paused=${paused} force=${FORCE} fake=${fake ? fake.join(",") : "-"} waits=${waitSteps}` : "no ship placed yet") + " aboard=" + (S ? aboard(S.x, S.z, S.o).length : 0) + " chairs=" + chairs.size);
});
// one-time cleanup of the command ticking areas the previous version left behind (flag kept in the world)
system.runTimeout(() => { try { if (!world.getDynamicProperty("cw_ship_legacy_areas")) { world.setDynamicProperty("cw_ship_legacy_areas", true); system.runJob(cleanJob()); } } catch (e) {} }, 200);
console.warn(TAG + " ready (ports: " + PORTS.join(", ") + ")");

// Passenger trains. Every service (a shuttle between two stations on one rail line) runs on a fixed timetable computed from the server clock, so it needs no saved state.
// The cars (entity cw:train_car, 2 per train) only exist while a player is within NEAR blocks of the train; they are moved by teleporting them along the rail path every tick.
// Players board with a right-click on a car (rideable), get off with sneak. The action bar shows the line, the next stop and the speed.
// Safety nets: auto-seating (walk into a standing train / lift cabin and you are seated; sneak to stay out), slow falling for 45 s when somebody leaves a train high above the ground (or logs in up there),
// bystanders on the Atlantis shaft deck are moved to the landing before the deck is taken away.   Entity cleanup: stray cars are removed 3 s after start and every 10 s.
// Car tilt: the car model does not follow the entity pitch by itself, so the slope angle is sent to the client as the entity property cw:pitch (client_sync, nose down +) and applied by the client animation of the
// resource pack cw_trains_RP >= 1.0.5 (animations/cw_train_car.animation.json, bone cw_pitch) - the same mechanism as the coaster car; the entity itself is only rotated in yaw. The Grand Tour deck is built to clear BOTH the tilted and a level car.
//   scriptevent claude:train status | cars | diag | tilt | pitchsign <1|-1> | autoboard on|off | force <idx>|off | clear | test x y z | phase <idx> [sec] | ridetest <idx>|stop   (pitchsign: if a client shows the cars tilting the wrong way; kept in the world dynamic property cw_train_sign)
import { system, world } from "@minecraft/server";
import { TRAINS } from "./trains_data.js";

const TAG = "[CLAUDE-TRAIN]";
const ACC = 3.0, VMAX = 17.0, PERIOD = 100, DWELL_A = 22, NEAR = 120, FAR = 150;
const CARS = TRAINS.train.cars, PITCH = TRAINS.train.car_len + TRAINS.train.gap, CAR_HALF = TRAINS.train.car_len / 2;
// timetable offsets (s): the four Metro Central services take turns in the station (22 s each in a 100 s cycle), the others are spread out
const PHASE = { "West line": 0, "North line": 25, "East line": 50, "South line": 75, "Harbor line": 10, "Sky line": 35, "Fair line": 60, "Atlantis Lift": 5 };

function profile(D, acc, vmax) {                              // trapezoid velocity profile for a leg of length D: { ta, tc, ttr }
  const dAcc = (vmax * vmax) / (2 * acc);
  if (D >= 2 * dAcc) { const ta = vmax / acc, tc = (D - 2 * dAcc) / vmax; return { ta, tc, ttr: 2 * ta + tc }; }
  const ta = Math.sqrt(Math.max(D, 0.01) / acc); return { ta, tc: 0, ttr: 2 * ta };
}
function trav(p, acc, D, tt) {                                // distance covered tt seconds after leaving a stop (0 .. D)
  const { ta, tc } = p, vpk = acc * ta;
  if (tt <= 0) return 0;
  if (tt < ta) return 0.5 * acc * tt * tt;
  if (tt < ta + tc) return 0.5 * acc * ta * ta + vpk * (tt - ta);
  if (tt < 2 * ta + tc) { const r = 2 * ta + tc - tt; return D - 0.5 * acc * r * r; }
  return D;
}
function speedAt(p, acc, tt) {
  const { ta, tc } = p, vpk = acc * ta;
  if (tt <= 0 || tt >= 2 * ta + tc) return 0;
  if (tt < ta) return acc * tt;
  if (tt < ta + tc) return vpk;
  return acc * (2 * ta + tc - tt);
}
const SV = TRAINS.services.map((s, idx) => {
  const cum = [0];
  for (let i = 1; i < s.pts.length; i++) cum.push(cum[i - 1] + Math.hypot(s.pts[i][0] - s.pts[i - 1][0], s.pts[i][1] - s.pts[i - 1][1], s.pts[i][2] - s.pts[i - 1][2]));
  const acc = s.acc ?? ACC, vmax = s.vmax ?? VMAX;
  const stops = s.stops ?? [{ name: s.stopA, s: s.sA }, { name: s.stopB, s: s.sB }], n = stops.length;
  const dA = s.dwellA ?? DWELL_A, dMid = s.dwellMid ?? 12;
  const legs = []; for (let i = 0; i < n - 1; i++) { const D = stops[i + 1].s - stops[i].s; legs.push({ D, p: profile(D, acc, vmax) }); }
  let dB = s.dwellB ?? 20;
  if (n === 2) dB = Math.max(10, (s.period ?? PERIOD) - 2 * legs[0].p.ttr - dA);          // two-stop shuttles keep their fixed period
  const segs = []; let t = 0;
  const dwell = (i, dir, dur) => { segs.push({ k: "dwell", i, dir, t0: t, t1: t + dur }); t += dur; };
  const move = (i, j, dir, leg) => { segs.push({ k: "move", i, j, dir, leg, t0: t, t1: t + leg.p.ttr }); t += leg.p.ttr; };
  for (let i = 0; i < n; i++) { dwell(i, i === 0 ? -1 : 1, i === 0 ? dA : (i === n - 1 ? dB : dMid)); if (i < n - 1) move(i, i + 1, 1, legs[i]); }
  for (let i = n - 1; i >= 1; i--) { move(i, i - 1, -1, legs[i - 1]); if (i - 1 >= 1) dwell(i - 1, -1, dMid); }
  const man = s.manual ? { mode: "idle", s: stops[0].s, last: -1, idleSince: 0, t0: 0, from: 0, to: 0, dir: 1, target: 0, leg: null } : null;
  return { idx, s, cum, stops, n, segs, period: t, dA, dB, acc, vmax, man, phase: s.phase ?? PHASE[s.name] ?? 0, cars: null, nextSpawn: 0, spawnFails: 0, spawns: 0, entity: s.entity ?? "cw:train_car", ncars: s.cars ?? CARS, fixedYaw: !!s.fixedYaw };
});
// ---- manual lifts: buttons call / send the cabin (no timetable).  s.buttons = [{x,y,z,kind:"call"|"send",stop}]
function manualState(sv, t) {
  const m = sv.man, st = sv.stops;
  if (m.mode === "move") {
    const u = t - m.t0;
    if (u >= m.leg.p.ttr) { m.mode = "idle"; m.s = m.to; m.idleSince = t; m.last = m.dir; }
    else { const d = trav(m.leg.p, sv.acc, m.leg.D, u); return { s: m.from + m.dir * d, dir: m.dir, at: null, next: st[m.target].name, v: speedAt(m.leg.p, sv.acc, u), left: 0 }; }
  }
  const at = st.findIndex((q) => Math.abs(q.s - m.s) < 0.5);
  return { s: m.s, dir: m.last, at: at >= 0 ? st[at].name : null, next: at === 0 ? st[1].name : st[0].name, v: 0, left: 0 };
}
function sendLift(sv, target) {
  const m = sv.man, st = sv.stops, t = system.currentTick / 20;
  manualState(sv, t);
  if (m.mode === "move") return false;
  const from = m.s, to = st[target].s;
  if (Math.abs(from - to) < 0.5) return false;
  const D = Math.abs(to - from);
  m.mode = "move"; m.t0 = t; m.from = from; m.to = to; m.dir = to > from ? 1 : -1; m.target = target; m.leg = { D, p: profile(D, sv.acc, sv.vmax) };
  sv.man.boardT = undefined;
  if (sv.cars) seatBystanders(sv, 1.5);
  return true;
}
world.afterEvents.buttonPush.subscribe((ev) => {
  try {
    const l = ev.block.location;
    for (const sv of SV) {
      if (!sv.man || !sv.s.buttons) continue;
      const bt = sv.s.buttons.find((b) => b.x === l.x && b.y === l.y && b.z === l.z);
      if (!bt) continue;
      const st = manualState(sv, system.currentTick / 20), here = st.at === sv.stops[bt.stop].name, p = ev.source;
      const say = (m) => { try { p.onScreenDisplay.setActionBar(m); } catch (e) {} };
      if (st.next === undefined) return;
      if (sv.man.mode === "move") { say("§eThe lift is moving..."); return; }
      if (bt.kind === "call") { if (here) say("§aThe lift is here."); else { sendLift(sv, bt.stop); say("§aLift called."); } }
      else { if (here) { sendLift(sv, bt.stop === 0 ? 1 : 0); say("§aGoing " + (bt.stop === 0 ? "down" : "up") + "..."); } else say("§eCall the lift first (warped button)."); }
      return;
    }
  } catch (e) {}
});
// state of a service at server time t (seconds): s = path distance of the train centre, dir = +1 moving/arrived toward higher s, at = stop name when standing, next = the stop it heads for
function stateAt(sv, t) {
  if (sv.man) return manualState(sv, t);
  const tau = ((t - sv.phase) % sv.period + sv.period) % sv.period;
  let sg = sv.segs[sv.segs.length - 1];
  for (const q of sv.segs) if (tau < q.t1) { sg = q; break; }
  const st = sv.stops;
  if (sg.k === "dwell") {
    const nx = sg.i === sv.n - 1 ? st[sv.n - 2] : (sg.i === 0 ? st[1] : (sg.dir > 0 ? st[sg.i + 1] : st[sg.i - 1]));
    return { s: st[sg.i].s, dir: sg.dir, at: st[sg.i].name, next: nx.name, v: 0, left: sg.t1 - tau };
  }
  const u = tau - sg.t0, D = sg.leg.D, a = sv.acc;
  const d = trav(sg.leg.p, a, D, u);
  return { s: sg.dir > 0 ? st[sg.i].s + d : st[sg.i].s - d, dir: sg.dir, at: null, next: st[sg.j].name, v: speedAt(sg.leg.p, a, u), left: 0 };
}
function posAt(sv, d) {                                       // [x, y, z] at path distance d (extrapolated along the end tangents beyond the path)
  const P = sv.s.pts, n = P.length, cum = sv.cum;
  if (d <= 0) { const k = Math.min(4, n - 1), dx = P[0][0] - P[k][0], dy = P[0][1] - P[k][1], dz = P[0][2] - P[k][2], l = Math.hypot(dx, dy, dz) || 1; return [P[0][0] + dx / l * -d, P[0][1] + dy / l * -d, P[0][2] + dz / l * -d]; }
  if (d >= cum[n - 1]) { const k = Math.max(0, n - 5), dx = P[n - 1][0] - P[k][0], dy = P[n - 1][1] - P[k][1], dz = P[n - 1][2] - P[k][2], l = Math.hypot(dx, dy, dz) || 1, e = d - cum[n - 1]; return [P[n - 1][0] + dx / l * e, P[n - 1][1] + dy / l * e, P[n - 1][2] + dz / l * e]; }
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (cum[m] <= d) lo = m; else hi = m; }
  const f = (d - cum[lo]) / ((cum[hi] - cum[lo]) || 1);
  return [P[lo][0] + (P[hi][0] - P[lo][0]) * f, P[lo][1] + (P[hi][1] - P[lo][1]) * f, P[lo][2] + (P[hi][2] - P[lo][2]) * f];
}
function carPose(sv, st, k) {
  const d = st.s + (k - (sv.ncars - 1) / 2) * PITCH, a = posAt(sv, d - 3), b = posAt(sv, d + 3), p = posAt(sv, d);
  let yaw = sv.fixedYaw ? 0 : Math.atan2(-(b[0] - a[0]), b[2] - a[2]) * 180 / Math.PI;
  if (st.dir < 0 && !sv.fixedYaw) yaw += 180;
  if (yaw > 180) yaw -= 360;
  let pitch = 0;                                                  // nose down when descending (positive), measured along the direction of travel
  if (!sv.fixedYaw) { const dy = st.dir > 0 ? b[1] - a[1] : a[1] - b[1], h = Math.hypot(b[0] - a[0], b[2] - a[2]) || 1; pitch = Math.max(-25, Math.min(25, Math.atan2(-dy, h) * 180 / Math.PI)); }
  return { x: p[0], y: p[1], z: p[2], yaw, pitch };
}

const dim = () => world.getDimension("overworld");
let tiltSign = 1, tiltSets = 0, tiltErrs = 0;
try { const sv = world.getDynamicProperty("cw_train_sign"); if (sv === 1 || sv === -1) tiltSign = sv; } catch (e) {}
const lastTilt = new WeakMap(), prevTilt = new WeakMap();      // car entity -> last pitch value sent / the one before (a script-side setProperty is visible to getProperty one tick later)
function setTilt(e, pitch) {                                  // property cw:pitch only exists on cw:train_car; set once per change (>= 0.1 degree); never throws
  try {
    const v = pitch * tiltSign, lp = lastTilt.get(e);
    if (lp !== undefined && Math.abs(v - lp) < 0.1) return;
    e.setProperty("cw:pitch", v); if (lp !== undefined) prevTilt.set(e, lp); lastTilt.set(e, v); tiltSets++;
  } catch (err) { if (tiltErrs++ < 5) console.warn(TAG + " tilt (setProperty cw:pitch) failed: " + err); }
}
function nearPlayer(pos, r) { for (const p of world.getAllPlayers()) { if (p.dimension.id !== "minecraft:overworld") continue; const q = p.location; if (Math.hypot(q.x - pos[0], q.z - pos[2]) <= r) return true; } return false; }

function spawnCars(sv, st) {
  const cars = [];
  try {
    for (let k = 0; k < sv.ncars; k++) {
      const c = carPose(sv, st, k), e = dim().spawnEntity(sv.entity, { x: c.x, y: c.y, z: c.z });
      e.addTag("cw_train"); e.addTag("cw_svc_" + sv.idx); cars.push(e);
      if (sv.entity === "cw:train_car") setTilt(e, c.pitch);
    }
  } catch (e) { sv.lastErr = "car " + cars.length + ": " + e; for (const c of cars) { try { c.remove(); } catch (x) {} } return null; }
  return cars;
}
function despawn(sv) {
  if (!sv.cars) return;
  for (const c of sv.cars) { try { if (c.isValid) c.remove(); } catch (e) {} }
  sv.cars = null;
}
function ridersOf(sv) {
  let n = 0;
  if (!sv.cars) return 0;
  for (const c of sv.cars) { try { if (c.isValid) n += c.getComponent("rideable")?.getRiders().length ?? 0; } catch (e) {} }
  return n;
}

const FORCE = new Set();                                      // services kept materialized even without a player nearby (console testing)
let tickErr = 0, hudErr = 0, AUTOBOARD = true;
const LIFT_WAIT = 10;                                         // seconds a cabin waits after the first rider sat down
const RIDE = new Map(), NOBOARD = new Map();                  // player id -> last service ridden / tick until which auto-seating is off for them (they just got off)
const LANDING = { "Atlantis Lift": [-8.5, 65.0, 171.5] };     // where a bystander is put when the shaft deck at the top is taken away (causeway end north of the shaft; scan x-12..-4 z170..180: solid at y64)
function ridingCar(p) { try { const e = p.getComponent("riding")?.entityRidingOn; if (e && (e.typeId === "cw:train_car" || e.typeId === "cw:lift_cab")) return e; } catch (x) {} return null; }
function solidBelow(p, d) { try { return !!p.dimension.getBlockFromRay(p.location, { x: 0, y: -1, z: 0 }, { maxDistance: d, includeLiquidBlocks: true }); } catch (e) { return true; } }
function seatBystanders(sv, half) {                           // people standing inside the cabin footprint who did not right-click it: seat them, or the cabin leaves without them (and the deck drops away under them)
  try {
    const cab = sv.cars && sv.cars[0]; if (!cab || !cab.isValid) return;
    const rd = cab.getComponent("rideable"); if (!rd) return;
    const c = cab.location;
    for (const p of world.getAllPlayers()) {
      try {
        const l = p.location;
        if (p.dimension.id !== "minecraft:overworld" || Math.abs(l.x - c.x) > half || Math.abs(l.z - c.z) > half || l.y < c.y - 0.6 || l.y > c.y + 3.5 || ridingCar(p)) continue;
        rd.addRider(p);
      } catch (e) {}
    }
  } catch (e) {}
}
function rescueDeck(sv) {                                     // the shaft deck at the top is about to vanish (the cabin passes through it): whoever stands on it and is not riding would fall down the shaft -> landing
  const d = sv.s.deck, lz = LANDING[sv.s.name]; if (!d || !lz) return;
  for (const p of world.getAllPlayers()) {
    try {
      const l = p.location;
      if (p.dimension.id !== "minecraft:overworld" || l.x < d[0] - 0.3 || l.x > d[1] + 1.3 || l.z < d[3] - 0.3 || l.z > d[4] + 1.3 || l.y < d[2] + 0.5 || l.y > d[2] + 6 || ridingCar(p)) continue;
      p.teleport({ x: lz[0], y: lz[1], z: lz[2] }, { keepVelocity: false });
      p.onScreenDisplay.setActionBar("§eThe lift is moving - please wait on the landing");
    } catch (e) {}
  }
}
function tickOne(sv, t) {
  const st = stateAt(sv, t), mid = posAt(sv, st.s);
  if (sv.man && sv.man.mode === "idle" && st.at && sv.cars) {      // riders aboard: leaves by itself 10 s after the FIRST one sat down (so a second player has time to board), or when somebody presses the send button
    if (ridersOf(sv) > 0) { if (sv.man.boardT === undefined) sv.man.boardT = t; else if (t - sv.man.boardT >= LIFT_WAIT) { sv.man.boardT = undefined; sendLift(sv, st.at === sv.stops[0].name ? 1 : 0); } }
    else sv.man.boardT = undefined;
  }
  const near = FORCE.has(sv.idx) || nearPlayer(mid, sv.cars ? FAR : NEAR);
  if (near && sv.s.deck) {                                    // lift deck: solid at the top stop, removed while the cabin passes through y56..64
    const want = !(mid[1] > 56 && mid[1] < 64.0);
    if (sv.deckState !== want) { if (!want) rescueDeck(sv); try { const d = sv.s.deck; dim().runCommand("fill " + d[0] + " " + d[2] + " " + d[3] + " " + d[1] + " " + d[2] + " " + d[4] + (want ? " smooth_quartz" : " air")); sv.deckState = want; } catch (e) {} }
  }
  if (!near) { if (sv.cars && ridersOf(sv) === 0) despawn(sv); return; }
  if (!sv.cars) {                                             // spawning needs a ticking chunk (within ~64 blocks of a player): until then every attempt throws, so try twice a second only
    if (system.currentTick < sv.nextSpawn) return;
    sv.cars = spawnCars(sv, st);
    if (!sv.cars) { sv.nextSpawn = system.currentTick + 10; sv.spawnFails++; return; }
    sv.spawns++;
  }
  try {
    for (let k = 0; k < sv.ncars; k++) {
      const e = sv.cars[k];
      if (!e || !e.isValid) { despawn(sv); break; }
      const c = carPose(sv, st, k);
      e.teleport({ x: c.x, y: c.y, z: c.z }, { rotation: { x: 0, y: c.yaw }, keepVelocity: false });      // yaw only: the slope angle goes to the client as cw:pitch (see setTilt)
      if (sv.entity === "cw:train_car") setTilt(e, c.pitch);
    }
  } catch (e) { if (tickErr++ < 5) console.warn(TAG + " tick error " + sv.s.name + ": " + e); despawn(sv); }
}
function tick() {
  const t = system.currentTick / 20;
  for (const sv of SV) { try { tickOne(sv, t); } catch (e) { if (tickErr++ < 5) console.warn(TAG + " tick error (" + sv.s.name + "): " + e); } }
}
function onDismount(p, r) {                                   // left a train / lift: if that was high above the ground (sneak mid-line on the elevated Grand Tour, the car vanished) -> slow falling instead of a fall
  const sv = SV[r.sv]; if (!sv || sv.man || solidBelow(p, 6)) return;
  p.addEffect("slow_falling", 20 * 45, { amplifier: 0, showParticles: false });
  p.onScreenDisplay.setActionBar("§eSlow falling for 45 s - drift down to the ground");
}
function autoBoard(t) {                                       // a train standing at a platform: walk into it (stand inside the car) and you are seated; sneaking, or having just got off, keeps you out
  if (!AUTOBOARD) return;
  const now = system.currentTick;
  for (const sv of SV) {
    if (sv.man || !sv.cars) continue;
    const st = stateAt(sv, t); if (!st.at || st.left < 4) continue;
    for (let k = 0; k < sv.ncars; k++) {
      try {
        const car = sv.cars[k]; if (!car || !car.isValid) continue;
        const rd = car.getComponent("rideable"); if (!rd) continue;
        const c = car.location, yaw = car.getRotation().y * Math.PI / 180, fx = -Math.sin(yaw), fz = Math.cos(yaw);
        for (const p of world.getAllPlayers()) {
          try {
            if (p.dimension.id !== "minecraft:overworld" || p.isSneaking || (NOBOARD.get(p.id) ?? 0) > now) continue;
            const l = p.location, dx = l.x - c.x, dz = l.z - c.z;
            if (l.y < c.y - 0.7 || l.y > c.y + 1.2 || Math.abs(dx * fx + dz * fz) > CAR_HALF || Math.abs(-dx * fz + dz * fx) > 1.25 || ridingCar(p)) continue;
            rd.addRider(p);
          } catch (e) {}
        }
      } catch (e) {}
    }
  }
}
const HINT = SV.map(() => new Map());
function untilAt(sv, name, t) { for (let u = 0; u <= sv.period; u += 1) if (stateAt(sv, t + u).at === name) return u; return null; }
function platformHint(p, t) {                                 // waiting near an empty platform: say which train comes and when (one train per line, so a platform is empty most of the time)
  const l = p.location; let best = null;
  if (p.dimension.id !== "minecraft:overworld") return;
  for (const sv of SV) {
    if (sv.man) continue;
    for (const st of sv.stops) { const q = posAt(sv, st.s), d = Math.hypot(q[0] - l.x, q[2] - l.z); if (d < 16 && Math.abs(q[1] - l.y) < 6 && (!best || d < best.d - 4)) best = { sv, st, d }; }
  }
  if (!best) return;
  const { sv, st } = best, now = stateAt(sv, t);
  if (now.at === st.name) { p.onScreenDisplay.setActionBar("§e" + sv.s.name + "§r to §a" + now.next + "§r is here: walk in or tap a car, leaves in " + Math.ceil(now.left) + " s"); return; }
  const m = HINT[sv.idx]; let eta = m.get(st.name); if (!eta || eta < t) { const u = untilAt(sv, st.name, t); if (u === null) return; eta = t + u; m.set(st.name, eta); }
  const w = Math.max(1, Math.ceil(eta - t)); p.onScreenDisplay.setActionBar("§e" + sv.s.name + "§r: next train at §a" + st.name + "§r in " + (w < 100 ? w + " s" : Math.round(w / 60) + " min"));
}
function hud() {
  const t = system.currentTick / 20, now = system.currentTick;
  for (const p of world.getAllPlayers()) {
    try {
      const ent = ridingCar(p);
      if (!ent) { const r = RIDE.get(p.id); if (r) { RIDE.delete(p.id); NOBOARD.set(p.id, now + 300); onDismount(p, r); } platformHint(p, t); continue; }
      const tag = ent.getTags().find((x) => x.startsWith("cw_svc_")); if (!tag) continue;
      const sv = SV[Number(tag.slice(7))]; if (!sv) continue;
      RIDE.set(p.id, { sv: sv.idx, t: now });
      const st = stateAt(sv, t);
      if (sv.man && st.at) p.onScreenDisplay.setActionBar("§e" + sv.s.name + "§r   at §a" + st.at + "§r - press the §ccrimson§r button to go" + (sv.man.boardT !== undefined ? " (leaves by itself in " + Math.max(0, Math.ceil(LIFT_WAIT - (t - sv.man.boardT))) + " s)" : "") + "   (sneak / dismount button to get off)");
      else if (st.at) p.onScreenDisplay.setActionBar("§e" + sv.s.name + "§r   Stopped at §a" + st.at + "§r - leaves in " + Math.ceil(st.left) + " s   (sneak / dismount button to get off)");
      else p.onScreenDisplay.setActionBar("§e" + sv.s.name + "§r   next stop §a" + st.next + "§r   " + Math.round(st.v * 3.6) + " km/h");
    } catch (e) { if (hudErr++ < 5) console.warn(TAG + " hud error " + e); }
  }
  try { autoBoard(t); } catch (e) { if (hudErr++ < 5) console.warn(TAG + " autoboard error " + e); }
  if (RIDE.size > 40 || NOBOARD.size > 80) { const ids = new Set(world.getAllPlayers().map((p) => p.id)); for (const k of [...RIDE.keys()]) if (!ids.has(k)) RIDE.delete(k); for (const k of [...NOBOARD.keys()]) if (!ids.has(k)) NOBOARD.delete(k); }
}
function cleanup() {                                          // remove stale cars (left over from before a restart / a reload / a crash)
  try {
    const keep = new Set();
    for (const sv of SV) if (sv.cars) for (const c of sv.cars) { try { keep.add(c.id); } catch (e) {} }
    let n = 0;
    for (const ty of ["cw:train_car", "cw:lift_cab"]) for (const e of dim().getEntities({ type: ty })) { if (!keep.has(e.id)) { try { e.remove(); n++; } catch (x) {} } }
    if (n > 0) console.warn(TAG + " cleanup removed " + n + " stray car(s)");
  } catch (e) {}
}
function nearPath(l) { for (const sv of SV) { if (sv.man) continue; const P = sv.s.pts; for (let i = 0; i < P.length; i += 2) { if (Math.abs(P[i][0] - l.x) < 12 && Math.abs(P[i][2] - l.z) < 12 && Math.abs(P[i][1] - l.y) < 10) return true; } } return false; }
try {
  world.afterEvents.playerSpawn.subscribe((ev) => {           // somebody who logged out while riding a high line comes back in mid-air: slow falling
    if (!ev.initialSpawn) return;
    system.runTimeout(() => { try { const p = ev.player; if (!p.isValid || ridingCar(p) || solidBelow(p, 4) || !nearPath(p.location)) return; p.addEffect("slow_falling", 20 * 45, { amplifier: 0, showParticles: false }); p.sendMessage("§e[Train]§r You are high above the line: slow falling for 45 s."); } catch (e) {} }, 60);
  });
} catch (e) { console.warn(TAG + " playerSpawn hook failed: " + e); }
system.runInterval(tick, 1);
system.runInterval(hud, 10);
system.runInterval(cleanup, 200);
system.runTimeout(cleanup, 60);

// ---- rider test (console): force the service, put one chicken into each of the first two cars and follow the timetable for a full round trip (all stops, both directions); logs every 5 s and a final RESULT line (PASS = no dismount, car on the timetable, cw:pitch read back = sent)
//   phase <idx> [sec]  restarts the timetable of a service `sec` seconds into its cycle (default 0 = at the start of the first dwell)   ridetest <idx> [maxSec]   then logs every 5 s and a final RESULT line
let RT = null;
function rideStart(idx, maxSec) {
  const sv = SV[idx]; if (!sv || sv.man) { console.warn(TAG + " ridetest: no such timetable service " + idx); return; }
  if (RT) { console.warn(TAG + " ridetest already running (ridetest stop)"); return; }
  FORCE.add(idx);
  RT = { idx, t0: system.currentTick, maxTicks: (maxSec || 1000) * 20, chickens: [], max: [], base: [], dismount: 0, stops: new Set(), carErr: 0, tiltBad: 0, tiltN: 0, tiltDev: 0, tiltRb: 0, sawMove: false, sawEnd: false, lastLog: 0, seated: false, ys: [Infinity, -Infinity], dirs: new Set() };
  console.warn(TAG + " ridetest start svc " + idx + " " + sv.s.name + " (" + sv.n + " stops, period " + sv.period.toFixed(0) + " s)");
}
function rideStop(why) {
  if (!RT) return; const sv = SV[RT.idx];
  let alive = 0; for (const c of RT.chickens) { try { if (c.isValid) alive++; } catch (e) {} }
  const maxd = RT.max.length ? Math.max(...RT.max) : -1, pass = RT.seated && RT.dismount === 0 && alive === RT.chickens.length && maxd < 5.5 && RT.carErr < 2.0 && RT.tiltBad === 0 && RT.tiltN > 0;
  console.warn(TAG + " ridetest RESULT (" + why + "): " + sv.s.name + " stops visited " + RT.stops.size + "/" + sv.n + " [" + [...RT.stops].join(", ") + "], chickens alive " + alive + "/" + RT.chickens.length + ", max distance chicken-car origin " + RT.max.map((m) => m.toFixed(2)).join("/") + " blocks (seats are up to 3.8 away), dismount events " + RT.dismount + ", max car-vs-timetable error " + RT.carErr.toFixed(2) + " blocks, cw:pitch read-back is neither of the last two values sent (> 0.05 deg): " + RT.tiltBad + "/" + RT.tiltN + " (max read-back error " + RT.tiltRb.toFixed(3) + " deg, max |sent - timetable pitch| " + RT.tiltDev.toFixed(2) + " deg), directions " + [...RT.dirs].join("/") + ", pitch seen " + RT.ys[0].toFixed(1) + ".." + RT.ys[1].toFixed(1) + " deg  => " + (pass ? "PASS" : "FAIL"));
  for (const c of RT.chickens) { try { c.remove(); } catch (e) {} }
  FORCE.delete(RT.idx); RT = null;
}
function rideStep() {
  if (!RT) return;
  const sv = SV[RT.idx], t = system.currentTick / 20, st = stateAt(sv, t), now = system.currentTick;
  if (now - RT.t0 > RT.maxTicks) { rideStop("time limit"); return; }
  if (!sv.cars) return;
  if (!RT.seated) {                                            // seat one chicken in each of the first two cars (seat 0)
    try {
      for (let k = 0; k < Math.min(2, sv.cars.length); k++) { const car = sv.cars[k], l = car.location, ch = dim().spawnEntity("minecraft:chicken", { x: l.x, y: l.y + 1, z: l.z }); const ok = car.getComponent("rideable")?.addRider(ch); RT.chickens.push(ch); RT.max.push(0); console.warn(TAG + " ridetest chicken " + k + " addRider=" + ok); }
      RT.seated = true;
    } catch (e) { console.warn(TAG + " ridetest seating failed: " + e); rideStop("seating failed"); }
    return;
  }
  if (st.at) RT.stops.add(st.at); else { RT.sawMove = true; RT.dirs.add(st.dir > 0 ? "out" : "back"); }
  for (let k = 0; k < RT.chickens.length; k++) {
    try {
      const ch = RT.chickens[k], car = sv.cars[k]; if (!ch.isValid || !car || !car.isValid) { RT.dismount++; continue; }
      const a = ch.location, b = car.location, d = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z); if (d > RT.max[k]) RT.max[k] = d;      // the seats are up to 3.8 blocks from the car origin (14 seats, z +-3.6); one tick of motion adds up to 0.9
      if (!ch.getComponent("riding")?.entityRidingOn) RT.dismount++;
      const w = carPose(sv, st, k), e = Math.hypot(w.x - b.x, w.y - b.y, w.z - b.z); if (e > RT.carErr) RT.carErr = e;
      if (sv.entity === "cw:train_car") { const rd = Number(car.getProperty("cw:pitch")), sent = lastTilt.get(car), want = w.pitch * tiltSign; RT.tiltN++; const prv = prevTilt.get(car) ?? sent, rb = Math.min(Math.abs(rd - sent), Math.abs(rd - prv)); if (rb > RT.tiltRb) RT.tiltRb = rb; if (!(rb < 0.05)) RT.tiltBad++; if (Math.abs(sent - want) > RT.tiltDev) RT.tiltDev = Math.abs(sent - want); if (rd < RT.ys[0]) RT.ys[0] = rd; if (rd > RT.ys[1]) RT.ys[1] = rd; }
    } catch (e) {}
  }
  if (now - RT.lastLog >= 100) {
    RT.lastLog = now; try { const car = sv.cars[0], b = car.location, a = RT.chickens[0].location; console.warn(TAG + " ridetest: " + (st.at ? "at " + st.at : "-> " + st.next) + " s=" + st.s.toFixed(1) + " v=" + st.v.toFixed(1) + " car0=(" + b.x.toFixed(1) + "," + b.y.toFixed(1) + "," + b.z.toFixed(1) + ") chicken0=(" + a.x.toFixed(1) + "," + a.y.toFixed(1) + "," + a.z.toFixed(1) + ") pitch " + Number(car.getProperty("cw:pitch")).toFixed(1) + " dismounts " + RT.dismount); } catch (e) {}
  }
  if (RT.sawMove && st.at === sv.stops[sv.n - 1].name) RT.sawEnd = true;
  if (RT.sawEnd && st.at === sv.stops[0].name) rideStop("round trip done");
}
system.runInterval(rideStep, 5);

// ---- console tools
let testRun = 0;
function trainTest(x, y, z) {                                 // headless check: a car with a chicken rider is teleported 100 ticks along +x; does the rider come along?
  const d = dim(), id = ++testRun; let car, rider;
  try {
    car = d.spawnEntity("cw:train_car", { x, y, z }); rider = d.spawnEntity("minecraft:chicken", { x, y: y + 1, z });
    const ok = car.getComponent("rideable")?.addRider(rider);
    console.warn(TAG + " test " + id + " spawned car=" + car.id + " rider=" + rider.id + " addRider=" + ok + " seats=" + (car.getComponent("rideable")?.seatCount ?? "?"));
  } catch (e) { console.warn(TAG + " test " + id + " spawn failed: " + e); try { car?.remove(); rider?.remove(); } catch (x) {} return; }
  let n = 0;
  const h = system.runInterval(() => {
    n++;
    try {
      car.teleport({ x: x + n * 0.5, y, z }, { rotation: { x: 0, y: -90 }, keepVelocity: false });
      if (n === 50 || n === 100) {
        const cp = car.location, rp = rider.location, riding = rider.getComponent("riding")?.entityRidingOn?.id ?? "none";
        console.warn(TAG + " test " + id + " tick " + n + " car=(" + cp.x.toFixed(1) + "," + cp.y.toFixed(1) + "," + cp.z.toFixed(1) + ") rider=(" + rp.x.toFixed(1) + "," + rp.y.toFixed(1) + "," + rp.z.toFixed(1) + ") riding=" + riding + " riders=" + (car.getComponent("rideable")?.getRiders().length ?? "?"));
      }
      if (n >= 100) { system.clearRun(h); car.remove(); rider.remove(); console.warn(TAG + " test " + id + " done"); }
    } catch (e) { system.clearRun(h); console.warn(TAG + " test " + id + " error: " + e); try { car.remove(); rider.remove(); } catch (x) {} }
  }, 1);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:train") return;
  const a = String(ev.message || "").trim().split(/\s+/), t = system.currentTick / 20;
  if (a[0] === "status") {
    for (const sv of SV) { const st = stateAt(sv, t), m = posAt(sv, st.s); console.warn(TAG + " " + sv.s.name + " " + (st.at ? "at " + st.at : "moving to " + st.next) + " s=" + st.s.toFixed(1) + "/" + sv.cum[sv.cum.length - 1].toFixed(0) + " pos=(" + m[0].toFixed(0) + "," + m[1].toFixed(0) + "," + m[2].toFixed(0) + ") cars=" + (sv.cars ? "spawned" : "-") + " riders=" + ridersOf(sv) + " spawns=" + sv.spawns + " spawnFails=" + sv.spawnFails + (sv.lastErr ? " (last: " + sv.lastErr + ")" : "") + " period=" + sv.period.toFixed(0) + " stops=" + sv.n); }
  } else if (a[0] === "diag") {
    let cars = 0, lifts = 0; try { cars = dim().getEntities({ type: "cw:train_car" }).length; lifts = dim().getEntities({ type: "cw:lift_cab" }).length; } catch (e) {}
    console.warn(TAG + " diag: autoboard=" + AUTOBOARD + " loaded cw:train_car=" + cars + " cw:lift_cab=" + lifts + " services with cars=" + SV.filter((q) => q.cars).length + " tickErr=" + tickErr + " hudErr=" + hudErr + " tilt=" + tiltSets + "/" + tiltErrs + " riding=" + RIDE.size + " noBoard=" + NOBOARD.size + " players=" + world.getAllPlayers().length + " tick=" + system.currentTick);
  } else if (a[0] === "phase") { const sv = SV[Number(a[1])]; if (!sv || sv.man) { console.warn(TAG + " usage: phase <timetable service idx> [seconds into the cycle]"); return; } sv.phase = t - (Number(a[2]) || 0); console.warn(TAG + " phase " + sv.s.name + ": timetable restarted " + (Number(a[2]) || 0) + " s into its cycle");
  } else if (a[0] === "ridetest") { if (a[1] === "stop") rideStop("stopped"); else rideStart(Number(a[1]), Number(a[2]) || 0);
  } else if (a[0] === "pitchsign") {
    const v = Number(a[1]); if (v !== 1 && v !== -1) { console.warn(TAG + " usage: pitchsign 1|-1 (now " + tiltSign + ")"); return; }
    tiltSign = v; try { world.setDynamicProperty("cw_train_sign", v); } catch (e) {}
    for (const sv of SV) if (sv.cars && sv.entity === "cw:train_car") for (const c of sv.cars) { try { lastTilt.delete(c); } catch (e) {} }
    console.warn(TAG + " pitch sign " + tiltSign);
  } else if (a[0] === "tilt") {                               // read back the pitch property of every spawned car (what the clients get) next to the pitch the timetable says
    let n = 0; const T = system.currentTick / 20;
    for (const sv of SV) if (sv.cars && sv.entity === "cw:train_car") for (let k = 0; k < sv.cars.length; k++) {
      try { const e = sv.cars[k], c = carPose(sv, stateAt(sv, T), k); n++; console.warn(TAG + " tilt svc=" + sv.idx + " " + sv.s.name + " car " + k + ": property cw:pitch=" + Number(e.getProperty("cw:pitch")).toFixed(3) + " sent " + Number(lastTilt.get(e)).toFixed(3) + " wanted now " + (c.pitch * tiltSign).toFixed(2) + " rotation.x=" + e.getRotation().x.toFixed(1) + " y=" + e.location.y.toFixed(2)); } catch (err) { console.warn(TAG + " tilt read failed: " + err); }
    }
    console.warn(TAG + " tilt: " + n + " car(s), property writes " + tiltSets + ", errors " + tiltErrs + ", sign " + tiltSign);
  } else if (a[0] === "autoboard") { AUTOBOARD = a[1] !== "off"; console.warn(TAG + " autoboard " + AUTOBOARD); }
  else if (a[0] === "test") trainTest(Number(a[1]), Number(a[2]), Number(a[3]));
  else if (a[0] === "force") { if (a[1] === "off") { FORCE.clear(); for (const sv of SV) despawn(sv); } else FORCE.add(Number(a[1])); console.warn(TAG + " force " + [...FORCE].join(",")); }
  else if (a[0] === "cars") { for (const sv of SV) if (sv.cars) for (const c of sv.cars) { try { const l = c.location; console.warn(TAG + " car svc=" + sv.idx + " " + sv.s.name + " (" + l.x.toFixed(1) + "," + l.y.toFixed(1) + "," + l.z.toFixed(1) + ") rot=" + c.getRotation().y.toFixed(0) + " riders=" + (c.getComponent("rideable")?.getRiders().length ?? "?")); } catch (e) { console.warn(TAG + " car invalid"); } } }
  else if (a[0] === "clear") { for (const sv of SV) despawn(sv); console.warn(TAG + " cleared"); }
  else console.warn(TAG + " usage: claude:train status | diag | tilt | pitchsign 1|-1 | autoboard on|off | test x y z | force <idx>|off | cars | clear | phase <idx> [sec] | ridetest <idx> [maxSec]|stop");
});
console.warn(TAG + " ready: " + SV.length + " services, " + CARS + " cars each; timetable " + SV.map((s) => s.s.name + " " + Math.round(s.period) + "s").join(", "));

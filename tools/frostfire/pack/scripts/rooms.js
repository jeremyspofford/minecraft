// Room modules.  Each module may have: reset(L, rd)  tick(L, rd, run, loc)  laneTick(L, rd)  safeOK(L, rd, loc)  debug(L, args)
//   L = lane state (L.id, L.diff, L.rs[roomId] = this room's state), rd = the room's generated data for that lane, run = the runner.
import { system } from "@minecraft/server";
import { fill, fail, sound, particle, dim, now, title, runs, setb, runCmd as cmd } from "./main.js";

// [row, col] of the 2x2 tile (boxes [x1, z1, x2, z2]) under a position, or null
function tileAt(tiles, l, grow = 0) {
  for (let r = 0; r < tiles.length; r++) { const t0 = tiles[r][0]; if (l.z < t0[1] - grow || l.z >= t0[3] + 1 + grow) continue;
    for (let c = 0; c < tiles[r].length; c++) { const t = tiles[r][c]; if (l.x >= t[0] - grow && l.x < t[2] + 1 + grow) return [r, c]; } }
  return null;
}
// the lane's runners that are in this room right now: [run, location]
function inRoom(L, rd) {
  const out = [];
  for (const id of L.runners) { const run = runs.get(id); if (!run) continue; let l; try { l = run.p.location; } catch (e) { continue; }
    const z = rd.zone; if (l.x >= z[0] && l.x < z[3] + 1 && l.z >= z[2] && l.z < z[5] + 1) out.push([run, l]); }
  return out;
}
const rint = (n) => Math.floor(Math.random() * n);

// ---------------------------------------------------------------- room 7: TNT hopscotch
// 8 rows x 5 tiles (2x2 blocks).  Every row has safe tiles; the safe tile of the next row is the same column or the one beside it.
// Easy: two safe tiles per row and they glow.  Medium: one safe tile, the board on the far wall shows the way.  Hard: the board shows it for 6 s only.
const T_BOMB = "minecraft:tnt", T_SAFE = "minecraft:sea_lantern", T_BURNT = "minecraft:coal_block";
const hop = {
  reset(L, rd) {
    // easy: a pair of safe tiles per row, the pair moves at most one column per row, so one can always step straight ahead onto a safe tile.
    // medium / hard: one safe tile per row, the next one is straight ahead or diagonal.
    const rows = rd.tiles.length, cols = rd.tiles[0].length, safe = [], w = L.diff === 0 ? 2 : 1, n = cols - w + 1; let c = Math.floor(Math.random() * n);
    for (let r = 0; r < rows; r++) {
      if (r > 0) { const opts = [c - 1, c, c + 1].filter((k) => k >= 0 && k < n); c = opts[Math.floor(Math.random() * opts.length)]; }
      const row = new Array(cols).fill(false); for (let k = 0; k < w; k++) row[c + k] = true;
      safe.push(row);
    }
    const st = L.rs.hop = { safe, found: new Set(), burnt: new Set(), boardUntil: L.diff === 2 ? -1 : Infinity, flashed: false };
    for (let r = 0; r < rows; r++) for (let k = 0; k < cols; k++) hop.tile(rd, r, k, L.diff === 0 && safe[r][k] ? T_SAFE : T_BOMB);
    hop.board(L, rd, L.diff !== 2);
  },
  tile(rd, r, c, block) { const t = rd.tiles[r][c]; fill(t[0], rd.y, t[1], t[2], rd.y, t[3], block); },
  board(L, rd, show) {
    const st = L.rs.hop, b = rd.board;
    for (let r = 0; r < rd.tiles.length; r++) for (let c = 0; c < rd.tiles[0].length; c++)
      fill(b.x0 + 2 * c, b.y0 + r, b.z, b.x0 + 2 * c + 1, b.y0 + r, b.z, show ? (st.safe[r][c] ? "lime_concrete" : "red_concrete") : "gray_concrete");
    st.shown = show;
  },
  at(rd, l, inset) {                                              // [row, col] of the tile under a position, or null
    for (let r = 0; r < rd.tiles.length; r++) { const t0 = rd.tiles[r][0]; if (l.z < t0[1] + inset || l.z > t0[3] + 1 - inset) continue;
      for (let c = 0; c < rd.tiles[r].length; c++) { const t = rd.tiles[r][c]; if (l.x >= t[0] + inset && l.x <= t[2] + 1 - inset) return [r, c]; } }
    return null;
  },
  tick(L, rd, run, l) {
    const st = L.rs.hop; if (!st) return;
    if (L.diff === 2 && !st.flashed && l.z >= rd.start_pad[1] && l.z < rd.start_pad[3] + 1) {          // hard: the board lights up when the first runner steps in
      st.flashed = true; st.boardUntil = now() + 120; hop.board(L, rd, true); title(run.p, "§eLook at the board!", "§fIt goes dark in 6 seconds"); sound("note.pling", l, 0.8);
    }
    if (l.y > rd.y + 1.4 || now() < run.immune) return;                                              // in the air (jumping) or just respawned
    let rc = hop.at(rd, l, 0.2); if (!rc) return;
    if (!L.rs.hop.safe[rc[0]][rc[1]]) { rc = hop.at(rd, l, 0.4); if (!rc) return; }                   // a bomb only goes off when you are well on the tile: brushing a corner while stepping diagonally is forgiven
    const [r, c] = rc, k = r + "," + c, t = rd.tiles[r][c], mid = { x: (t[0] + t[2] + 1) / 2, y: rd.y + 1, z: (t[1] + t[3] + 1) / 2 };
    if (st.safe[r][c]) {
      run.easySpot = [mid.x, mid.y, mid.z, 180, now()];
      if (!st.found.has(k)) { st.found.add(k); hop.tile(rd, r, c, T_SAFE); sound("random.orb", mid, 1.4); }
      return;
    }
    st.burnt.add(k); hop.tile(rd, r, c, T_BURNT);
    try { dim().createExplosion({ x: mid.x, y: mid.y + 0.3, z: mid.z }, 3, { breaksBlocks: false, causesFire: false }); } catch (e) {}
    particle("minecraft:huge_explosion_emitter", mid);
    try { run.p.applyKnockback({ x: 0, z: 1.1 }, 0.75); } catch (e) {}
    run.immune = now() + 14; const who = run;
    system.runTimeout(() => { who.immune = 0; fail(who, "boom"); }, 12);
  },
  laneTick(L, rd) { const st = L.rs.hop; if (st && st.shown && now() > st.boardUntil) hop.board(L, rd, false); },
  safeOK(L, rd, l) { return hop.at(rd, l, 0) === null; },                                            // rewind spots are never on the grid (easy uses the last safe tile instead)
  debug(L) { const st = L.rs.hop; return st ? "lane " + L.id + " diff " + L.diff + " rows(near->far) " + st.safe.map((r) => r.map((v) => (v ? "S" : "x")).join("")).join(" ") + " found=" + st.found.size + " burnt=" + st.burnt.size + " board=" + st.shown : "no state"; },
};

// ---------------------------------------------------------------- room 2: Icicle Alley
// 9 rows x 5 tiles.  A tile turns red (warning), then an ice block falls on it and stays for a while as a pillar.  Standing on the tile when it lands = fail.
// Some icicles are aimed at the tile a runner stands on, so nobody can stand still.  Easy: slow and few.  Medium / hard: faster, more, and a slippery floor.
const ICI = [{ warn: 40, every: 26, aim: 0.35, stay: 60, max: 3 }, { warn: 26, every: 14, aim: 0.5, stay: 80, max: 5 }, { warn: 16, every: 8, aim: 0.6, stay: 100, max: 8 }];
const icicle = {
  reset(L, rd) { L.rs.icicle = { drops: [], next: 0 }; },
  clear(L, rd, d) { const T = rd.tiles[d.r][d.c]; fill(T[0], rd.y + 1, T[1], T[2], rd.top, T[3], "air"); fill(T[0], rd.y, T[1], T[2], rd.y, T[3], rd.floor[L.diff]); },
  laneTick(L, rd, active) {
    const st = L.rs.icicle; if (!st) return; const P = ICI[L.diff], t = now(), here = inRoom(L, rd);
    for (const d of [...st.drops]) {
      const T = rd.tiles[d.r][d.c], mid = { x: (T[0] + T[2] + 1) / 2, y: rd.y + 1, z: (T[1] + T[3] + 1) / 2 };
      if (d.ph === 0 && t - d.t0 >= P.warn) { d.ph = 1; d.t1 = t; d.yy = null; }
      if (d.ph === 1) {
        const y = rd.top - Math.floor((t - d.t1) / 2);                                               // one block down every 2 ticks
        if (y > rd.y + 2) { if (d.yy !== y) { if (d.yy !== null) fill(T[0], d.yy, T[1], T[2], d.yy, T[3], "air"); fill(T[0], y, T[1], T[2], y, T[3], "blue_ice"); d.yy = y; } }
        else {                                                                                       // lands
          for (const [run, l] of here) if (l.x >= T[0] - 0.3 && l.x < T[2] + 1.3 && l.z >= T[1] - 0.3 && l.z < T[3] + 1.3 && l.y < rd.y + 3.2) fail(run, "ice");
          if (d.yy !== null) fill(T[0], d.yy, T[1], T[2], d.yy, T[3], "air");
          fill(T[0], rd.y + 1, T[1], T[2], rd.y + 1, T[3], "packed_ice"); fill(T[0], rd.y + 2, T[1], T[2], rd.y + 2, T[3], "blue_ice");
          sound("random.glass", mid, 0.9); particle("minecraft:snowflake_particle", { x: mid.x, y: mid.y + 1.5, z: mid.z });
          d.ph = 2; d.t2 = t;
        }
      } else if (d.ph === 2 && t - d.t2 >= P.stay) {
        if (here.some(([run, l]) => l.x >= T[0] - 0.3 && l.x < T[2] + 1.3 && l.z >= T[1] - 0.3 && l.z < T[3] + 1.3)) continue;       // never change blocks under somebody
        icicle.clear(L, rd, d); st.drops.splice(st.drops.indexOf(d), 1);
      }
    }
    if (!active || t < st.next || st.drops.length >= P.max) return;
    const rows = rd.tiles.length, cols = rd.tiles[0].length, on = here.map(([run, l]) => tileAt(rd.tiles, l)).filter((v) => v);
    let r, c;
    if (on.length && Math.random() < P.aim) { [r, c] = on[rint(on.length)]; if (L.diff === 2 && Math.random() < 0.5) r = Math.min(rows - 1, r + 1); }
    else { const base = on.length ? on[rint(on.length)][0] : 0; r = Math.max(0, Math.min(rows - 1, base - 1 + rint(5))); c = rint(cols); }
    st.next = t + P.every;
    if (st.drops.some((d) => d.r === r && d.c === c) || st.drops.filter((d) => d.r === r).length >= 2) return;                       // a row always keeps a way through
    const T = rd.tiles[r][c]; fill(T[0], rd.y, T[1], T[2], rd.y, T[3], "red_concrete");
    sound("note.hat", { x: T[0] + 1, y: rd.y + 1, z: T[1] + 1 }, 0.6); particle("minecraft:snowflake_particle", { x: T[0] + 1, y: rd.top, z: T[1] + 1 });
    st.drops.push({ r, c, t0: t, ph: 0 });
  },
  safeOK(L, rd, l) { const st = L.rs.icicle, rc = tileAt(rd.tiles, l, 0.3); return !(st && rc && st.drops.some((d) => d.r === rc[0] && d.c === rc[1])); },
  debug(L) { const st = L.rs.icicle; return st ? "lane " + L.id + " diff " + L.diff + " drops " + st.drops.map((d) => d.r + "," + d.c + ":" + d.ph).join(" ") : "no state"; },
};

// ---------------------------------------------------------------- room 3: Vanishing Floor
// 8 rows x 5 tiles over lava.  A tile you step on turns yellow, orange, red and then it is gone; it comes back after a while.
// Medium and hard start with holes (a way through without jumping always exists).
const VAN = [{ step: 20, back: 80, holes: 0 }, { step: 12, back: 100, holes: 0.25 }, { step: 7, back: 120, holes: 0.42 }];
const V_FRESH = ["white_concrete", "light_blue_concrete"], V_STAGE = ["yellow_concrete", "orange_concrete", "red_concrete"];
const vanish = {
  reset(L, rd) {
    const rows = rd.tiles.length, cols = rd.tiles[0].length, P = VAN[L.diff], keep = new Set(); let c = rint(cols);
    for (let r = 0; r < rows; r++) {                                                                 // the way that always exists: next row straight ahead, or sideways first
      keep.add(r + "," + c);
      if (r < rows - 1) { const o = [c - 1, c, c + 1].filter((k) => k >= 0 && k < cols), n = o[rint(o.length)]; if (n !== c) keep.add(r + "," + n); c = n; }
    }
    const g = []; for (let r = 0; r < rows; r++) { g.push([]); for (let k = 0; k < cols; k++) g[r].push({ s: !keep.has(r + "," + k) && Math.random() < P.holes ? 5 : 0, t: 0 }); }
    L.rs.vanish = { g };
    for (let r = 0; r < rows; r++) for (let k = 0; k < cols; k++) vanish.draw(rd, g, r, k);
  },
  draw(rd, g, r, c) { const T = rd.tiles[r][c], s = g[r][c].s; fill(T[0], rd.y, T[1], T[2], rd.y, T[3], s === 0 ? V_FRESH[(r + c) % 2] : s <= 3 ? V_STAGE[s - 1] : "air"); },
  tick(L, rd, run, l) {
    const st = L.rs.vanish; if (!st) return;
    const rc = tileAt(rd.tiles, l); if (!rc) return;
    if (l.y < rd.y + 0.55) { fail(run, "lava"); return; }                                           // dropped through a hole
    const c = st.g[rc[0]][rc[1]];
    if (c.s === 0 && l.y < rd.y + 1.3) { c.s = 1; c.t = now(); vanish.draw(rd, st.g, rc[0], rc[1]); sound("random.click", l, 1.6, 0.6); }
  },
  laneTick(L, rd) {
    const st = L.rs.vanish; if (!st) return; const P = VAN[L.diff], t = now(); let here = null;
    for (let r = 0; r < st.g.length; r++) for (let k = 0; k < st.g[r].length; k++) {
      const c = st.g[r][k]; if (c.s === 0 || c.s === 5) continue;
      if (c.s <= 3) { const s = 1 + Math.floor((t - c.t) / P.step); if (s !== c.s) { c.s = Math.min(4, s); if (c.s === 4) { c.t = t; const T = rd.tiles[r][k]; sound("random.fizz", { x: T[0] + 1, y: rd.y, z: T[1] + 1 }, 1.4, 0.5); } vanish.draw(rd, st.g, r, k); } }
      else if (t - c.t >= P.back) {                                                                  // comes back, but never into somebody who is falling through
        here = here || inRoom(L, rd); const T = rd.tiles[r][k];
        if (!here.some(([run, l]) => l.x >= T[0] - 0.3 && l.x < T[2] + 1.3 && l.z >= T[1] - 0.3 && l.z < T[3] + 1.3)) { c.s = 0; vanish.draw(rd, st.g, r, k); }
      }
    }
  },
  safeOK(L, rd, l) { return tileAt(rd.tiles, l, 0.3) === null; },                                    // rewind spots only on the solid ends
  debug(L) { const st = L.rs.vanish; return st ? "lane " + L.id + " diff " + L.diff + " rows(near->far) " + st.g.map((r) => r.map((c) => "0123.x"[c.s]).join("")).join(" ") : "no state"; },
};

// ---------------------------------------------------------------- room 5: Buddy Doors
// Two doors.  Standing on a pad opens its door, in BOTH lanes, and the door stays open for a few seconds after the pad is left.
// Alone: step on the pad, then hurry to the door.  Together: one holds the pad while the other walks through.
const BUD_T = [160, 80, 64], bud = { until: [0, 0], span: [160, 160] };
const buddy = {
  reset(L, rd) { L.rs.buddy = { open: [false, false], lamp: ["", ""] }; },
  tick(L, rd, run, l) {
    if (l.y > rd.y + 1.4) return;
    for (let k = 0; k < rd.pads.length; k++) {
      const p = rd.pads[k]; if (l.x < p[0] || l.x >= p[2] + 1 || l.z < p[1] || l.z >= p[3] + 1) continue;
      if (bud.until[k] <= now()) sound("random.click", l, 1.2);
      bud.span[k] = BUD_T[L.diff]; bud.until[k] = Math.max(bud.until[k], now() + bud.span[k]);
    }
  },
  laneTick(L, rd) {
    const st = L.rs.buddy; if (!st) return; const t = now(); let here = null;
    for (let k = 0; k < rd.doors.length; k++) {
      const d = rd.doors[k], b = d.box, left = bud.until[k] - t; let open = left > 0;
      if (!open && st.open[k]) { here = here || inRoom(L, rd); if (here.some(([run, l]) => l.x >= b[0] - 0.3 && l.x < b[3] + 1.3 && l.z >= b[2] - 0.3 && l.z < b[5] + 1.3)) open = true; }       // never close on somebody
      const lamp = !open ? "red_concrete" : left > bud.span[k] * 0.4 ? "lime_concrete" : "yellow_concrete", at = { x: b[0] + 1, y: b[1] + 1, z: b[2] + 0.5 };
      if (open !== st.open[k]) { fill(b[0], b[1], b[2], b[3], b[4], b[5], open ? "air" : d.glass); sound(open ? "random.door_open" : "random.door_close", at, 0.8); st.open[k] = open; }
      if (lamp !== st.lamp[k]) { const m = d.lamp; fill(m[0], m[1], m[2], m[3], m[4], m[5], lamp); st.lamp[k] = lamp; }
      if (open && left > 0 && left <= bud.span[k] * 0.4 && t % 8 < 2) sound("note.hat", at, 1.6, 0.7);                              // hurry
    }
  },
  debug(L) { const st = L.rs.buddy; return st ? "lane " + L.id + " diff " + L.diff + " open " + st.open.join(",") + " left " + bud.until.map((u) => Math.max(0, u - now())).join(",") : "no state"; },
};

// ---------------------------------------------------------------- room 6: Crusher Hall
// Crushers (2 deep, as wide as the lane) wait at the top, turn red as a warning, come down to the floor, stay, and go up again.
// Under one when it reaches head height = fail.  The striped floor shows where they land.
const CR = [{ open: 70, warn: 20, down: 4, closed: 20, up: 3 }, { open: 40, warn: 12, down: 2, closed: 14, up: 2 }, { open: 24, warn: 8, down: 1, closed: 10, up: 2 }];
const C_UP = 68, C_DOWN = 64;
const crusher = {
  reset(L, rd) { const n = rd.bands[L.diff].length; L.rs.crusher = { t0: now(), b: new Array(n).fill(C_UP), w: new Array(n).fill(false) }; },
  period(P) { return P.open + P.warn + 4 * P.down + P.closed + 4 * P.up; },
  at(P, tau) {                                                                                       // [bottom y, warning]
    if (tau < P.open) return [C_UP, false];
    tau -= P.open; if (tau < P.warn) return [C_UP, true];
    tau -= P.warn; if (tau < 4 * P.down) return [C_UP - 1 - Math.floor(tau / P.down), true];
    tau -= 4 * P.down; if (tau < P.closed) return [C_DOWN, false];
    tau -= P.closed; return [Math.min(C_UP, C_DOWN + 1 + Math.floor(tau / P.up)), false];
  },
  laneTick(L, rd, active) {
    const st = L.rs.crusher; if (!st || !active) return;
    const P = CR[L.diff], per = crusher.period(P), bands = rd.bands[L.diff], t = now(); let here = null;
    for (let i = 0; i < bands.length; i++) {
      const z = bands[i], tau = (t - st.t0 + Math.floor(i * per / bands.length)) % per, [b, w] = crusher.at(P, tau);
      if (b <= C_DOWN + 1) { here = here || inRoom(L, rd); for (const [run, l] of here) if (l.z >= z[0] - 0.3 && l.z < z[1] + 1.3) fail(run, "crush"); }
      if (b === st.b[i] && w === st.w[i]) continue;
      const mid = { x: (rd.x[0] + rd.x[1] + 1) / 2, y: b, z: (z[0] + z[1] + 1) / 2 };
      fill(rd.x[0], C_DOWN, z[0], rd.x[1], C_UP + 2, z[1], "air");
      fill(rd.x[0], b, z[0], rd.x[1], b, z[1], w ? "redstone_block" : "iron_block"); fill(rd.x[0], b + 1, z[0], rd.x[1], b + 2, z[1], "polished_blackstone_bricks");
      if (w && !st.w[i] && b === C_UP) sound("note.bass", mid, 0.6);
      if (b === C_DOWN && st.b[i] > C_DOWN) { sound("random.anvil_land", mid, 0.6, 0.7); particle("minecraft:large_explosion", { x: mid.x, y: C_DOWN + 0.5, z: mid.z }); }
      st.b[i] = b; st.w[i] = w;
    }
  },
  safeOK(L, rd, l) { return !rd.bands[L.diff].some((z) => l.z >= z[0] - 0.6 && l.z < z[1] + 1.6); },                                // rewind spots only between the crushers
  debug(L) { const st = L.rs.crusher; if (!st) return "no state"; const P = CR[L.diff], per = crusher.period(P); return "lane " + L.id + " diff " + L.diff + " period " + per + " bottoms " + st.b.join(",") + " tau " + L.d.rooms.crusher.bands[L.diff].map((z, i) => (now() - st.t0 + Math.floor(i * per / st.b.length)) % per).join(",") + " open " + (P.open + P.warn); },
};

// ---------------------------------------------------------------- room 4: Ice Boat Run
// A U-shaped channel of blue ice from the end of the ice row to the start of the lava row.  A boat waits at the start; walking works too.
// Medium: ice pillars to steer around.  Hard: pillars and lava holes.
const boat = {
  boxes(rd, f) { for (const g of rd.legs) f(g); },
  reset(L, rd) {
    boat.boxes(rd, (g) => cmd(`kill @e[type=boat,x=${g[0]},y=${rd.y - 1},z=${g[1]},dx=${g[2] - g[0]},dy=6,dz=${g[3] - g[1]}]`));
    boat.boxes(rd, (g) => { fill(g[0], rd.y - 1, g[1], g[2], rd.y - 1, g[3], rd.base); fill(g[0], rd.y, g[1], g[2], rd.y, g[3], "blue_ice"); fill(g[0], rd.y + 1, g[1], g[2], rd.y + 3, g[3], "air"); });
    for (const [x, z] of rd.pillars[L.diff]) fill(x, rd.y + 1, z, x, rd.y + 2, z, "packed_ice");
    for (const [x, z] of rd.holes[L.diff]) { setb(x, rd.y, z, "minecraft:air"); setb(x, rd.y - 1, z, "minecraft:lava"); }
    L.rs.boat = { next: 0 };
  },
  count(rd) { const z = rd.zone; try { return dim().getEntities({ type: "minecraft:boat", location: { x: z[0], y: z[1], z: z[2] }, volume: { x: z[3] - z[0] + 1, y: z[4] - z[1], z: z[5] - z[2] + 1 } }).length; } catch (e) { return 99; } },
  laneTick(L, rd, active) {
    const st = L.rs.boat; if (!st || !active || now() < st.next) return; st.next = now() + 20;
    let near = false, here = 0;                                                                      // one boat per runner of this room, put at the dock when a runner is close to it
    for (const id of L.runners) { const r = runs.get(id); if (!r || r.st !== 3) continue; here++; try { const l = r.p.location; if (Math.abs(l.x - rd.dock[0]) < 6 && Math.abs(l.z - rd.dock[2]) < 9) near = true; } catch (e) {} }
    if (near && boat.count(rd) < here) { try { dim().spawnEntity("minecraft:boat", { x: rd.dock[0], y: rd.dock[1], z: rd.dock[2] }); } catch (e) {} }
  },
  idle(L, rd) { boat.boxes(rd, (g) => cmd(`kill @e[type=boat,x=${g[0]},y=${rd.y - 1},z=${g[1]},dx=${g[2] - g[0]},dy=6,dz=${g[3] - g[1]}]`)); },
  debug(L) { const rd = L.d.rooms.boat; return "lane " + L.id + " diff " + L.diff + " boats " + boat.count(rd) + " pillars " + rd.pillars[L.diff].length + " holes " + rd.holes[L.diff].length; },
};

// ---------------------------------------------------------------- room 8: Geyser Jump
// Three ledges, each 3 or 4 blocks higher, a lava slot in front of each.  Vents on the lower level throw you up to the next ledge.
// Easy: every vent glows and fires when you stand on it.  Medium / hard: one of the three vents per level glows, turns red and fires; then another one takes over.
const GEY = [{ wait: 4 }, { arm: 70, red: 14 }, { arm: 40, red: 10 }];
const G_ON = "minecraft:shroomlight", G_RED = "minecraft:redstone_block", G_OFF = "minecraft:smooth_basalt";
const geyser = {
  pad(rd, i, k, type) { const v = rd.vents[i], p = v.pads[k]; fill(p[0], v.y, p[1], p[2], v.y, p[3], type); },
  draw(L, rd, i) { const lv = L.rs.geyser.lv[i]; for (let k = 0; k < rd.vents[i].pads.length; k++) geyser.pad(rd, i, k, L.diff === 0 ? G_ON : k !== lv.k ? G_OFF : lv.red ? G_RED : G_ON); },
  reset(L, rd) {
    for (const p of rd.pits) fill(rd.x[0], 62, p.z, rd.x[1], 62, p.z, "lava");
    L.rs.geyser = { lv: rd.vents.map((v) => ({ k: rint(v.pads.length), t: now(), red: false })) };
    for (let i = 0; i < rd.vents.length; i++) geyser.draw(L, rd, i);
  },
  on(rd, i, k, l) { const v = rd.vents[i], p = v.pads[k]; return l.x >= p[0] && l.x < p[2] + 1 && l.z >= p[1] && l.z < p[3] + 1 && l.y >= v.y + 0.9 && l.y < v.y + 1.4; },
  fire(L, rd, i, k, who) {
    const v = rd.vents[i], p = v.pads[k], mid = { x: (p[0] + p[2] + 1) / 2, y: v.y + 1.2, z: (p[1] + p[3] + 1) / 2 };
    sound("random.explode", mid, 1.5, 0.5); particle("minecraft:large_explosion", mid); particle("minecraft:campfire_smoke_particle", { x: mid.x, y: mid.y + 1, z: mid.z });
    for (const r of who) { try { r.p.applyKnockback({ x: 0, z: 0 }, v.kb[1]); r.room.lift = { y: v.to + 1.15, land: v.land, per: v.kb[0], hop: v.kb[2], until: now() + 50 }; } catch (e) {} }     // straight up first ...
  },
  tick(L, rd, run, l) {
    const lift = run.room.lift;
    if (lift) {                                                                                      // ... then, once above the next ledge, a push forward onto it
      if (l.y >= lift.y) { try { run.p.applyKnockback({ x: 0, z: -Math.min(1.5, Math.max(0.3, (l.z - lift.land) / lift.per)) }, lift.hop); } catch (e) {} run.room.lift = null; }
      else if (now() > lift.until) run.room.lift = null;
      return;
    }
    for (const p of rd.pits) if (l.z >= p.z && l.z < p.z + 1 && l.y < p.y + 0.6) { fail(run, "fell"); return; }                    // down a slot
    if (L.diff !== 0) return;
    const o = run.room; let at = null;
    for (let i = 0; i < rd.vents.length && !at; i++) {                                               // easy: the whole row of vents launches, the gaps between them too
      const v = rd.vents[i], p0 = v.pads[0]; if (!(l.z >= p0[1] && l.z < p0[3] + 1 && l.y >= v.y + 0.9 && l.y < v.y + 1.4)) continue;
      let k = 0; for (let j = 1; j < v.pads.length; j++) if (Math.abs(l.x - (v.pads[j][0] + 1)) < Math.abs(l.x - (v.pads[k][0] + 1))) k = j;
      at = i + "," + k;
    }
    if (at !== o.vent) { o.vent = at; o.since = now(); }
    else if (at && now() - o.since >= GEY[0].wait) { const [i, k] = at.split(",").map(Number); o.since = now() + 30; geyser.fire(L, rd, i, k, [run]); }
  },
  laneTick(L, rd, active) {
    const st = L.rs.geyser; if (!st || !active || L.diff === 0) return; const P = GEY[L.diff], t = now(); let here = null;
    for (let i = 0; i < rd.vents.length; i++) {
      const lv = st.lv[i], age = t - lv.t;
      if (age >= P.arm) {
        here = here || inRoom(L, rd); geyser.fire(L, rd, i, lv.k, here.filter(([run, l]) => geyser.on(rd, i, lv.k, l)).map(([run]) => run));
        lv.k = (lv.k + 1 + rint(rd.vents[i].pads.length - 1)) % rd.vents[i].pads.length; lv.t = t; lv.red = false; geyser.draw(L, rd, i);
      } else if (!lv.red && age >= P.arm - P.red) { lv.red = true; geyser.draw(L, rd, i); sound("note.hat", { x: rd.x[0] + 5, y: rd.vents[i].y + 1, z: rd.vents[i].pads[0][1] }, 0.7, 0.6); }
    }
  },
  debug(L) { const st = L.rs.geyser; return st ? "lane " + L.id + " diff " + L.diff + " glowing " + st.lv.map((v) => v.k + (v.red ? "!" : "")).join(",") + " age " + st.lv.map((v) => now() - v.t).join(",") : "no state"; },
};

// ---------------------------------------------------------------- room 9: Volcano Escape
// A trail around the cone up to the victory terrace.  A little after the runner sets off, the trail behind turns to burning magma, step by step.  Caught = fail.
// rd.groups = the trail's cells in order (one group per block of length).  Medium / hard: rocks on the trail and a faster fire.
const ESC = [{ grace: 60, step: 12 }, { grace: 30, step: 8 }, { grace: 10, step: 7 }];       // ticks per block of trail: 1.7, 2.5 and 2.9 blocks a second (walking is 4.3)
const E_FLOOR = "minecraft:smooth_basalt";
const escape = {
  index(rd) { if (!rd._idx) { rd._idx = new Map(); rd.groups.forEach((g, i) => { for (const c of g) rd._idx.set(c[0] + "," + c[1], i); }); } return rd._idx; },
  cool(L, rd, upto) { for (let i = 0; i <= upto && i < rd.groups.length; i++) for (const [x, z] of rd.groups[i]) { setb(x, rd.y, z, E_FLOOR); if (!L.rs.escape.rock.has(x + "," + z)) setb(x, rd.y + 1, z, "minecraft:air"); } },
  reset(L, rd) {
    const rock = new Set(rd.rocks[L.diff].map((c) => c[0] + "," + c[1])); L.rs.escape = { front: -1, t0: null, rock, calm: new Set((rd.calm || []).map((c) => c[0] + "," + c[1])) };
    for (const g of rd.groups) for (const [x, z] of g) { setb(x, rd.y, z, E_FLOOR); const r = rock.has(x + "," + z); setb(x, rd.y + 1, z, r ? "minecraft:basalt" : "minecraft:air"); setb(x, rd.y + 2, z, r ? "minecraft:basalt" : "minecraft:air"); }
  },
  tick(L, rd, run, l) {
    const st = L.rs.escape; if (!st) return;
    const i = escape.index(rd).get(Math.floor(l.x) + "," + Math.floor(l.z)); if (i === undefined) return;
    if (st.t0 === null && i >= 2) { st.t0 = now() + ESC[L.diff].grace; title(run.p, "§cRUN!", "§fThe fire is right behind you!"); sound("mob.blaze.shoot", l, 0.7, 0.7); }
    if (i <= st.front) fail(run, "burn");
  },
  laneTick(L, rd, active) {
    const st = L.rs.escape; if (!st || st.t0 === null) return;
    if (!active || inRoom(L, rd).length === 0) { escape.cool(L, rd, st.front); st.front = -1; st.t0 = null; return; }               // nobody on the trail any more: the fire goes out
    const want = Math.min(rd.groups.length - 1, Math.floor((now() - st.t0) / ESC[L.diff].step));
    while (st.front < want) {
      st.front++;
      for (const [x, z] of rd.groups[st.front]) { setb(x, rd.y, z, "minecraft:magma"); if (!st.rock.has(x + "," + z) && !st.calm.has(x + "," + z)) setb(x, rd.y + 1, z, "minecraft:fire"); }
      const c = rd.groups[st.front][0]; sound("fire.fire", { x: c[0], y: rd.y + 1, z: c[1] }, 1, 0.8);
    }
  },
  idle(L, rd) { const st = L.rs.escape; if (st && st.front >= 0) { escape.cool(L, rd, st.front); st.front = -1; st.t0 = null; } },
  safeOK(L, rd, l) { const st = L.rs.escape, i = escape.index(rd).get(Math.floor(l.x) + "," + Math.floor(l.z)); return !st || i === undefined || i > st.front + 3; },
  debug(L) { const st = L.rs.escape; return st ? "lane " + L.id + " diff " + L.diff + " steps " + L.d.rooms.escape.groups.length + " front " + st.front + " started " + (st.t0 !== null) : "no state"; },
};

export const ROOM_MODULES = { slide: {}, icicle, vanish, boat, buddy, crusher, hop, geyser, escape };

// LAB ONLY. Simulated players for testing Frostfire.  A never-ending GameTest ("fft:sim") owns the simulated players.
//   gametest run fft:sim          (start once, from: execute positioned X Y Z run gametest run fft:sim)
//   scriptevent fft:spawn <name> <x> <y> <z>     world coordinates
//   scriptevent fft:js <name|-> <javascript expression using p (the sim), world, system, dim, T (test)>
import { system, world } from "@minecraft/server";
import * as gt from "@minecraft/server-gametest";
const sims = new Map(); let T = null;
gt.register("fft", "sim", (test) => { T = test; console.warn("[FFT] gametest running, origin " + JSON.stringify(test.worldBlockLocation({ x: 0, y: 0, z: 0 }))); })
  .maxTicks(2000000000).structureName("fft:pad").tag("fft");
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (!ev.id.startsWith("fft:")) return;
  const a = String(ev.message || "").trim().split(/\s+/), dim = world.getDimension("overworld");
  try {
    if (ev.id === "fft:spawn") {
      const o = T.worldBlockLocation({ x: 0, y: 0, z: 0 });
      const p = T.spawnSimulatedPlayer({ x: 1, y: 2, z: 1 }, a[0], "Creative"); sims.set(a[0], p);
      if (a.length >= 4) p.teleport({ x: +a[1], y: +a[2], z: +a[3] });
      console.warn("[FFT] spawned " + a[0] + " id=" + p.id + " keys=" + Object.getOwnPropertyNames(Object.getPrototypeOf(p)).join(","));
    } else {
      const p = sims.get(a[0]), n = a.slice(1).map(Number), rel = (x, y, z) => T.relativeLocation({ x, y, z }), cmd = ev.id.slice(4);
      if (cmd === "respawn") p.respawn();
      else if (cmd === "tp") p.teleport({ x: n[0], y: n[1], z: n[2] }, { rotation: { x: 0, y: n[3] || 0 } });
      else if (cmd === "move") p.move(n[0], n[1], n[2] || 1);                         // westEast, northSouth, speed (world axes)
      else if (cmd === "moveto") p.moveToLocation(rel(n[0], n[1], n[2]), { speed: n[3] || 1, faceTarget: true });
      else if (cmd === "nav") p.navigateToLocation(rel(n[0], n[1], n[2]), n[3] || 1);
      else if (cmd === "stop") p.stopMoving();
      else if (cmd === "jump") p.jump();
      else if (cmd === "press") p.interactWithBlock(T.relativeBlockLocation({ x: n[0], y: n[1], z: n[2] }), n[3] || 1);
      else if (cmd === "gm") p.setGameMode(a[1]);
      else if (cmd === "bye") { p.disconnect(); sims.delete(a[0]); }
      else if (cmd === "where") { const l = p.location; console.warn(`[FFT] ${a[0]} ${l.x.toFixed(2)} ${l.y.toFixed(2)} ${l.z.toFixed(2)} gm=${p.getGameMode()} hp=${p.getComponent("health")?.currentValue} ground=${p.isOnGround} tags=${p.getTags().join(",")}`); return; }
      else { console.warn("[FFT] unknown " + cmd); return; }
      console.warn("[FFT] " + cmd + " " + a.join(" ") + " ok");
    }
  } catch (e) { console.warn("[FFT] ERROR " + e + " " + (e && e.stack ? e.stack : "")); }
});
console.warn("[FFT] test driver ready");

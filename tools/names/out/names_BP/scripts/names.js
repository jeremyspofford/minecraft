// scriptevent names:fix | names:check   - see names_build.py.  One area (160 x 160) after the other is loaded with a ticking area of its own name.
import { world, system, BlockPermutation } from "@minecraft/server";
import { KINDS, AREAS } from "./data.js";
const TAG = "[NAMES]", sleep = (n) => new Promise((r) => system.runTimeout(r, n)); let busy = false, run = 0;
async function work(fix) {
  const dim = world.getDimension("overworld"), tot = { found: 0, fixed: 0, other: 0, unloaded: 0 }, perm = KINDS.map(([, to, st]) => BlockPermutation.resolve("minecraft:" + to, st)), kinds = {}; run++; let k = 0;
  for (const [key, d] of Object.entries(AREAS)) {
    const [ax, az] = key.split(" ").map(Number), name = `names${run}_${k++}`, r = { found: 0, fixed: 0, other: 0, unloaded: 0 };
    let x1 = 1e9, x2 = -1e9, z1 = 1e9, z2 = -1e9; for (let i = 0; i < d.length; i += 4) { x1 = Math.min(x1, d[i]); x2 = Math.max(x2, d[i]); z1 = Math.min(z1, d[i + 2]); z2 = Math.max(z2, d[i + 2]); }
    dim.runCommand(`tickingarea add ${x1} 0 ${z1} ${x2} 0 ${z2} ${name} true`);
    let todo = []; for (let i = 0; i < d.length; i += 4) todo.push(i);
    for (let t = 0; t < 60 && todo.length; t++) {
      await sleep(20); const rest = []; let n = 0;
      for (const i of todo) {
        let b; try { b = dim.getBlock({ x: d[i], y: d[i + 1], z: d[i + 2] }); } catch { b = undefined; }
        if (!b) { rest.push(i); continue; }
        if (b.typeId === "minecraft:" + KINDS[d[i + 3]][0]) { r.found++; kinds[b.typeId] = (kinds[b.typeId] ?? 0) + 1; if (fix) { b.setPermutation(perm[d[i + 3]]); r.fixed++; } } else r.other++;
        if (++n % 400 === 0) await sleep(1);
      }
      todo = rest;
    }
    r.unloaded = todo.length; dim.runCommand(`tickingarea remove ${name}`); await sleep(5);
    for (const q in r) tot[q] += r[q];
    console.warn(`${TAG} area ${ax * 160} ${az * 160}: ${JSON.stringify(r)}`);
  }
  console.warn(`${TAG} ${fix ? "fix" : "check"} done ${JSON.stringify(tot)} ${JSON.stringify(kinds)}`);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "names:fix" && ev.id !== "names:check") return; if (busy) { console.warn(TAG + " still working"); return; }
  busy = true; work(ev.id === "names:fix").catch((e) => console.warn(`${TAG} error ${e}`)).finally(() => { busy = false; });
});

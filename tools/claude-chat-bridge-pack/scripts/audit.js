// Floating-block finder.  `scriptevent claude:floaters x1 y1 z1 x2 y2 z2 [minSize]`  (the chunks must be loaded: tickingarea)
// Labels the connected components (26-neighbourhood) of non-air, non-liquid blocks inside the box.  A component that does not touch the box floor, sides or top is FLOATING (nothing in the box ties it to the ground):
// floating tree tops, detached roofs, stray blocks.  Output: [CLAUDE-FLOAT] size=<n> bbox=x1,y1,z1..x2,y2,z2 types=name:count,...   (largest first, max 60) then [CLAUDE-FLOAT] done <args> comps=<n> unloaded=<n>
import { system, world } from "@minecraft/server";
const TAG = "[CLAUDE-FLOAT]";
function* floatJob(x1, y1, z1, x2, y2, z2, minSize, args) {
  const dim = world.getDimension("overworld");
  const nx = x2 - x1 + 1, ny = y2 - y1 + 1, nz = z2 - z1 + 1, N = nx * ny * nz;
  const typ = new Uint16Array(N);                       // 0 = empty, else palette index + 1
  const pal = [], palIdx = new Map(); let unloaded = 0, n = 0;
  const at = (i, j, k) => (i * ny + j) * nz + k;
  for (let i = 0; i < nx; i++) for (let k = 0; k < nz; k++) {
    for (let j = 0; j < ny; j++) {
      let b; try { b = dim.getBlock({ x: x1 + i, y: y1 + j, z: z1 + k }); } catch (e) { b = undefined; }
      if (!b) { unloaded++; continue; }
      if (b.isAir || b.isLiquid) continue;
      const id = b.typeId.replace("minecraft:", ""); let p = palIdx.get(id);
      if (p === undefined) { p = pal.length; pal.push(id); palIdx.set(id, p); }
      typ[at(i, j, k)] = p + 1;
    }
    if ((++n % 40) === 0) yield;
  }
  const comp = new Int32Array(N); let nc = 0; const out = [];
  const stack = new Int32Array(Math.min(N, 4000000)); let work = 0;
  for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) for (let k = 0; k < nz; k++) {
    const s = at(i, j, k); if (!typ[s] || comp[s]) continue;
    nc++; let sp = 0; stack[sp++] = s; comp[s] = nc;
    let size = 0, grounded = false, bx1 = i, by1 = j, bz1 = k, bx2 = i, by2 = j, bz2 = k; const cnt = new Map();
    while (sp > 0) {
      const c = stack[--sp]; const kk = c % nz, jj = ((c - kk) / nz) % ny, ii = ((c - kk) / nz - jj) / ny;
      size++; const nm = pal[typ[c] - 1]; cnt.set(nm, (cnt.get(nm) || 0) + 1);
      if (ii === 0 || ii === nx - 1 || jj === 0 || jj === ny - 1 || kk === 0 || kk === nz - 1) grounded = true;
      if (ii < bx1) bx1 = ii; if (ii > bx2) bx2 = ii; if (jj < by1) by1 = jj; if (jj > by2) by2 = jj; if (kk < bz1) bz1 = kk; if (kk > bz2) bz2 = kk;
      for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let d = -1; d <= 1; d++) {
        if (!a && !b && !d) continue; const ni = ii + a, nj = jj + b, nk = kk + d;
        if (ni < 0 || nj < 0 || nk < 0 || ni >= nx || nj >= ny || nk >= nz) continue;
        const q = at(ni, nj, nk); if (typ[q] && !comp[q]) { comp[q] = nc; if (sp < stack.length) stack[sp++] = q; }
      }
      if ((++work % 30000) === 0) yield;
    }
    if (!grounded && size >= minSize) {
      const top = [...cnt.entries()].sort((p, q) => q[1] - p[1]).slice(0, 5).map((e) => e[0] + ":" + e[1]).join(",");
      out.push({ size, bbox: `${x1 + bx1},${y1 + by1},${z1 + bz1}..${x1 + bx2},${y1 + by2},${z1 + bz2}`, top });
    }
  }
  out.sort((p, q) => q.size - p.size);
  for (const o of out.slice(0, 60)) console.warn(`${TAG} size=${o.size} bbox=${o.bbox} types=${o.top}`);
  console.warn(`${TAG} done ${args} comps=${out.length} unloaded=${unloaded}`);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:floaters") return;
  const a = String(ev.message).trim().split(/\s+/).map(Number);
  if (a.length < 6 || a.slice(0, 6).some((v) => !Number.isFinite(v))) { console.warn(TAG + " usage: claude:floaters x1 y1 z1 x2 y2 z2 [minSize]"); return; }
  const x1 = Math.min(a[0], a[3]), x2 = Math.max(a[0], a[3]), y1 = Math.min(a[1], a[4]), y2 = Math.max(a[1], a[4]), z1 = Math.min(a[2], a[5]), z2 = Math.max(a[2], a[5]);
  const vol = (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1);
  if (vol > 3000000) { console.warn(TAG + " error region too big (" + vol + ", max 3000000)"); return; }
  system.runJob(floatJob(x1, y1, z1, x2, y2, z2, Number.isFinite(a[6]) ? a[6] : 3, `${x1} ${y1} ${z1} ${x2} ${y2} ${z2}`));
});

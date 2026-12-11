// Drain a sealed dome: remove all water (also the water of waterlogged blocks) from the interior of an ellipsoid  (rho = sqrt((r/R)^2 + (h/HH)^2) <= 0.92, h >= 1 above the floor block).
// `scriptevent claude:drain cx floorY cz R HH`   - the chunks must be loaded (ticking area).  Layers are processed top to bottom, every layer completely within one tick.
import { system, world, BlockVolume } from "@minecraft/server";
const TAG = "[CLAUDE-DRAIN]";
function* drainJob(dim, cx, floorY, cz, R, HH) {
  let logged = 0, layers = 0;
  for (let h = HH + 1; h >= 1; h--) {
    const y = floorY + h, rem = 0.92 * 0.92 - (h / HH) * (h / HH);
    if (rem <= 0) continue;
    const rmax = R * Math.sqrt(rem), rows = [], wl = [];
    for (let z = Math.ceil(cz - rmax); z <= Math.floor(cz + rmax); z++) {
      const dz = z - cz, dx = Math.floor(Math.sqrt(Math.max(0, rmax * rmax - dz * dz)));
      rows.push([cx - dx, cx + dx, z]);
      for (let x = cx - dx; x <= cx + dx; x++) {
        const b = dim.getBlock({ x, y, z });
        if (b && b.isWaterlogged) wl.push([x, z, b.permutation]);
      }
    }
    for (const [x, z] of wl) dim.getBlock({ x, y, z }).setType("minecraft:air");           // the liquid layer stays as a plain water block ...
    for (const [x1, x2, z] of rows) dim.fillBlocks(new BlockVolume({ x: x1, y, z }, { x: x2, y, z }), "minecraft:air", { blockFilter: { includeTypes: ["minecraft:water", "minecraft:flowing_water"] } });   // ... and is removed here
    for (const [x, z, perm] of wl) dim.getBlock({ x, y, z }).setPermutation(perm);        // put the (now dry) blocks back
    logged += wl.length; layers++;
    yield;
  }
  console.warn(TAG + " done layers=" + layers + " waterlogged_blocks=" + logged);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:drain") return;
  const a = String(ev.message || "").trim().split(/\s+/).map(Number);
  if (a.length < 5 || a.some((v) => !Number.isFinite(v))) { console.warn(TAG + " usage: claude:drain cx floorY cz R HH"); return; }
  system.runJob(drainJob(world.getDimension("overworld"), a[0], a[1], a[2], a[3], a[4]));
});

// Cylinder variant (the Underworld void): `scriptevent claude:drain2 cx cz R y1 y2` removes water and lava (flowing too) from the cylinder r <= R, layers y2 down to y1, each layer in one tick.
function* drainCyl(dim, cx, cz, R, y1, y2, lava) {
  const types = ["minecraft:water", "minecraft:flowing_water"].concat(lava ? ["minecraft:lava", "minecraft:flowing_lava"] : []);
  let layers = 0;
  for (let y = y2; y >= y1; y--) {
    for (let z = cz - R; z <= cz + R; z++) {
      const dz = z - cz, dx = Math.floor(Math.sqrt(Math.max(0, R * R - dz * dz)));
      try { dim.fillBlocks(new BlockVolume({ x: cx - dx, y, z }, { x: cx + dx, y, z }), "minecraft:air", { blockFilter: { includeTypes: types } }); } catch (e) {}
    }
    layers++;
    yield;
  }
  console.warn(TAG + " cylinder done layers=" + layers);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:drain2") return;
  const a = String(ev.message || "").trim().split(/\s+/).map(Number);
  if (a.length < 5 || a.some((v) => !Number.isFinite(v))) { console.warn(TAG + " usage: claude:drain2 cx cz R y1 y2 [lava 0|1]"); return; }
  system.runJob(drainCyl(world.getDimension("overworld"), a[0], a[1], a[2], a[3], a[4], a[5] === 1));
});

// Box variant: `scriptevent claude:drainbox x1 y1 z1 x2 y2 z2` - water (and waterlogged blocks) out of a cuboid (glass tunnels, the lift shaft), top layer first.
function* drainBox(dim, x1, y1, z1, x2, y2, z2) {
  for (let y = y2; y >= y1; y--) {
    const wl = [];
    for (let x = x1; x <= x2; x++) for (let z = z1; z <= z2; z++) { const b = dim.getBlock({ x, y, z }); if (b && b.isWaterlogged) wl.push([x, z, b.permutation]); }
    for (const [x, z] of wl) dim.getBlock({ x, y, z }).setType("minecraft:air");
    for (let z = z1; z <= z2; z++) dim.fillBlocks(new BlockVolume({ x: x1, y, z }, { x: x2, y, z }), "minecraft:air", { blockFilter: { includeTypes: ["minecraft:water", "minecraft:flowing_water"] } });
    for (const [x, z, perm] of wl) dim.getBlock({ x, y, z }).setPermutation(perm);
    yield;
  }
  console.warn(TAG + " box done " + [x1, y1, z1, x2, y2, z2].join(" "));
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id !== "claude:drainbox") return;
  const a = String(ev.message || "").trim().split(/\s+/).map(Number);
  if (a.length < 6 || a.some((v) => !Number.isFinite(v))) { console.warn(TAG + " usage: claude:drainbox x1 y1 z1 x2 y2 z2"); return; }
  system.runJob(drainBox(world.getDimension("overworld"), Math.min(a[0], a[3]), Math.min(a[1], a[4]), Math.min(a[2], a[5]), Math.max(a[0], a[3]), Math.max(a[1], a[4]), Math.max(a[2], a[5])));
});

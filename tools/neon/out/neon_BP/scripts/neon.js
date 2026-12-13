// Neon add-on runtime: free-play lucky machines (no stakes, only confetti and small prizes) and the fountain show at the Bellagio lake.
//   scriptevent neon:status
import { system, world, ItemStack } from "@minecraft/server";
const TAG = "[NEON]", SYM = ["§cCherry", "§eLemon", "§aClover", "§bDiamond", "§6Bell", "§dStar"], PRIZE = ["minecraft:cookie", "minecraft:golden_carrot", "minecraft:emerald", "minecraft:diamond", "minecraft:gold_ingot", "minecraft:firework_rocket"];
const busy = new Set(); let errors = 0, spins = 0; const guard = (n, f) => { try { f(); } catch (e) { if (errors++ < 20) console.warn(`${TAG} error ${n} ${e}`); } };
const pick = () => Math.floor(Math.random() * SYM.length);
function spin(p, b) {
  if (busy.has(p.id)) return; busy.add(p.id); spins++; const at = b.center(), d = b.dimension, win = Math.random() < 0.4, r = [pick(), pick(), pick()]; if (win) r[1] = r[2] = r[0]; else if (r[0] === r[1] && r[1] === r[2]) r[2] = (r[2] + 1) % SYM.length;
  for (let k = 0; k < 8; k++) system.runTimeout(() => guard("spin", () => {
    if (!p.isValid) { busy.delete(p.id); return; } const s = [0, 1, 2].map((i) => (k >= 3 + i * 2 ? SYM[r[i]] : SYM[pick()])); p.onScreenDisplay.setActionBar(s.join(" §7| ")); p.playSound("random.click", { pitch: 1 + k * 0.1 });
    if (k < 7) return; busy.delete(p.id);
    if (!win) return p.sendMessage("§7No match. It is free, try again!");
    p.playSound("random.levelup"); p.onScreenDisplay.setTitle("§6Winner!", { subtitle: "§fThree times " + SYM[r[0]], fadeInDuration: 2, stayDuration: 30, fadeOutDuration: 8 }); for (let i = 0; i < 12; i++) d.spawnParticle("minecraft:totem_particle", { x: at.x, y: at.y + 1, z: at.z });
    p.getComponent("inventory")?.container?.addItem(new ItemStack(PRIZE[r[0]], 1));
  }), k * 4);
}
// lift: goes to the next lift button in the same column (the player keeps their place relative to the button, so every stop needs the same free space in front)
function ride(p, b) {
  const d = b.dimension, { x, y, z } = b.location, r = d.heightRange, at = (yy) => d.getBlock({ x, y: yy, z })?.typeId === "neon:lift"; let to;
  if (p.isSneaking) { for (let q = y - 1; q >= r.min; q--) if (at(q)) { to = q; break; } } else { for (let q = y + 1; q < Math.min(r.max, y + 120); q++) if (at(q)) { to = q; break; } if (to === undefined) for (let q = Math.max(r.min, y - 200); q < y; q++) if (at(q)) { to = q; break; } }
  if (to === undefined) return p.onScreenDisplay.setActionBar("§7This lift has no other floor here"); const l = p.location;
  p.teleport({ x: l.x, y: l.y + to - y + 0.05, z: l.z }); p.playSound("random.orb"); p.onScreenDisplay.setActionBar(to > y ? "§bGoing up" : "§dGoing down");
}
const last = new Map(), once = (p, f) => { const n = system.currentTick; if (n - (last.get(p.id) ?? -99) < 8) return; last.set(p.id, n); f(); };
system.beforeEvents.startup.subscribe((ev) => {
  ev.blockComponentRegistry.registerCustomComponent("neon:slot", { onPlayerInteract: (e) => { if (e.player) guard("slot", () => spin(e.player, e.block)); } });
  ev.blockComponentRegistry.registerCustomComponent("neon:lift", { onPlayerInteract: (e) => { if (e.player) guard("lift", () => once(e.player, () => ride(e.player, e.block))); } });
});
// fountains: jets of light in changing patterns while somebody is near.  SHOW = [x, y, z, half width, along z?]
const SHOW = [[913, 67, 532, 12, true]];
let t = 0;
system.runInterval(() => {
  t++;
  for (const [x, y, z, w, along] of SHOW) guard("show", () => {
    const d = world.getDimension("overworld"); if (!d.getPlayers({ location: { x, y, z }, maxDistance: 48, closest: 1 }).length) return;
    for (let k = -4; k <= 4; k++) { const h = 3 + 5 * Math.abs(Math.sin(t * 0.09 + k * (t % 400 < 200 ? 0.5 : 1.1))), q = k * w / 4; for (let y1 = 0; y1 < h; y1 += 1.5) d.spawnParticle("minecraft:endrod", { x: x + (along ? 0 : q), y: y + y1, z: z + (along ? q : 0) }); }
  });
}, 5);
system.afterEvents.scriptEventReceive.subscribe((ev) => { if (ev.id === "neon:status") console.warn(`${TAG} spins ${spins} errors ${errors} shows ${SHOW.length}`); }, { namespaces: ["neon"] });
console.warn(`${TAG} ready`);

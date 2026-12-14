// Fun Blocks: flushing toilet, speaker, easy command block, heart link (shared health).  Built by tools/fun/fun_build.py, runs in AtlantisMetro and KidWorld.
//   scriptevent fun:hearts off|hurt|shared      scriptevent fun:status      scriptevent fun:flush|run x y z   (console tests)
import { world, system, GameMode, ItemStack, CommandPermissionLevel } from "@minecraft/server";
import { ActionFormData, ModalFormData } from "@minecraft/server-ui";
const TAG = "[FUN]"; let errs = 0;
const warn = (w, e) => { if (errs++ < 20) console.warn(`${TAG} ${w}: ${e}`); };
const guard = (w, f) => { try { return f(); } catch (e) { warn(w, e); } };
const mid = (b, dy = 0.5) => ({ x: b.location.x + 0.5, y: b.location.y + dy, z: b.location.z + 0.5 });
const keyOf = (b) => `fun:${b.dimension.id.slice(10)}:${b.location.x},${b.location.y},${b.location.z}`;
const getCfg = (b) => { try { return JSON.parse(world.getDynamicProperty(keyOf(b)) ?? "null"); } catch { return null; } };
const setCfg = (b, v) => world.setDynamicProperty(keyOf(b), v ? JSON.stringify(v) : undefined);
const same = (b, id) => { try { return b.isValid && b.typeId === id; } catch { return false; } };
const setState = (b, id, k, v) => { if (same(b, id)) b.setPermutation(b.permutation.withState(k, v)); };
const bar = (p, m) => { try { p.onScreenDisplay.setActionBar(m); } catch {} };
const players = (dim, c, r) => dim.getPlayers({ location: c, maxDistance: r });

// ---------------------------------------------------------------- toilet: tap (or redstone) = flush; items dropped in it go down the drain
function flush(b) {
  if (b.permutation.getState("fun:flush") !== 0) return false;
  const d = b.dimension, c = mid(b, 0.6), step = (n, t, f) => system.runTimeout(() => guard("flush", () => { if (!same(b, "fun:toilet")) return; setState(b, "fun:toilet", "fun:flush", n); f?.(); }), t);
  setState(b, "fun:toilet", "fun:flush", 1);
  d.playSound("random.click", c, { pitch: 0.7 }); d.playSound("bucket.empty_water", c, { pitch: 0.8, volume: 1.2 });
  const splash = (n) => { for (let i = 0; i < n; i++) try { d.spawnParticle("minecraft:water_splash_particle_manual", { x: c.x + (Math.random() - 0.5) * 0.4, y: c.y + 0.1, z: c.z + (Math.random() - 0.5) * 0.4 }); } catch {} };
  splash(10);
  step(2, 8, () => { splash(10); d.playSound("random.splash", c, { pitch: 0.7, volume: 0.6 }); });
  step(3, 16, () => {
    splash(6); let n = 0;
    for (const e of d.getEntities({ type: "minecraft:item", location: c, maxDistance: 1.3 })) { n += e.getComponent("item")?.itemStack?.amount ?? 1; e.remove(); }
    if (n) for (const p of players(d, c, 8)) p.sendMessage(`§b[Toilet]§r ${n} item${n > 1 ? "s" : ""} went down the drain. Bye bye!`);
  });
  step(4, 26, () => d.playSound("random.burp", c, { pitch: 0.5, volume: 0.7 }));
  step(5, 44, () => d.playSound("bucket.fill_water", c, { pitch: 1.2, volume: 0.6 })); step(0, 60);
  return true;
}

// ---------------------------------------------------------------- speaker
const MUSIC = [["Cat", "cat", 185], ["Blocks", "blocks", 345], ["Chirp", "chirp", 185], ["Far", "far", 174], ["Mall", "mall", 197], ["Mellohi", "mellohi", 96], ["Stal", "stal", 150], ["Strad", "strad", 188], ["Ward", "ward", 251], ["Wait", "wait", 238], ["Otherside", "otherside", 195], ["Pigstep", "pigstep", 148], ["Relic", "relic", 218]];
const FX = [["Dragon roar", "mob.enderdragon.growl"], ["Cow", "mob.cow.say"], ["Cat meow", "mob.cat.meow"], ["Pig", "mob.pig.say"], ["Wolf bark", "mob.wolf.bark"], ["Ghast", "mob.ghast.scream"], ["Villager hmm", "mob.villager.idle"], ["Goat horn", "horn.call.0"], ["Level up", "random.levelup"], ["Explosion", "random.explode"], ["Burp", "random.burp"], ["Bell", "block.bell.hit"], ["Thunder", "ambient.weather.thunder"]];
const playing = new Map();                                     // key -> { b, id, until }
function speakerStop(b) {
  const k = keyOf(b), q = playing.get(k); playing.delete(k); guard("speaker", () => setState(b, "fun:speaker", "fun:on", false));
  if (q) for (const p of world.getAllPlayers()) guard("stopsound", () => p.runCommand(`stopsound @s ${q.id}`));
}
function speakerPlay(b, cfg) {
  if (!cfg) return; speakerStop(b); const d = b.dimension, c = mid(b), vol = cfg.vol ?? 3;
  if (cfg.kind === "say") {
    d.playSound("note.pling", c, { volume: vol });
    for (const p of players(d, c, 16 * vol)) { p.sendMessage(`§e[Speaker]§r ${cfg.text}`); guard("title", () => p.onScreenDisplay.setTitle(" ", { subtitle: "§e" + cfg.text, fadeInDuration: 5, stayDuration: 60, fadeOutDuration: 10 })); }
    setState(b, "fun:speaker", "fun:on", true); system.runTimeout(() => guard("speaker", () => setState(b, "fun:speaker", "fun:on", false)), 60); return;
  }
  const music = cfg.kind === "music", m = (music ? MUSIC : FX)[cfg.i]; if (!m) return; const id = music ? "record." + m[1] : m[1];
  d.playSound(id, c, { volume: vol }); setState(b, "fun:speaker", "fun:on", true);
  playing.set(keyOf(b), { b, id, until: system.currentTick + (music ? m[2] * 20 : 50), music, loop: !!cfg.loop, cfg });
}
system.runInterval(() => {
  for (const [k, q] of playing) guard("speaker tick", () => {
    if (!same(q.b, "fun:speaker")) { if (q.b.isValid) speakerStop(q.b); else if (system.currentTick > q.until) playing.delete(k); return; }
    if (system.currentTick >= q.until) { if (q.loop) speakerPlay(q.b, q.cfg); else speakerStop(q.b); return; }
    if (q.music) q.b.dimension.spawnParticle("minecraft:note_particle", mid(q.b, 1.2));
  });
}, 20);
async function speakerForm(p, b) {
  const on = playing.has(keyOf(b)), f = new ActionFormData().title("Speaker").body("What should it play? It remembers your choice: a redstone signal (button, lever) plays it again.");
  f.button("Music"); f.button("Sound effects"); f.button("Say something to everybody"); if (on) f.button("§cStop");
  const r = await f.show(p); if (r.canceled || !same(b, "fun:speaker")) return;
  if (r.selection === 3) return speakerStop(b);
  let cfg;
  if (r.selection === 2) {
    const q = await new ModalFormData().title("Loudspeaker").textField("Message", "Dinner is ready!").slider("Loudness", 1, 6, { defaultValue: 4 }).show(p); if (q.canceled || !String(q.formValues[0]).trim()) return;
    cfg = { kind: "say", text: String(q.formValues[0]).slice(0, 120), vol: q.formValues[1] };
  } else {
    const music = r.selection === 0, q = await new ModalFormData().title(music ? "Music" : "Sound effects").dropdown(music ? "Song" : "Sound", (music ? MUSIC : FX).map((m) => m[0])).slider("Loudness", 1, 6, { defaultValue: 3 }).toggle("Play again and again", { defaultValue: false }).show(p); if (q.canceled) return;
    cfg = { kind: music ? "music" : "fx", i: q.formValues[0], vol: q.formValues[1], loop: q.formValues[2] };
  }
  if (!same(b, "fun:speaker")) return; setCfg(b, cfg); speakerPlay(b, cfg);
}

// ---------------------------------------------------------------- easy command block: pick an action from a list; tap or redstone runs it; sneak + tap = change it.  Typed commands: operators only.
const near = (b, f) => { for (const p of players(b.dimension, mid(b), 24)) guard("action", () => f(p)); };
const mob = (t, n) => (b) => { for (let i = 0; i < n; i++) b.dimension.spawnEntity(t, { x: b.location.x + 0.5 + Math.random() - 0.5, y: b.location.y + 1.1, z: b.location.z + 0.5 + Math.random() - 0.5 }); };
const ACT = [
  ["Fireworks", (b) => { for (let i = 0; i < 6; i++) system.runTimeout(() => guard("fireworks", () => b.dimension.spawnEntity("minecraft:fireworks_rocket", { x: b.location.x + 0.5 + (Math.random() - 0.5) * 6, y: b.location.y + 1.2, z: b.location.z + 0.5 + (Math.random() - 0.5) * 6 })), i * 8); }],
  ["Launch everybody into the air", (b) => near(b, (p) => { p.addEffect("levitation", 30, { amplifier: 18, showParticles: false }); p.addEffect("slow_falling", 300, { showParticles: false }); })],
  ["Super speed (1 minute)", (b) => near(b, (p) => p.addEffect("speed", 1200, { amplifier: 4 }))],
  ["Super jump (1 minute)", (b) => near(b, (p) => { p.addEffect("jump_boost", 1200, { amplifier: 4 }); p.addEffect("slow_falling", 1200, { showParticles: false }); })],
  ["Invisible (1 minute)", (b) => near(b, (p) => p.addEffect("invisibility", 1200, { showParticles: false }))],
  ["Night vision (5 minutes)", (b) => near(b, (p) => p.addEffect("night_vision", 6000, { showParticles: false }))],
  ["Heal everybody", (b) => near(b, (p) => { p.addEffect("instant_health", 1, { amplifier: 4 }); p.addEffect("saturation", 20, { amplifier: 4 }); })],
  ["Make it day", () => world.setTimeOfDay(1000)], ["Make it night", () => world.setTimeOfDay(14000)],
  ["Sunshine", (b) => b.dimension.setWeather("Clear")], ["Rain", (b) => b.dimension.setWeather("Rain")], ["Thunderstorm", (b) => b.dimension.setWeather("Thunder")],
  ["Lightning", (b) => b.dimension.spawnEntity("minecraft:lightning_bolt", { x: b.location.x + 8, y: b.location.y, z: b.location.z + 8 })],
  ["3 chickens", mob("minecraft:chicken", 3)], ["2 cats", mob("minecraft:cat", 2)], ["2 wolves", mob("minecraft:wolf", 2)], ["A horse", mob("minecraft:horse", 1)], ["A villager", mob("minecraft:villager_v2", 1)],
  ["5 TNT", (b) => b.dimension.spawnItem(new ItemStack("minecraft:tnt", 5), mid(b, 1.2))], ["5 cookies", (b) => b.dimension.spawnItem(new ItemStack("minecraft:cookie", 5), mid(b, 1.2))], ["A diamond", (b) => b.dimension.spawnItem(new ItemStack("minecraft:diamond", 1), mid(b, 1.2))],
];
const isOp = (p) => { try { return p.commandPermissionLevel >= CommandPermissionLevel.GameDirectors; } catch { return false; } };
const lastRun = new Map();
function runBlock(b, by) {
  const cfg = getCfg(b), k = keyOf(b), now = system.currentTick; if (!cfg) { if (by) bar(by, "§eSneak and tap to choose what this block does"); return false; }
  if (now - (lastRun.get(k) ?? -99) < 10) return false; lastRun.set(k, now);
  setState(b, "fun:command_block", "fun:on", true); system.runTimeout(() => guard("command", () => setState(b, "fun:command_block", "fun:on", false)), 10); b.dimension.playSound("random.click", mid(b));
  if (cfg.cmd) { const l = b.location, r = guard("typed command", () => b.dimension.runCommand(`execute positioned ${l.x} ${l.y} ${l.z} run ${cfg.cmd}`)); if (by) bar(by, r && r.successCount ? "§aDone" : "§cThat command did not work"); }
  else { guard("action", () => ACT[cfg.i][1](b)); if (by) bar(by, "§a" + ACT[cfg.i][0]); }
  return true;
}
async function commandForm(p, b) {
  const op = isOp(p), cfg = getCfg(b), f = new ModalFormData().title("Easy Command Block").dropdown("What should it do?", ACT.map((a) => a[0]), { defaultValueIndex: cfg?.i ?? 0 });
  if (op) f.textField("Or type your own command (operators only, used instead of the list)", "give @p diamond", { defaultValue: cfg?.cmd ?? "" });
  const r = await f.show(p); if (r.canceled || !same(b, "fun:command_block")) return;
  const text = op ? String(r.formValues[1] ?? "").trim().replace(/^\//, "") : "";
  setCfg(b, text ? { cmd: text } : { i: r.formValues[0] }); p.sendMessage(`§6[Command Block]§r Ready: §a${text || ACT[r.formValues[0]][0]}§r. Tap it or power it with redstone. Sneak and tap to change it.`);
}

// ---------------------------------------------------------------- hearts: off | hurt (a hit on one hurts all) | shared (one health bar for everybody)
const MODES = ["off", "hurt", "shared"], MODE_NAME = { off: "Off: everybody has their own hearts", hurt: "Hurt together: when one gets hurt, all get hurt", shared: "One health bar: hits AND healing are shared" };
let hearts = "off", pool = null, dying = 0;
const seenHp = new Map(), hp = (p) => p.getComponent("minecraft:health");
const linked = () => world.getAllPlayers().filter((p) => { try { const g = p.getGameMode(); return (g === GameMode.Survival || g === GameMode.Adventure) && hp(p).currentValue > 0; } catch { return false; } });
function ouch(p) { guard("ouch", () => { p.dimension.playSound("game.player.hurt", p.location); p.runCommand("camerashake add @s 0.25 0.2 rotational"); }); }
function setHp(p, v) { const h = hp(p); v = Math.min(h.effectiveMax, v); if (v <= 0.01) p.kill(); else h.setCurrentValue(v); }
world.afterEvents.entityHurt.subscribe((ev) => {
  if (hearts !== "hurt" || ev.hurtEntity.typeId !== "minecraft:player" || system.currentTick < dying) return;
  guard("hurt together", () => {
    const src = ev.hurtEntity, all = linked(); if (src.getGameMode() === GameMode.Creative) return;
    for (const p of all) { if (p.id === src.id) continue; const left = hp(p).currentValue - ev.damage; if (left <= 0.01) dying = system.currentTick + 5; setHp(p, left); ouch(p); bar(p, `§c${src.name} got hurt, so you did too!`); }
  });
});
world.afterEvents.entityDie.subscribe((ev) => {
  if (hearts !== "shared" || ev.deadEntity.typeId !== "minecraft:player" || system.currentTick < dying) return;
  dying = system.currentTick + 40; pool = null; seenHp.clear();
  guard("shared death", () => { for (const p of linked()) if (p.id !== ev.deadEntity.id) p.kill(); });
});
system.runInterval(() => {                                     // shared bar: add up what changed for each player since the last look, then give everybody the same value
  if (hearts !== "shared" || system.currentTick < dying) return;
  guard("shared hearts", () => {
    const all = linked(); if (!all.length) { pool = null; return; }
    if (pool === null) pool = Math.min(...all.map((p) => hp(p).currentValue));
    let d = 0; const hurt = new Set();
    for (const p of all) { const last = seenHp.get(p.id); if (last === undefined) continue; const c = hp(p).currentValue - last; if (Math.abs(c) > 0.01) { if (c < 0) { d += c; hurt.add(p.id); } else d = d < 0 ? d + c : Math.max(d, c); } }   // (natural healing of several players at once counts once)
    pool = Math.min(20, pool + d); if (pool <= 0.01) { dying = system.currentTick + 40; pool = null; seenHp.clear(); for (const p of all) p.kill(); return; }
    for (const p of all) { if (Math.abs(hp(p).currentValue - pool) > 0.01) setHp(p, pool); seenHp.set(p.id, Math.min(hp(p).effectiveMax, pool)); if (hurt.size && !hurt.has(p.id)) ouch(p); }
  });
}, 2);
// While hearts are linked, Creative players play in Survival (creative players cannot be hurt; AtlantisMetro puts everybody in Creative at every join).
// They get the tag below and go back to Creative when it is turned off.  Adventure players (Frostfire runs) are left alone.
const WAS_CREATIVE = "fun_hl_creative";
function toSurvival(p) { guard("to survival", () => { if (hearts === "off" || p.getGameMode() !== GameMode.Creative) return; p.addTag(WAS_CREATIVE); p.setGameMode(GameMode.Survival); p.sendMessage("§c[Hearts]§r Heart Link is on, so you play in §eSurvival§r now. You go back to Creative when it is turned off."); }); }
function backToCreative(p) { guard("to creative", () => { if (!p.hasTag(WAS_CREATIVE) || p.getGameMode() !== GameMode.Survival) return; p.removeTag(WAS_CREATIVE); p.setGameMode(GameMode.Creative); p.sendMessage("§c[Hearts]§r Heart Link is off: back to §eCreative§r."); }); }
system.runInterval(() => { if (hearts === "off") for (const p of world.getAllPlayers()) if (p.hasTag(WAS_CREATIVE)) backToCreative(p); }, 40);   // (also catches players back from a Frostfire run)
world.afterEvents.playerSpawn.subscribe((ev) => system.runTimeout(() => { if (ev.player.isValid) toSurvival(ev.player); }, 40));
function setHearts(m, who) {
  if (!MODES.includes(m)) return; hearts = m; pool = null; seenHp.clear(); world.setDynamicProperty("fun_hearts", m); world.sendMessage(`§c[Hearts]§r ${who ? who + " set it to " : ""}§e${MODE_NAME[m]}`); console.warn(`${TAG} hearts ${m}`);
  for (const p of world.getAllPlayers()) m === "off" ? backToCreative(p) : toSurvival(p);
}
function heartLook(b) { const on = hearts !== "off"; if (b.permutation.getState("fun:on") !== on) setState(b, "fun:heart_link", "fun:on", on); }
async function heartForm(p, b) {
  const f = new ActionFormData().title("Heart Link").body("Now: " + MODE_NAME[hearts] + "\n\nWhile it is on, Creative players play in Survival (back to Creative when it is off). Adventure players are linked too."); for (const m of MODES) f.button((m === hearts ? "§2> " : "") + MODE_NAME[m]);
  const r = await f.show(p); if (r.canceled) return; setHearts(MODES[r.selection], p.name); guard("heart block", () => heartLook(b));
}

// ---------------------------------------------------------------- wall weapons: tap = fire where you LOOK; redstone = fire straight ahead of the block
const AHEAD = { north: [0, -1], south: [0, 1], west: [-1, 0], east: [1, 0] };
const shot = (d, id, at, v, owner, spread = 0) => { const e = d.spawnEntity(id, at), q = e.getComponent("minecraft:projectile"); if (q) { if (owner) q.owner = owner; q.shoot(v, { uncertainty: spread }); } else e.applyImpulse(v); return e; };
const WEAPON = {                                               // speed (blocks per tick), pause between shots (ticks), sound, fire(dimension, muzzle, velocity, player)
  tnt_cannon: [1.9, 20, "random.explode", (d, m, v) => shot(d, "minecraft:tnt", m, v)],
  arrow_launcher: [3.2, 8, "random.bow", (d, m, v, p) => { for (let i = 0; i < 6; i++) system.runTimeout(() => guard("arrow", () => shot(d, "minecraft:arrow", m, v, p, 3)), i * 2); }],
  dragon_cannon: [1.6, 25, "mob.enderdragon.growl", (d, m, v, p) => shot(d, "fun:fireball", m, v, p)],
  snow_cannon: [1.8, 8, "random.bow", (d, m, v, p) => { for (let i = 0; i < 10; i++) system.runTimeout(() => guard("snow", () => shot(d, "minecraft:snowball", m, v, p, 5)), i); }],
  wind_cannon: [1.6, 12, "wind_charge.burst", (d, m, v, p) => shot(d, "minecraft:wind_charge_projectile", m, v, p)],
};
const lastShot = new Map();
function fire(b, p) {
  const w = WEAPON[b.typeId.slice(4)], k = keyOf(b), now = system.currentTick; if (!w || now - (lastShot.get(k) ?? -99) < w[1]) return false; lastShot.set(k, now);
  let v; if (p) { v = p.getViewDirection(); } else { const a = AHEAD[b.permutation.getState("minecraft:cardinal_direction")]; v = { x: a[0], y: 0.25, z: a[1] }; }
  if (p && v.y < -0.35) v = { x: v.x, y: -0.35, z: v.z };                                        // (looking down at the cannon itself must not shoot your own feet)
  const n = Math.hypot(v.x, v.y, v.z) || 1, u = { x: v.x / n, y: v.y / n + 0.12, z: v.z / n }, c = mid(b, 1.1), m = { x: c.x + u.x * 1.4, y: c.y + Math.max(0.2, u.y * 1.4), z: c.z + u.z * 1.4 }, d = b.dimension;
  w[3](d, m, { x: u.x * w[0], y: u.y * w[0], z: u.z * w[0] }, p); d.playSound(w[2], c, { volume: 1.2, pitch: 1.3 }); guard("smoke", () => d.spawnParticle("minecraft:large_explosion", m));
  return true;
}
const burst = (ev) => { if (ev.projectile?.typeId !== "fun:fireball") return; const l = ev.location, d = ev.dimension; guard("burst", () => { d.createExplosion(l, 3, { breaksBlocks: true, causesFire: false }); d.spawnParticle("minecraft:dragon_breath_fire", l); for (const e of d.getEntities({ location: l, maxDistance: 5, excludeFamilies: ["inanimate"] })) if (e.typeId !== "minecraft:player") e.setOnFire(6, true); }); };
world.afterEvents.projectileHitBlock.subscribe(burst); world.afterEvents.projectileHitEntity.subscribe(burst);
// blast protection: explosions do not break blocks inside these boxes (kept in the world; scriptevent fun:protect add x1 y1 z1 x2 y2 z2 | clear | list)
let safe = []; const inSafe = (l) => safe.some((s) => l.x >= s[0] && l.x <= s[3] && l.y >= s[1] && l.y <= s[4] && l.z >= s[2] && l.z <= s[5]);
world.beforeEvents.explosion.subscribe((ev) => { if (!safe.length || ev.dimension.id !== "minecraft:overworld") return; guard("protect", () => { const all = ev.getImpactedBlocks(), keep = all.filter((b) => !inSafe(b.location)); if (keep.length !== all.length) ev.setImpactedBlocks(keep); }); });

// ---------------------------------------------------------------- wiring
const form = (f, p, b) => f(p, b).catch((e) => warn("form", e));
const power = new Map();                                       // rising edge only: a lever left on does not repeat
const pulse = (ev, f) => guard("redstone", () => { const k = keyOf(ev.block), was = power.get(k) ?? 0; power.set(k, ev.powerLevel); if (ev.powerLevel > 0 && was === 0) f(ev.block); });
system.beforeEvents.startup.subscribe((ev) => {
  const reg = (n, c) => ev.blockComponentRegistry.registerCustomComponent("fun:" + n, c);
  const gone = (e) => guard("break", () => { world.setDynamicProperty(keyOf(e.block), undefined); power.delete(keyOf(e.block)); });
  reg("toilet", { onPlayerInteract: (e) => guard("toilet", () => flush(e.block)), onRedstoneUpdate: (e) => pulse(e, flush) });
  reg("speaker", { onPlayerInteract: (e) => { if (e.player) form(speakerForm, e.player, e.block); }, onRedstoneUpdate: (e) => pulse(e, (b) => speakerPlay(b, getCfg(b))), onBreak: (e) => { guard("speaker", () => speakerStop(e.block)); gone(e); } });
  reg("command_block", { onPlayerInteract: (e) => { const p = e.player; if (!p) return; if (p.isSneaking || !getCfg(e.block)) form(commandForm, p, e.block); else guard("command", () => runBlock(e.block, p)); }, onRedstoneUpdate: (e) => pulse(e, (b) => runBlock(b)), onBreak: gone });
  for (const n of Object.keys(WEAPON)) reg(n, { onPlayerInteract: (e) => guard("fire", () => fire(e.block, e.player)), onRedstoneUpdate: (e) => pulse(e, (b) => fire(b)), onBreak: gone });
  reg("heart_link", { onPlace: (e) => guard("heart", () => heartLook(e.block)), onTick: (e) => guard("heart", () => heartLook(e.block)), onPlayerInteract: (e) => { if (e.player) form(heartForm, e.player, e.block); } });
});
world.afterEvents.worldLoad.subscribe(() => { const m = world.getDynamicProperty("fun_hearts"); if (MODES.includes(m)) hearts = m; try { safe = JSON.parse(world.getDynamicProperty("fun_safe") ?? "[]"); } catch {} console.warn(`${TAG} ready, hearts ${hearts}, ${ACT.length} actions`); });
world.afterEvents.playerLeave.subscribe((ev) => seenHp.delete(ev.playerId));
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (!ev.id.startsWith("fun:")) return; const c = ev.id.slice(4), a = ev.message.trim().split(/\s+/), at = () => world.getDimension("overworld").getBlock({ x: +a[0], y: +a[1], z: +a[2] });
  guard(ev.id, () => {
    if (c === "hearts") setHearts(a[0]);
    else if (c === "protect") { if (a[0] === "add") safe.push(a.slice(1, 7).map(Number)); else if (a[0] === "clear") safe = []; world.setDynamicProperty("fun_safe", JSON.stringify(safe)); console.warn(`${TAG} protected: ${JSON.stringify(safe)}`); }
    else if (c === "fire") console.warn(`${TAG} fire ${fire(at(), a[3] ? world.getAllPlayers().find((p) => p.name === a[3]) : undefined)}`);
    else if (c === "flush") console.warn(`${TAG} flush ${flush(at())}`);
    else if (c === "set") { setCfg(at(), JSON.parse(a.slice(3).join(" "))); console.warn(`${TAG} set`); }
    else if (c === "run") { const b = at(); if (b.typeId === "fun:speaker") speakerPlay(b, getCfg(b)); else runBlock(b); console.warn(`${TAG} run ${b.typeId}`); }
    else if (c === "status") console.warn(`${TAG} hearts ${hearts} pool ${pool} playing ${playing.size} errors ${errs} players ${world.getAllPlayers().map((p) => p.name + "=" + hp(p)?.currentValue + "/" + p.getGameMode() + (p.hasTag(WAS_CREATIVE) ? "*" : "")).join(" ")}`);
  });
});

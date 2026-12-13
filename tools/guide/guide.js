// Travel Guide: one menu (and the gates and maps of the Grand Hub) that take a player to every place in AtlantisMetro.  Built by tools/guide/guide_build.py; the places are in tools/guide/places.py.
//   /guide:travel  opens the menu, /guide:hub goes to the hub (every player, no cheats needed)
//   console:  scriptevent guide:check [id]   arrival test of every place    guide:signs   writes the gate signs    guide:go <id> <player>    guide:status
import { world, system, ItemStack, CommandPermissionLevel, CustomCommandStatus, DyeColor } from "@minecraft/server";
import { ActionFormData, ModalFormData } from "@minecraft/server-ui";
import { CATS, PLACES, HUB, GATES, MAP, SIGNS } from "./guide_data.js";
const TAG = "[GUIDE]", ITEM = "guide:travel_guide"; let errs = 0, serial = 0;
const warn = (w, e) => { if (errs++ < 30) console.warn(`${TAG} ${w}: ${e}`); };
const guard = (w, f) => { try { return f(); } catch (e) { warn(w, e); } };
const ALL = [...PLACES, HUB], BY = new Map(ALL.map((p) => [p.id, p])), CAT = new Map(CATS.map((c) => [c.key, c]));
const YAW = { S: 0, W: 90, N: 180, E: 270 }, over = () => world.getDimension("overworld");
const wait = (t) => new Promise((r) => system.runTimeout(r, t));
const get = (p, k) => { try { return JSON.parse(p.getDynamicProperty("guide:" + k) ?? "null"); } catch { return null; } };
const put = (p, k, v) => p.setDynamicProperty("guide:" + k, v == null ? undefined : JSON.stringify(v));
const flat = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
const here = (p) => { const l = p.location; return { x: Math.floor(l.x), y: Math.round(l.y), z: Math.floor(l.z), d: p.dimension.id }; };
const nearest = (l, n = 1, max = 1e9) => PLACES.map((q) => [Math.hypot(q.x - l.x, (q.y - l.y) * 1.5, q.z - l.z), q]).filter((a) => a[0] < max).sort((a, b) => a[0] - b[0]).slice(0, n).map((a) => a[1]);
const SOFT = /(^|:)(air|.*water|.*lava|.*_carpet|.*_pressure_plate|.*_button|.*torch|.*lantern|ladder|vine|.*rail|.*_sign|.*_banner|.*candle|short_grass|tall_grass|fern|large_fern|.*bush|.*flower.*|.*tulip|poppy|dandelion|.*daisy|allium|.*orchid|azure_bluet|.*sapling|light_block.*|redstone_wire|lever|trip.*|snow_layer|.*_roots|.*_fungus|.*mushroom|.*_coral.*|kelp|seagrass|.*_trapdoor|.*chain|end_rod|.*lichen|bamboo.*|reeds|.*_lily|lilac|peony|cornflower|petals|leaf_litter)$/;
const open = (b) => !b || b.isAir || b.isLiquid || SOFT.test(b.typeId);              // (Block.isSolid is not part of the stable API)

// ---------------------------------------------------------------- travel
const busy = new Set();
async function travel(p, t, remember = true) {                  // t = { name, x, y, z, look?, d? }
  if (!p.isValid || busy.has(p.id)) return; busy.add(p.id);
  try {
    const from = here(p), car = guard("seat", () => p.getComponent("minecraft:riding")?.entityRidingOn);
    if (car) { guard("seat", () => car.getComponent("minecraft:rideable")?.ejectRider(p)); await wait(3); }
    guard("sound", () => p.playSound("portal.travel", { volume: 0.25, pitch: 1.6 }));
    guard("fade", () => p.camera.fade({ fadeColor: { red: 0.03, green: 0.06, blue: 0.16 }, fadeTime: { fadeInTime: 0.3, holdTime: 0.9, fadeOutTime: 0.8 } }));
    await wait(7); if (!p.isValid) return;
    if (remember) put(p, "back", from); track.delete(p.id);
    const o = { dimension: world.getDimension((t.d ?? "minecraft:overworld").replace("minecraft:", "")), keepVelocity: false }; if (t.look) o.rotation = { x: 0, y: YAW[t.look] };
    p.teleport({ x: t.x + 0.5, y: t.y, z: t.z + 0.5 }, o);
    guard("slow", () => p.addEffect("slow_falling", 60, { showParticles: false })); await wait(22); if (!p.isValid) return;
    guard("land", () => p.onScreenDisplay.setTitle("§e" + t.name, { subtitle: t.sub ?? "", fadeInDuration: 5, stayDuration: 45, fadeOutDuration: 15 })); guard("sound", () => p.playSound("random.levelup", { volume: 0.5, pitch: 1.4 }));
  } catch (e) { warn("travel " + t.name, e); } finally { busy.delete(p.id); }
}
const go = (p, q) => travel(p, { ...q, sub: CAT.get(q.cat)?.title });

// ---------------------------------------------------------------- menus
async function show(f, p) {                                     // after a chat command or a tap the screen can still be busy: try again for a few seconds
  for (let i = 0; i < 25 && p.isValid; i++) { const r = await f.show(p); if (r.canceled && r.cancelationReason === "UserBusy") { await wait(5); continue; } return r; }
  return { canceled: true };
}
const pic = (q) => "textures/guide/p_" + q.id, dist = (p, q) => { const n = Math.round(flat(p.location, q)); return n < 25 ? "here" : `${n} blocks`; };
async function menu(p, list, title, body) {                     // list of [text, picture, action]
  const f = new ActionFormData().title(title); if (body) f.body(body); for (const [t, i] of list) i ? f.button(t, i) : f.button(t);
  const r = await show(f, p); if (!r.canceled) await list[r.selection][2]();
}
async function home(p) {
  const near = p.dimension.id === "minecraft:overworld" ? nearest(p.location, 1, 130)[0] : null, back = get(p, "back"), L = [];
  L.push(["§lGrand Hub§r\nMap, gates to everywhere, trains", "textures/guide/hub", () => go(p, HUB)]);
  for (const c of CATS) L.push([c.title, "textures/guide/cat_" + c.key, () => category(p, c)]);
  L.push(["Surprise me!", "textures/guide/dice", () => { const far = PLACES.filter((q) => flat(q, p.location) > 60); return place(p, far[Math.floor(Math.random() * far.length)], () => home(p)); }]);
  if (back) L.push([`Take me back\nto ${back.name ?? `${back.x}, ${back.y}, ${back.z}`}`, "textures/guide/back", () => travel(p, { ...back, name: "Back again" })]);
  L.push(["My own places", "textures/guide/star", () => mine(p)]);
  if (world.getAllPlayers().length > 1) L.push(["Go to a friend", "textures/guide/friend", () => friends(p)]);
  if (track.has(p.id)) L.push(["Stop the arrow", "textures/guide/arrow", () => { track.delete(p.id); }]);
  await menu(p, L, "Travel Guide", near ? `You are near §e${near.name}§r.\nWhere do you want to go?` : "Where do you want to go?");
}
const category = (p, c) => menu(p, [...PLACES.filter((q) => q.cat === c.key).map((q) => [`${q.name}\n${dist(p, q)}`, pic(q), () => place(p, q, () => category(p, c))]), ["Back", "textures/guide/back", () => home(p)]], c.title);
const place = (p, q, back) => menu(p, [["§lGo there now", "textures/guide/go", () => go(p, q)], ["Show me the way\nAn arrow points to it", "textures/guide/arrow", () => follow(p, q)], ["Back", "textures/guide/back", back]],
  q.name, `${q.text}\n\n§7Position: ${q.x}, ${q.y}, ${q.z}  (${dist(p, q)})\n${q.train ? "By train or ship: " + q.train : "No train goes here yet."}§r`);
async function friends(p) { await menu(p, [...world.getAllPlayers().filter((f) => f.id !== p.id).map((f) => [f.name, "textures/guide/friend", () => { if (f.isValid) return travel(p, { ...here(f), name: f.name }); }]), ["Back", "textures/guide/back", () => home(p)]], "Go to a friend"); }
async function mine(p) {
  const M = get(p, "mine") ?? [], again = () => mine(p);
  const one = (m, i) => menu(p, [["§lGo there now", "textures/guide/go", () => travel(p, m)], ["Show me the way", "textures/guide/arrow", () => follow(p, m)], ["Remove from my list", "textures/guide/cross", () => { M.splice(i, 1); put(p, "mine", M); return again(); }], ["Back", "textures/guide/back", again]], m.name, `Position: ${m.x}, ${m.y}, ${m.z}`);
  const L = M.map((m, i) => [`${m.name}\n${m.x}, ${m.y}, ${m.z}`, "textures/guide/star", () => one(m, i)]);
  if (M.length < 20) L.unshift(["§lSave this spot", "textures/guide/plus", async () => { const l = here(p), r = await show(new ModalFormData().title("Save this spot").textField("Name", "My house"), p); if (r.canceled) return; M.push({ ...l, name: (String(r.formValues[0]).trim() || `Spot ${M.length + 1}`).slice(0, 24) }); put(p, "mine", M); return again(); }]);
  await menu(p, [...L, ["Back", "textures/guide/back", () => home(p)]], "My own places", M.length ? "" : "Save the spot where you stand, then come back to it any time.");
}
const start = (p, f = home) => { if (p?.isValid) f(p).catch((e) => warn("menu", e)); };

// ---------------------------------------------------------------- arrow: the action bar points to a place until the player arrives
const track = new Map(), ARROW = ["↑", "↗", "→", "↘", "↓", "↙", "←", "↖"];
function follow(p, q) { track.set(p.id, q); p.sendMessage(`§e[Guide]§r Follow the arrow to ${q.name}. Open the Guide to stop it.`); }
system.runInterval(() => {
  for (const p of track.size ? world.getAllPlayers() : []) guard("arrow", () => {
    const q = track.get(p.id); if (!q) return; const l = p.location, dx = q.x + 0.5 - l.x, dz = q.z + 0.5 - l.z, n = Math.hypot(dx, dz), up = Math.round(q.y - l.y);
    if (n < 8 && Math.abs(up) < 8) { track.delete(p.id); p.onScreenDisplay.setTitle("§e" + q.name, { subtitle: "You made it!", fadeInDuration: 5, stayDuration: 40, fadeOutDuration: 10 }); return; }
    const a = ((Math.atan2(-dx, dz) * 180 / Math.PI - p.getRotation().y) % 360 + 360) % 360;
    p.onScreenDisplay.setActionBar(`§e${ARROW[Math.round(a / 45) % 8]}§r ${q.name}  ${Math.round(n)} blocks${Math.abs(up) > 10 ? (up > 0 ? `, ${up} up` : `, ${-up} down`) : ""}`);
  });
}, 5);

// ---------------------------------------------------------------- Grand Hub: stand on a gate for a moment = travel
const dwell = new Map();
system.runInterval(() => {
  for (const p of world.getAllPlayers()) guard("gate", () => {
    const l = p.location; let g = null;
    if (p.dimension.id === "minecraft:overworld" && Math.abs(l.x - HUB.x) < 16 && Math.abs(l.y - HUB.y) < 3 && l.z > HUB.z - 6 && l.z < HUB.z + 56) g = GATES.find((g) => l.x >= g.x1 && l.x < g.x2 && l.z >= g.z1 && l.z < g.z2);
    if (!g) { dwell.delete(p.id); return; }
    if (!g.id) { p.onScreenDisplay.setActionBar("§7This gate is for the next new place. Coming soon!"); return; }
    const q = BY.get(g.id), w = dwell.get(p.id), n = w?.g === g ? w.n + 1 : 0; dwell.set(p.id, { g, n }); if (n > 3) return;
    p.onScreenDisplay.setActionBar(`§e${q.name}§r  ${[">", ">>", ">>>", "Go!"][n]}`); guard("tick", () => p.playSound("note.pling", { pitch: 1 + n * 0.2, volume: 0.5 })); if (n === 3) go(p, q);
  });
}, 8);
function mapTap(e) {                                            // tap the wall map = the places closest to that point
  const p = e.player, b = e.block; if (!p) return; const tx = b.permutation.getState("guide:tx"), ty = b.permutation.getState("guide:ty"), f = e.faceLocation ?? { x: 0.5, y: 0.5, z: 0 };
  const u = tx + (1 - f.x), v = ty + (1 - f.y); if (u > MAP.tiles) return start(p);             // the wall faces north: its left edge is east in the world, the picture itself has west on the left
  const at = { x: MAP.x1 + u * MAP.bpt, z: MAP.z1 + v * MAP.bpt }, L = PLACES.map((q) => [flat(q, at), q]).sort((a, c) => a[0] - c[0]).filter((a, i) => i === 0 || (i < 6 && a[0] < 70)).map((a) => a[1]);
  start(p, () => menu(p, [...L.map((q) => [`${q.name}\n${CAT.get(q.cat).title}`, pic(q), () => place(p, q, () => home(p))]), ["All places", "textures/guide/hub", () => home(p)]], "On the map here"));
}

// ---------------------------------------------------------------- the item, the blocks, the commands
const has = (p) => { const c = p.getComponent("minecraft:inventory").container; for (let i = 0; i < c.size; i++) if (c.getItem(i)?.typeId === ITEM) return true; return false; };
function give(p) { if (has(p)) return false; const c = p.getComponent("minecraft:inventory").container; if (!c.emptySlotsCount) return false; c.addItem(new ItemStack(ITEM, 1)); return true; }
const last = new Map(); const once = (p, f) => { const t = system.currentTick; if (t - (last.get(p.id) ?? -99) < 8) return; last.set(p.id, t); f(); };
system.beforeEvents.startup.subscribe((ev) => {
  ev.itemComponentRegistry.registerCustomComponent(ITEM, { onUse: (e) => once(e.source, () => start(e.source)), onUseOn: (e) => { if (!/^guide:/.test(e.block?.typeId ?? "")) once(e.source, () => start(e.source)); } });
  ev.blockComponentRegistry.registerCustomComponent("guide:map", { onPlayerInteract: (e) => guard("map", () => once(e.player, () => mapTap(e))) });
  ev.blockComponentRegistry.registerCustomComponent("guide:desk", { onPlayerInteract: (e) => guard("desk", () => once(e.player, () => { if (give(e.player)) e.player.sendMessage("§e[Guide]§r Here is your own Travel Guide. Use it anywhere."); start(e.player); })) });
  const cmd = (name, description, f) => ev.customCommandRegistry.registerCommand({ name, description, permissionLevel: CommandPermissionLevel.Any, cheatsRequired: false }, (o) => { const p = o.sourceEntity; if (p?.typeId !== "minecraft:player") return { status: CustomCommandStatus.Failure }; system.run(() => guard(name, () => f(p))); return { status: CustomCommandStatus.Success }; });
  cmd("guide:travel", "Open the Travel Guide", (p) => { give(p); start(p); }); cmd("guide:hub", "Go to the Grand Hub", (p) => go(p, HUB));
});
world.afterEvents.playerSpawn.subscribe((ev) => { if (ev.initialSpawn) system.runTimeout(() => guard("give", () => { if (ev.player.isValid && give(ev.player)) ev.player.sendMessage("§e[Guide]§r You have a Travel Guide now. Hold it and use it to go anywhere."); }), 60); });
world.afterEvents.playerLeave.subscribe((ev) => { for (const m of [track, dwell, last, busy]) m.delete(ev.playerId); });

// ---------------------------------------------------------------- console jobs
async function loaded(d, x, z, name, f, r = 8) {
  name += ++serial;                                                // a fresh name every time: adding an area under a name that was just removed is silently lost
  d.runCommand(`tickingarea add ${x - r} 0 ${z - r} ${x + r} 0 ${z + r} ${name} true`);
  try { for (let i = 0; i < 60 && [-r, 0, r].some((a) => [-r, 0, r].some((b) => !d.isChunkLoaded({ x: x + a, y: 64, z: z + b }))); i++) await wait(10); await wait(6); for (let i = 0; i < 40 && !d.getBlock({ x, y: 64, z }); i++) await wait(10); return await f(); } finally { d.runCommand(`tickingarea remove ${name}`); }
}
async function check(only) {
  const d = over(); let bad = 0;
  for (const q of ALL) if (!only || q.id === only) await loaded(d, q.x, q.z, "guidechk", () => {
    const at = (x, y, z) => d.getBlock({ x, y, z }), n = (b) => b?.typeId.replace("minecraft:", "") ?? "?";
    const fine = (x, y, z) => { const f = at(x, y - 1, z), a = at(x, y, z), h = at(x, y + 1, z); if (!f || open(f) || /fence|wall$|bars|cactus|pane/.test(f.typeId) || !open(a) || !open(h) || a.isLiquid || h.isLiquid || /sign|chain|lantern|coral|bush/.test(a.typeId)) return false;
      for (let i = -1; i < 2; i++) for (let k = -1; k < 2; k++) for (let j = -1; j < 1; j++) if (/lava|fire|magma|cactus/.test(n(at(x + i, y + j, z + k)))) return false; return true; };
    const roomy = (x, y, z) => { let c = 0; for (let i = -1; i < 2; i++) for (let k = -1; k < 2; k++) if (open(at(x + i, y, z + k)) && open(at(x + i, y + 1, z + k)) && !open(at(x + i, y - 1, z + k))) c++; return c; };
    const look = (x, y, z, v) => { let s = 0; while (s < 12 && open(at(x + v[0] * (s + 1), y + 1, z + v[1] * (s + 1)))) s++; return s; }, V = { S: [0, 1], N: [0, -1], E: [1, 0], W: [-1, 0] }, ok = fine(q.x, q.y, q.z), c = roomy(q.x, q.y, q.z), s = look(q.x, q.y, q.z, V[q.look]);
    let hint = ""; if (!ok || c < 6 || s < 4) {                       // propose the closest better spot
      let best = null; for (let x = q.x - 7; x <= q.x + 7; x++) for (let z = q.z - 7; z <= q.z + 7; z++) for (let y = q.y - 4; y <= q.y + 6; y++) if (fine(x, y, z) && roomy(x, y, z) >= 8) { const w = Math.hypot(x - q.x, (y - q.y) * 2, z - q.z); if (!best || w < best[0]) best = [w, x, y, z]; }
      if (best) hint = ` -> ${best.slice(1).join(" ")} views ${Object.entries(V).map(([k, v]) => k + look(best[1], best[2], best[3], v)).join(" ")}`; }
    if (!ok) bad++; console.warn(`${TAG} check ${ok ? "ok " : "BAD"} ${q.id} ${q.x} ${q.y} ${q.z} floor=${n(at(q.x, q.y - 1, q.z))} feet=${n(at(q.x, q.y, q.z))} head=${n(at(q.x, q.y + 1, q.z))} room=${c}/9 view=${q.look}${s}${hint}`);
  }, 16);
  console.warn(`${TAG} check done, ${bad} bad`);
}
async function signs() {
  const d = over(); let n = 0, miss = 0;
  for (const z of new Set(SIGNS.map((s) => s.z >> 4))) await loaded(d, HUB.x, z * 16 + 8, "guidesgn", () => { for (const s of SIGNS.filter((s) => s.z >> 4 === z)) guard("sign", () => {
    const c = d.getBlock(s)?.getComponent("minecraft:sign"); if (!c) { miss++; return; } c.setWaxed(false); c.setText(s.text); c.setTextDyeColor(DyeColor[s.color ?? "White"]); c.setWaxed(true); n++; }); }, 24);
  console.warn(`${TAG} signs done: ${n} written, ${miss} missing`);
}
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (!ev.id.startsWith("guide:")) return; const c = ev.id.slice(6), a = ev.message.trim().split(/\s+/);
  guard(ev.id, () => {
    if (c === "check") check(a[0]).catch((e) => warn("check", e)); else if (c === "signs") signs().catch((e) => warn("signs", e));
    else if (c === "go") { const p = world.getAllPlayers().find((p) => p.name === a.slice(1).join(" ")); if (p && BY.has(a[0])) go(p, BY.get(a[0])); else console.warn(`${TAG} no such player or place`); }
    else if (c === "menu" || c === "way") {                         // guide:menu <player> <home|mine|friends|category|place id>    guide:way <player> <place id>
      const p = world.getAllPlayers().find((p) => p.name === a[0]), q = BY.get(a[1]); if (!p) return; if (c === "way") return follow(p, q);
      start(p, CAT.has(a[1]) ? () => category(p, CAT.get(a[1])) : q ? () => place(p, q, () => home(p)) : { mine, friends }[a[1]] ?? home); console.warn(`${TAG} menu ${a[1]} for ${a[0]}`); }
    else if (c === "status") console.warn(`${TAG} places ${PLACES.length} gates ${GATES.filter((g) => g.id).length}/${GATES.length} errors ${errs} players ${world.getAllPlayers().map((p) => `${p.name}@${JSON.stringify(here(p))} guide=${has(p)}`).join(" ")}`);
  });
});
world.afterEvents.worldLoad.subscribe(() => console.warn(`${TAG} ready, ${PLACES.length} places, ${GATES.length} gates`));

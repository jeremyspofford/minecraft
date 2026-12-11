// Boom TNT: 15 custom TNT kinds. Light with flint and steel / fire charge / burning arrow, or blow up nearby.
// Kinds: 1 lightning, 2 fire, 3 mega, 4 frost, 5 chicken, 6 jump, 7 cluster (0 = vanilla TNT, not handled here).
import { world, system, EquipmentSlot, GameMode } from "@minecraft/server";

const KINDS = ["regular", "lightning", "fire", "mega", "frost", "chicken", "jump", "cluster",
  "confetti", "garden", "glow", "bubble", "smoke", "frog", "healing", "speed"];
const ID2KIND = {};
KINDS.forEach((k, i) => { if (i) ID2KIND[`boom:${k}_tnt`] = i; });

const FUSE = 80;            // ticks, same as vanilla TNT
const MAX_ACTIVE = 48;      // lit custom TNT at once; the rest waits in the queue (keeps chain reactions from freezing the server)
const MAX_QUEUE = 6000;
const active = new Map();   // entity id -> { e, end }
const queue = [];           // { dim, loc, kind, fuse }
let tick = 0;

function tntAllowed() { try { return world.gameRules.tntExplodes !== false; } catch { return true; } }

function spawnPrimed(dim, loc, kind, fuse) {
  let e;
  try { e = dim.spawnEntity("boom:primed_tnt", { x: loc.x + 0.5, y: loc.y, z: loc.z + 0.5 }); } catch { return false; }
  try { e.setProperty("boom:kind", kind); } catch {}
  active.set(e.id, { e, end: tick + fuse });
  try { dim.playSound("random.fuse", e.location); } catch {}
  return true;
}

function prime(dim, loc, kind, fuse = FUSE) {
  if (!tntAllowed()) return;
  if (active.size >= MAX_ACTIVE) { if (queue.length < MAX_QUEUE) queue.push({ dim, loc, kind, fuse }); return; }
  spawnPrimed(dim, loc, kind, fuse);
}

function near(dim, loc, r, opts = {}) {
  try { return dim.getEntities({ location: loc, maxDistance: r, ...opts }); } catch { return []; }
}

function freeze(dim, c, r) {
  const cx = Math.floor(c.x), cy = Math.floor(c.y), cz = Math.floor(c.z);
  for (let dx = -r; dx <= r; dx++) for (let dy = -r; dy <= r; dy++) for (let dz = -r; dz <= r; dz++) {
    if (dx * dx + dy * dy + dz * dz > r * r) continue;
    let b; try { b = dim.getBlock({ x: cx + dx, y: cy + dy, z: cz + dz }); } catch { continue; }
    if (!b) continue;
    const id = b.typeId;
    try {
      if (id === "minecraft:water" || id === "minecraft:flowing_water") b.setType("minecraft:ice");
      else if (id === "minecraft:lava") b.setType("minecraft:obsidian");
      else if (id === "minecraft:flowing_lava") b.setType("minecraft:cobblestone");
      else if (id === "minecraft:fire") b.setType("minecraft:air");
      else if (id === "minecraft:air") {
        const below = b.below();
        if (below && !below.isAir && !below.isLiquid && below.typeId !== "minecraft:snow_layer" && below.typeId !== "minecraft:ice")
          b.setType("minecraft:snow_layer");
      }
    } catch {}
  }
  for (const m of near(dim, c, r + 1)) {
    if (m.typeId === "boom:primed_tnt") continue;
    try { m.addEffect("slowness", 200, { amplifier: 2 }); m.extinguishFire?.(); } catch {}
  }
}

function affectPlayers(dim, loc, effect, duration, amplifier = 0) {
  for (const player of near(dim, loc, 10, { type: "minecraft:player" })) {
    try { player.addEffect(effect, duration, { amplifier }); } catch {}
  }
}

function scatterParticles(dim, loc, particle, count) {
  for (let i = 0; i < count; i++) {
    try {
      dim.spawnParticle(particle, {
        x: loc.x + (Math.random() - 0.5) * 8,
        y: loc.y + Math.random() * 4,
        z: loc.z + (Math.random() - 0.5) * 8,
      });
    } catch {}
  }
}

function decorateGround(dim, loc, palette) {
  const x = Math.floor(loc.x), y = Math.floor(loc.y), z = Math.floor(loc.z);
  for (let i = 0; i < 20; i++) {
    const dx = Math.floor(Math.random() * 11) - 5;
    const dz = Math.floor(Math.random() * 11) - 5;
    for (let dy = 1; dy >= -2; dy--) {
      try {
        const block = dim.getBlock({ x: x + dx, y: y + dy, z: z + dz });
        if (!block?.isAir) continue;
        const support = block.below();
        if (!support || !["minecraft:grass_block", "minecraft:dirt"].includes(support.typeId)) continue;
        block.setType(palette[i % palette.length]);
        break;
      } catch {}
    }
  }
}

function explode(rec) {
  const e = rec.e;
  let dim, loc, kind;
  try { dim = e.dimension; loc = e.location; kind = e.getProperty("boom:kind"); e.remove(); } catch { return; }
  if (!tntAllowed()) return;
  const ex = (r, o = {}) => { try { dim.createExplosion(loc, r, { breaksBlocks: true, ...o }); } catch {} };
  const puff = () => {
    try { dim.spawnParticle("minecraft:huge_explosion_emitter", loc); dim.playSound("random.explode", loc); } catch {}
  };
  switch (kind) {
    case 1: // lightning
      ex(3);
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        try { dim.spawnEntity("minecraft:lightning_bolt", { x: loc.x + Math.cos(a) * 5, y: loc.y, z: loc.z + Math.sin(a) * 5 }); } catch {}
      }
      try { dim.spawnEntity("minecraft:lightning_bolt", loc); } catch {}
      break;
    case 2: ex(4, { causesFire: true }); break;          // fire
    case 3: ex(8); break;                                  // mega
    case 4: ex(2, { breaksBlocks: false }); freeze(dim, loc, 6); break; // frost
    case 5: {                                              // chicken (harmless)
      puff();
      const have = near(dim, loc, 48, { type: "minecraft:chicken" }).length;
      for (let i = 0; i < 6 && have + i < 60; i++) {
        try { dim.spawnEntity("minecraft:chicken", { x: loc.x + Math.random() * 2 - 1, y: loc.y + 0.5, z: loc.z + Math.random() * 2 - 1 }); } catch {}
      }
      break;
    }
    case 6: {                                              // jump (harmless): launches everything nearby
      puff();
      for (const m of near(dim, loc, 7)) {
        if (m.typeId === "boom:primed_tnt" || m.typeId === "minecraft:item") continue;
        const dx = m.location.x - loc.x, dz = m.location.z - loc.z, d = Math.max(0.5, Math.hypot(dx, dz));
        try { m.applyKnockback({ x: (dx / d) * 0.6, z: (dz / d) * 0.6 }, 2.2); } catch {}
        try { m.addEffect("slow_falling", 300, { amplifier: 0, showParticles: false }); } catch {}
      }
      break;
    }
    case 7: {                                              // cluster: throws mini TNT around
      ex(2);
      if (queue.length === 0 && active.size < 16) {
        for (let i = 0; i < 6; i++) {
          const a = (i / 6) * Math.PI * 2;
          try {
            const t = dim.spawnEntity("minecraft:tnt", { x: loc.x, y: loc.y + 1, z: loc.z });
            t.applyImpulse({ x: Math.cos(a) * 0.45, y: 0.55, z: Math.sin(a) * 0.45 });
          } catch {}
        }
      }
      break;
    }
    case 8: // Confetti showers particles and plays a chime.
      scatterParticles(dim, loc, "minecraft:villager_happy", 24);
      try { dim.playSound("random.levelup", loc); } catch {}
      break;
    case 9: // Garden plants flowers on open grass and dirt.
      decorateGround(dim, loc, ["minecraft:dandelion", "minecraft:poppy", "minecraft:azure_bluet"]);
      break;
    case 10: // Glow leaves a trail of light blocks on the ground.
      decorateGround(dim, loc, ["minecraft:glowstone"]);
      break;
    case 11: // Bubble gives nearby players water breathing.
      scatterParticles(dim, loc, "minecraft:water_splash_particle", 20);
      affectPlayers(dim, loc, "water_breathing", 900);
      break;
    case 12: // Smoke makes a cloud and conceals nearby players.
      scatterParticles(dim, loc, "minecraft:basic_smoke_particle", 30);
      affectPlayers(dim, loc, "invisibility", 240);
      break;
    case 13: { // Frog spawns a small group of frogs, with a local cap.
      puff();
      const count = near(dim, loc, 32, { type: "minecraft:frog" }).length;
      for (let i = 0; i < Math.min(4, 16 - count); i++) {
        try { dim.spawnEntity("minecraft:frog", { x: loc.x + i - 1.5, y: loc.y + 1, z: loc.z }); } catch {}
      }
      break;
    }
    case 14:
      scatterParticles(dim, loc, "minecraft:heart_particle", 12);
      affectPlayers(dim, loc, "regeneration", 200);
      break;
    case 15:
      scatterParticles(dim, loc, "minecraft:villager_happy", 12);
      affectPlayers(dim, loc, "speed", 400, 2);
      break;
    default: ex(4);
  }
}

// ---- main loop
system.runInterval(() => {
  tick++;
  for (const [id, rec] of active) {
    if (!rec.e.isValid) { active.delete(id); continue; }   // unloaded: picked up again by entityLoad
    if (tick >= rec.end) { active.delete(id); explode(rec); }
  }
  while (active.size < MAX_ACTIVE && queue.length) {
    const p = queue.shift();
    if (tntAllowed()) spawnPrimed(p.dim, p.loc, p.kind, p.fuse);
  }
}, 1);

// ---- ways to light it
system.beforeEvents.startup.subscribe(({ blockComponentRegistry }) => {
  blockComponentRegistry.registerCustomComponent("boom:tnt", {
    onPlayerInteract({ block, player, dimension }) {
      if (!player) return;
      const eq = player.getComponent("minecraft:equippable");
      const item = eq?.getEquipment(EquipmentSlot.Mainhand);
      if (!item || (item.typeId !== "minecraft:flint_and_steel" && item.typeId !== "minecraft:fire_charge")) return;
      const kind = ID2KIND[block.typeId];
      const loc = { ...block.location };
      system.run(() => {
        try { dimension.getBlock(loc)?.setType("minecraft:air"); } catch {}
        prime(dimension, loc, kind);
        if (player.getGameMode() === GameMode.Creative) return;
        try {
          if (item.typeId === "minecraft:fire_charge") {
            if (item.amount > 1) { item.amount -= 1; eq.setEquipment(EquipmentSlot.Mainhand, item); }
            else eq.setEquipment(EquipmentSlot.Mainhand, undefined);
          } else {
            const d = item.getComponent("minecraft:durability");
            if (d) {
              if (d.damage + 1 >= d.maxDurability) eq.setEquipment(EquipmentSlot.Mainhand, undefined);
              else { d.damage += 1; eq.setEquipment(EquipmentSlot.Mainhand, item); }
            }
          }
        } catch {}
      });
    },
  });
});

// chain reactions: any explosion (vanilla TNT, creepers, our own) lights custom TNT it destroys
world.afterEvents.blockExplode.subscribe((ev) => {
  const kind = ID2KIND[ev.explodedBlockPermutation?.type?.id];
  if (kind) prime(ev.dimension, { ...ev.block.location }, kind, 10 + Math.floor(Math.random() * 20));
});

// burning arrows
world.afterEvents.projectileHitBlock.subscribe((ev) => {
  try {
    const b = ev.getBlockHit().block;
    const kind = ID2KIND[b.typeId];
    if (!kind || !ev.projectile?.getComponent("minecraft:onfire")) return;
    const loc = { ...b.location };
    b.setType("minecraft:air");
    prime(ev.dimension, loc, kind);
  } catch {}
});

// lit TNT that was unloaded (or left over from a restart) goes off shortly after it loads again
function adopt(e) {
  if (e?.typeId === "boom:primed_tnt" && !active.has(e.id)) active.set(e.id, { e, end: tick + 40 });
}
world.afterEvents.entityLoad.subscribe((ev) => adopt(ev.entity));
system.run(() => {
  for (const d of ["overworld", "nether", "the_end"]) {
    try { for (const e of world.getDimension(d).getEntities({ type: "boom:primed_tnt" })) adopt(e); } catch {}
  }
});

// test hook (console): scriptevent boom:light <kind> <x> <y> <z>
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (ev.id === "boom:light") {
    const a = ev.message.trim().split(/\s+/).map(Number);
    prime(world.getDimension("overworld"), { x: a[1], y: a[2], z: a[3] }, a[0], 20);
    console.warn(`[BOOM] lit kind=${a[0]} at ${a[1]} ${a[2]} ${a[3]}`);
  } else if (ev.id === "boom:stat") {
    console.warn(`[BOOM] active=${active.size} queue=${queue.length}`);
  }
});

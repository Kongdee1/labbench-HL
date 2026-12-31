// Public development pairs. Both routes see the same draw and independently reset inventory.
import { config, plan } from './engine.js';
import { aspiration, hydraulics } from './flow.js';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
const seed = 521412;
let state = seed;
const random = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 2 ** 32;
const heads = ['air', 'pd'];
const base = config(2);
const digits = (x) => Number(x.toFixed(5));
function measure(c, head, noise = {}) {
  const r = plan({ ...c, head }, undefined, noise);
  const { cup, waste, tipWaste, load, src, spill } = r.final;
  assert.ok(Math.abs(src + cup + waste + load + spill - r.initial) < 1e-6);
  const seconds = (...kinds) =>
    r.events.filter((e) => kinds.includes(e.kind)).reduce((n, e) => n + e.b.t - e.a.t, 0);
  const strokes = r.events.filter((e) => e.kind === 'sample').map((e) => e.command_uL);
  assert.ok(strokes.reduce((x, y) => x + y, 0) <= 1000.00001);
  return {
    ok: r.ok,
    accepted: r.accepted,
    reason: r.reason,
    error_mg: cup - c.target,
    discard_mg: waste + spill,
    film_mg: tipWaste,
    held_mg: load,
    time_s: r.end,
    move_s: seconds('move'),
    draw_s: seconds('sample', 'settle'),
    dose_s: seconds('dose'),
    strokes_uL: strokes,
    commands_uL: r.events.filter((e) => e.kind === 'dose').map((e) => e.command_uL),
  };
}
function stats(rows) {
  const n = rows.length;
  assert.ok(n > 1);
  const bias = rows.reduce((sum, r) => sum + r.error_mg, 0) / n;
  const mean = (f) => digits(rows.reduce((s, r) => s + f(r), 0) / n);
  const errors = rows.map((r) => Math.abs(r.error_mg)).sort((a, b) => a - b);
  return {
    n,
    bias_mg: digits(bias),
    sd_mg: digits(Math.sqrt(rows.reduce((sum, r) => sum + (r.error_mg - bias) ** 2, 0) / (n - 1))),
    mae_mg: mean((r) => Math.abs(r.error_mg)),
    p95_abs_mg: digits(errors[Math.ceil(0.95 * n) - 1]),
    discard_mg: mean((r) => r.discard_mg),
    film_mg: mean((r) => r.film_mg),
    time_s: mean((r) => r.time_s),
    move_s: mean((r) => r.move_s),
    draw_s: mean((r) => r.draw_s),
    dose_s: mean((r) => r.dose_s),
    sub100: rows.filter((r) => [...r.strokes_uL, ...r.commands_uL].some((x) => x < 100)).length,
  };
}
function cohort(pairs) {
  const both = pairs.filter((row) => heads.every((h) => row[h].ok));
  const group = { pairs: pairs.length, both: both.length };
  for (const h of heads) {
    const rejected = pairs.map((pair) => pair[h]).filter((r) => !r.accepted);
    const reasons = {};
    for (const r of rejected) reasons[r.reason] = (reasons[r.reason] ?? 0) + 1;
    group[h] = {
      rejected: rejected.length,
      reasons,
      false_release: pairs.filter((p) => p[h].accepted && !p[h].ok).length,
      paired: stats(both.map((p) => p[h])),
    };
  }
  return group;
}
const viscosities = [100, 500, 1000, 1412, 2000],
  volumes = [150, 250, 400, 600, 900];
const samples = [];
function simulate(c, reps, main) {
  for (let i = 0; i < reps; i++) {
    const noise = {
      fill: 0.96 + 0.04 * random(),
      flow: 0.96 + 0.08 * random(),
      wetting: 0.7 + 0.6 * random(),
      tool: 0.18,
      fine: 0.03,
      phase: 2 * Math.PI * random(),
    };
    samples.push({
      main,
      prop: c.prop,
      target: c.target,
      i,
      noise,
      air: measure(c, 'air', noise),
      pd: measure(c, 'pd', noise),
    });
  }
}
simulate(base, 500, true);
for (const prop of viscosities)
  for (const vol of volumes) simulate({ ...base, target: vol * base.rho, prop }, 100, false);
const grid = samples.filter((r) => !r.main);
const nominal = [];
for (const vol of [100, 250, 500, 900, 1000])
  for (const head of heads) {
    // Entire collected mobile volume discharged once; no trim, reserve or feedback.
    const h = hydraulics(base, head === 'pd'),
      a = aspiration(vol, h);
    const collected = (vol - a.remainder) * base.rho,
      film = collected * h.film;
    nominal.push({
      vol,
      head,
      error_mg: digits(collected - film - vol * base.rho),
      film_mg: digits(film),
      draw_s: digits(a.duration + a.hold),
    });
  }
const primary = samples.filter((r) => r.main);
const vary = (extra) =>
  cohort(primary.map((p) => ({ ...p, pd: measure(base, 'pd', { ...p.noise, ...extra }) }))).pd;
const result = {
  node: process.version,
  sha256: Object.fromEntries(
    ['compare.mjs', 'engine.js', 'flow.js', 'policy.js', '../v4/engine.js'].map((f) => [
      f,
      createHash('sha256').update(readFileSync(f)).digest('hex'),
    ]),
  ),
  seed,
  base,
  viscosities,
  volumes,
  reference: { air: measure(base, 'air'), pd: measure(base, 'pd') },
  sensitivity: {
    pd_air_bore: measure(base, 'pd', { geometry: { bore: 0.9 } }),
    pd_common_gain: measure(base, 'pd', { lagScale: 1 }),
    pd_half_film: measure(base, 'pd', { wetting: 0.5 }),
    pd_double_film: measure(base, 'pd', { wetting: 2 }),
  },
  pairedSensitivity: {
    air_bore: vary({ geometry: { bore: 0.9 } }),
    common_gain: vary({ lagScale: 1 }),
    common_compliance: vary({ geometry: { compliance: 2.5 } }),
  },
  glycerol: cohort(primary),
  grid: cohort(grid),
  byViscosity: viscosities.map((prop) => ({ prop, ...cohort(grid.filter((r) => r.prop === prop)) })),
  nominal,
  failures: samples.filter((r) => !r.air.ok || !r.pd.ok),
};
console.log(JSON.stringify(result, null, 2));

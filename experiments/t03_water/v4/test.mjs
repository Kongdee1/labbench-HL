import assert from 'node:assert/strict';
import {
  plan,
  config,
  validate,
  sample,
  media,
  rim,
  tubeHeight,
  tubeVolume,
  S,
  T,
  W,
  HIGH,
  sourceLevel,
} from './engine.js';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
const hash = createHash('sha256').update(readFileSync('engine.js')).digest('hex');
const defaults = [],
  checks = [];
const xy = (p, c) => assert.deepEqual(p.slice(0, 2), c);
function check(c, grid = false) {
  const run = plan(c),
    powder = media[c.id].powder;
  assert.ok(run.ok, JSON.stringify(c));
  assert.equal(run.final.load, 0);
  assert.ok(Math.abs(run.final.cup - c.target) <= run.tolerance + 1e-10);
  for (const { kind, a, b } of run.events) {
    assert.ok(b.t > a.t);
    for (const [lo, hi] of [
      [a, b],
      [b, a],
    ]) {
      assert.ok(lo.pos.every((q, i) => q >= 0 && q <= [300, 300, 180][i]));
      if (lo.pos[0] !== hi.pos[0] || lo.pos[1] !== hi.pos[1]) assert.ok(lo.pos[2] >= HIGH);
    }
    if (kind === 'move') {
      const d = Math.hypot(...a.pos.map((v, i) => v - b.pos[i])),
        dt = b.t - a.t;
      assert.ok((1.875 * d) / dt <= (a.pos[2] === b.pos[2] ? 260 : 150) + 1e-9);
      assert.ok((5.78 * d) / dt ** 2 <= 800 + 1e-9);
    }
    if (kind === 'sample') {
      xy(a.pos, S);
      assert.ok(a.pos[2] < sourceLevel(b.src / c.rho) && a.pos[2] > 52);
      assert.ok(b.load > 0 && a.load === 0);
    }
    if (kind === 'dose') {
      xy(a.pos, T);
      assert.ok(a.pos[2] >= rim(c.tube));
      assert.ok(b.cup > a.cup);
    }
    if (kind === 'discard') {
      xy(a.pos, W);
      assert.ok(b.waste > a.waste);
    }
    for (let j = 0; j <= 10; j++) {
      const s = sample(run, a.t + ((b.t - a.t) * j) / 10);
      assert.ok(Math.abs(s.src + s.load + s.cup + s.waste - run.initial) < 1e-7);
      assert.ok(s.load / c.rho <= 1000.001 && Math.min(s.src, s.load, s.cup, s.waste) >= -1e-9);
      assert.ok(s.cup / c.rho <= (c.tube ? 1500 : 50000));
    }
  }
  if (grid) return;
  const result = {
    name: media[c.id].name,
    ...c,
    trips: run.trips,
    doses: run.doses,
    net_mg: run.final.cup,
    display_mg: run.final.reading,
    waste_mg: +run.final.waste.toFixed(3),
    seconds: +run.end.toFixed(3),
  };
  checks.push(result);
  if (c.target === 500 && c.tube === !powder) {
    const frames = [];
    for (let k = 0; k <= Math.ceil(run.end * 100); k++) {
      const s = sample(run, k / 100);
      frames.push([...s.pos, s.load / c.rho]);
    }
    defaults.push({ name: result.name, powder, tube: c.tube, frames });
  }
}
for (let id = 0; id < 6; id++)
  for (let target of [100, 250, 500, 750, 1000, 1200, 2000])
    for (const tube of [true, false]) {
      const c = { ...config(id), target, tube };
      const invalid = tube && (id >= 3 || target / c.rho > 1200);
      assert.equal(!!validate(c), invalid);
      if (!invalid) check(c);
    }
for (const c of [
  { rho: 0 },
  { target: NaN },
  { target: 2001 },
  { prop: 3000 },
  { rho: 0.3, target: 800 },
]) {
  assert.throws(() => plan({ ...config(0), ...c }));
}
for (let v = 0; v <= 1500; v += 10) assert.ok(Math.abs(tubeVolume(tubeHeight(v)) - v) < 0.001);
assert.ok(plan({ ...config(0), prop: 900 }).end > plan(config(0)).end);
assert.ok(plan({ ...config(0), target: 1000, rho: 0.9 }).trips >= 2);
const grid = {
  density: [0.2, 0.25, 0.7, 0.998, 1.25, 1.6, 2.5],
  liquid: [0.5, 5, 100, 500, 1000, 2000],
  powder: [0.1, 0.5, 0.8, 1],
  mg: [100, 250, 500, 750, 1000, 1200, 2000],
  passed: 0,
};
for (const id of [0, 3])
  for (const rho of grid.density)
    for (const prop of id ? grid.powder : grid.liquid)
      for (const target of grid.mg)
        for (const tube of [true, false]) {
          const c = { id, rho, prop, target, tube };
          if (validate(c)) continue;
          check(c, true);
          grid.passed++;
        }
assert.equal(grid.passed, 676);
console.log(
  JSON.stringify(
    process.argv.includes('--traces') ? { S, T, W, defaults } : { engine_sha256: hash, grid, checks },
    null,
    process.argv.includes('--traces') ? 0 : 2,
  ),
);

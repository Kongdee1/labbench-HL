import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { plan as v4 } from '../v4/engine.js';
import {
  config,
  plan,
  inventory,
  sample,
  validate,
  media,
  faults,
  S,
  T,
  W,
  BIN,
  DUST,
  rack,
  docks,
  tipAt,
  parked,
  HIGH,
  rim,
} from './engine.js';
const defaults = [],
  checks = [],
  faultTests = [],
  chain = [];
const traces = process.argv.includes('--traces');
const hash = (file) => createHash('sha256').update(readFileSync(file)).digest('hex');
const fmt = (v) => Number(v.toFixed(4));
const xy = (pos, point) => assert.deepEqual(pos.slice(0, 2), point);
function verify(r) {
  const { c, events, slot, initial, final, accepted } = r;
  for (const { kind, a, b } of events) {
    assert.ok(b.t > a.t);
    assert.ok(b.pos.every((x, i) => x >= 0 && x <= [300, 300, 180][i]));
    const dt = b.t - a.t,
      d = Math.hypot(...b.pos.map((x, i) => x - a.pos[i]));
    if (kind === 'move') {
      const vertical = b.pos[2] !== a.pos[2];
      if (vertical) xy(b.pos, a.pos.slice(0, 2));
      else assert.equal(b.pos[2], HIGH);
      assert.ok((1.875 * d) / dt <= (vertical ? 150 : 260) + 1e-6);
      assert.ok((5.78 * d) / (dt * dt) <= 800 + 1e-6);
    } else assert.equal(d, 0);
    if (['lock', 'unlock'].includes(kind)) {
      xy(a.pos, docks[slot]);
      assert.equal(a.pos[2], parked);
      assert.ok(!a.tip && b.mounted !== a.mounted);
    }
    if (kind === 'fit') {
      xy(a.pos, tipAt(a.tips));
      assert.ok(!a.tip && b.tip && b.tips === a.tips + 1);
    }
    if (kind === 'eject') {
      xy(a.pos, BIN);
      assert.ok(a.tip && !b.tip && b.load === 0);
    }
    if (kind === 'sample' && !slot) {
      xy(a.pos, S);
      assert.ok(a.tip && !a.used && b.load > a.load);
    }
    if (kind === 'discard') xy(a.pos, slot ? DUST : W);
    if (kind === 'dose') {
      xy(a.pos, T);
      assert.ok(a.checked && a.mounted && (slot || a.tip) && a.pos[2] > rim(c.tube));
      assert.ok(b.cup > a.cup && b.cup / c.rho <= (c.tube ? 1500 : 50000));
    }
    if (kind === 'coarse') assert.ok(a.mounted && Number.isFinite(b.coarse));
    for (const s of [a, sample(r, (a.t + b.t) / 2), b]) {
      assert.ok(Math.abs(s.src + s.load + s.waste + s.cup + s.spill - initial) < 1e-6);
      assert.ok(Math.min(s.src, s.load, s.waste, s.cup, s.spill) >= -1e-8);
      if (!slot) assert.ok(s.load / c.rho <= 1000.003);
    }
  }
  if (accepted) {
    assert.ok(!final.mounted && !final.tip && final.load === 0 && !r.reason);
    assert.ok(Math.abs(final.reading - c.target) <= r.tolerance + 1e-9);
    assert.equal(events.filter((e) => e.kind === 'compare').length, r.doses);
  } else assert.ok(r.stock.quarantined && r.reason);
}
function summary(r) {
  const a = r.final;
  return {
    name: media[r.c.id].name,
    mg: r.c.target,
    tube: r.c.tube,
    received_mg: a.cup,
    display_mg: a.reading,
    discarded_mg: fmt(a.waste),
    seconds: fmt(r.end),
    trips: r.trips,
    doses: r.doses,
    accepted: r.accepted,
    ok: r.ok,
  };
}
for (let id = 0; id < 6; id++) {
  const c = config(id),
    r = plan(c);
  if (traces) {
    const frames = [];
    for (let k = 0; k <= Math.ceil(r.end * 100); k++) {
      const s = sample(r, k / 100);
      frames.push([...s.pos, +s.mounted, +s.tip, s.tips]);
    }
    defaults.push({ name: media[id].name, slot: r.slot, tube: c.tube, frames });
    continue;
  }
  const old = v4(c);
  verify(r);
  defaults.push({
    v4: summary({ ...old, accepted: old.ok }),
    v5: summary(r),
    estimated_max_tool_mg: r.fullMg,
    estimated_receiver_mg: r.receiverMg,
  });
  for (const fault of Object.keys(faults).slice(1)) {
    const f = plan({ ...c, fault });
    verify(f);
    if (fault === 'blind') {
      assert.equal(f.final.foreign, 0.04);
      assert.equal(f.ok, false);
    } else if (fault === 'short') {
      assert.ok(f.ok);
      if (id < 3) assert.equal(f.events.filter((e) => e.kind === 'sample').length, 2);
    } else {
      assert.ok(!f.accepted);
      assert.ok(!plan(c, f.stock).accepted);
      if (!['fine', 'drift', 'blocked'].includes(fault)) assert.equal(f.doses, 0);
    }
    faultTests.push({
      id,
      fault,
      reason: f.reason,
      doses: f.doses,
      accepted: f.accepted,
      audit: f.ok,
      foreign_mg: f.final.foreign,
    });
  }
}
if (traces) {
  console.log(
    JSON.stringify({
      S,
      T,
      W,
      BIN,
      DUST,
      rack,
      docks,
      parked,
      tips: Array.from({ length: 16 }, (_, i) => tipAt(i)),
      defaults,
    }),
  );
  process.exitCode = 0;
} else {
  const { grid } = JSON.parse(readFileSync('../v4/checks.json'));
  for (let id = 0; id < 6; id++)
    for (let target of grid.mg)
      for (let tube of [true, false]) {
        const c = { ...config(id), target, tube };
        assert.equal(!!validate(c), tube && (id >= 3 || target / c.rho > 1200));
        if (validate(c)) continue;
        const r = plan(c);
        verify(r);
        assert.ok(r.ok);
        checks.push(summary(r));
      }
  assert.equal(checks.length, 59);
  let count = 0;
  for (const id of [0, 3])
    for (const rho of grid.density)
      for (const prop of id ? grid.powder : grid.liquid)
        for (const target of grid.mg)
          for (const tube of [true, false]) {
            const c = { ...config(id), rho, prop, target, tube };
            if (validate(c)) continue;
            const r = plan(c);
            verify(r);
            assert.ok(r.ok);
            count++;
          }
  assert.equal(count, 676);
  let stock = inventory();
  for (const id of [0, 1, 3, 4, 5, 2, 3, 0]) {
    const r = plan(config(id), stock);
    verify(r);
    assert.ok(r.ok);
    assert.equal(r.stock.tips, stock.tips + (id < 3 ? 1 : 0));
    if (id >= 3) assert.ok(r.stock.heads[r.slot].volume < stock.heads[r.slot].volume);
    stock = r.stock;
    chain.push({
      id,
      slot: r.slot,
      tips: stock.tips,
      bottles_uL: stock.heads.slice(1).map((v) => fmt(v.volume)),
    });
  }
  const dirty = structuredClone(stock);
  dirty.heads[1].residue = 0.5;
  assert.equal(plan(config(3), dirty).doses, 0);
  assert.equal(plan({ ...config(3), lot: 'B' }, stock).doses, 0);
  const wrongHistory = structuredClone(stock);
  wrongHistory.heads[1].custody = '4/A';
  wrongHistory.heads[1].residue = 0.04;
  assert.equal(plan(config(3), wrongHistory).doses, 0);
  assert.ok(plan(config(4), wrongHistory).accepted);
  const spent = inventory();
  spent.tips = 16;
  assert.ok(!plan(config(1), spent).accepted);
  const blind = inventory();
  blind.heads[1].residue = 0.04;
  const hidden = plan(config(3), blind);
  assert.equal(hidden.final.foreign, 0.04);
  assert.ok(!hidden.ok);
  // Deterministic development sensitivity checks, not a hidden evaluation.
  const stress = [];
  for (const step of [1, 2, 5]) {
    let total = 0,
      pass = 0,
      reject = 0,
      escapes = 0;
    const reasons = {};
    for (let i = 0; i < 6; i++)
      for (const fill of [0.96, 0.98, 1])
        for (const flow of [0.96, 1, 1.04])
          for (const target of [100, 500, 1000]) {
            if (i >= 3 && fill !== 1) continue;
            const r = plan({ ...config(i), target }, inventory(), {
              step,
              fill,
              flow,
              tool: 0.18,
              fine: 0.03,
            });
            verify(r);
            total++;
            if (r.ok) pass++;
            else if (!r.accepted) {
              reject++;
              reasons[r.reason] = (reasons[r.reason] || 0) + 1;
            } else escapes++;
          }
    stress.push({ step, total, pass, reject, escapes, reasons });
  }
  console.log(
    JSON.stringify(
      {
        node: process.version,
        sha256: Object.fromEntries(['engine.js', 'policy.js', '../v4/engine.js'].map((f) => [f, hash(f)])),
        defaults,
        grid_passed: count,
        stress,
        blind_spot: { residue_mg: hidden.final.foreign, accepted: hidden.accepted, ok: hidden.ok },
        chain,
        faultTests,
        checks,
      },
      null,
      2,
    ),
  );
}

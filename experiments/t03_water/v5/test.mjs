import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
const baseline = JSON.parse(readFileSync('history/64d8774/checks.json'));
import { hydraulics, aspiration } from './flow.js';
import {
  config,
  plan,
  inventory,
  sample,
  validate,
  media,
  faults,
  supported,
  S,
  T,
  W,
  BIN,
  DUST,
  rack,
  pdRack,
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
  if (r.pd && accepted) {
    assert.equal(r.trips, 1);
    assert.ok(
      events.filter((e) => e.kind === 'sample').reduce((sum, e) => sum + e.command_uL, 0) <= 1000.00001,
    );
    assert.ok(events.some((e) => e.kind === 'grip'));
  }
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
      xy(a.pos, tipAt(a.tips, r.pd));
      assert.ok(!a.tip && b.tip && b.tips === a.tips + 1);
    }
    if (kind === 'eject') {
      xy(a.pos, BIN);
      assert.ok(a.tip && !b.tip && b.load === 0);
    }
    if (kind === 'sample' && !r.powder) {
      xy(a.pos, S);
      assert.ok(a.tip && !a.used && b.load > a.load);
    }
    if (kind === 'discard') {
      xy(a.pos, r.powder ? DUST : W);
      if (r.powder) assert.equal(c.fault, 'purge');
    }
    if (r.powder && kind === 'move') assert.ok(a.sealed, 'movement before seal confirmation');
    if (r.powder && c.fault !== 'purge') {
      for (const xy of [W, DUST, BIN]) assert.ok(b.pos[0] !== xy[0] || b.pos[1] !== xy[1]);
    }
    if (kind === 'settle') {
      xy(a.pos, S);
      assert.ok(b.load >= a.load && Math.abs(b.pressure) < Math.abs(a.pressure));
    }
    if (kind === 'dose') {
      xy(a.pos, T);
      assert.ok(a.checked && a.mounted && (r.powder || a.tip) && a.pos[2] > rim(c.tube));
      assert.ok(b.cup > a.cup && b.cup / c.rho <= (c.tube ? 1500 : 50000));
    }
    if (kind === 'coarse') assert.ok(a.mounted && Number.isFinite(b.coarse));
    for (const s of [a, sample(r, (a.t + b.t) / 2), b]) {
      assert.ok(Math.abs(s.src + s.load + s.retained + s.waste + s.cup + s.spill - initial) < 1e-6);
      assert.ok(Math.min(s.src, s.load, s.waste, s.cup, s.spill) >= -1e-8);
      assert.ok(s.film <= s.load + 0.00001 && s.tipWaste <= s.waste + 1e-9);
      if (!r.powder) assert.ok(s.load / c.rho <= 1000.003);
    }
  }
  if (accepted) {
    if (r.powder) {
      const after = events.slice(events.findIndex((e) => e.kind === 'retain') + 1);
      const travel = after.filter((e) => e.kind === 'move' && e.a.pos[2] === e.b.pos[2]);
      assert.equal(travel.length, 1);
      xy(travel[0].a.pos, T);
      xy(travel[0].b.pos, docks[slot]);
      assert.equal(final.waste, 0);
      assert.equal(final.spill, 0);
      assert.ok(final.sealed);
      assert.deepEqual(
        events.filter((e) => e.stage === 5).map((e) => e.kind),
        ['seal', 'retain'],
      );
      assert.equal(r.stock.heads[slot].heel, final.retained);
    }
    assert.ok(!final.mounted && !final.tip && final.load === 0 && !r.reason);
    assert.ok(Math.abs(final.reading - c.target) <= r.tolerance + 1e-9);
    assert.equal(events.filter((e) => e.kind === 'compare').length, r.doses);
  } else assert.ok(r.stock.quarantined && r.reason);
}
function summary(r) {
  const a = r.final;
  return {
    name: media[r.c.id].name,
    slot: r.slot,
    mg: r.c.target,
    tube: r.c.tube,
    received_mg: a.cup,
    display_mg: a.reading,
    discarded_mg: fmt(a.waste),
    retained_mg: fmt(a.retained),
    film_in_discarded_tips_mg: fmt(a.tipWaste),
    spill_mg: a.spill,
    aspiration_s: fmt(
      r.events
        .filter((e) => ['sample', 'settle'].includes(e.kind) && !r.powder)
        .reduce((sum, e) => sum + e.b.t - e.a.t, 0),
    ),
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
    for (const fault of [
      'none',
      ...(id >= 3 ? ['purge', 'unsealed'] : id === 2 ? ['restrict', 'air', 'air-restrict'] : []),
    ]) {
      const route =
        fault === 'none'
          ? r
          : fault.startsWith('air')
            ? plan({ ...c, head: 'air', fault: fault === 'air' ? 'none' : 'restrict' })
            : plan({ ...c, fault });
      const frames = [];
      for (let k = 0; k <= Math.ceil(route.end * 100); k++) {
        const s = sample(route, k / 100);
        frames.push([...s.pos, +s.mounted, +s.tip, s.tips]);
      }
      defaults.push({
        name: media[id].name + (fault === 'none' ? '' : ' / ' + fault),
        slot: route.slot,
        pd: route.pd,
        powder: route.powder,
        tube: c.tube,
        frames,
      });
    }
    continue;
  }
  const old = baseline.defaults[id].v5;
  verify(r);
  defaults.push({
    previous_v51: old,
    v5: summary(r),
    flow_model: r.h,
    profile: r.events
      .filter((e) => ['sample', 'settle', 'film', 'seal', 'retain'].includes(e.kind))
      .map((e) => ({
        step: e.label,
        seconds: fmt(e.b.t - e.a.t),
        load_mg: e.b.load,
        pressure_kPa: fmt(e.b.pressure),
        retained_mg: e.b.retained,
      })),
    estimated_max_tool_mg: r.fullMg,
    estimated_receiver_mg: r.receiverMg,
  });
  for (const fault of Object.keys(faults).slice(1)) {
    if (!supported(c, fault)) continue;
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
      if (!['fine', 'drift', 'blocked', 'purge', 'unsealed'].includes(fault)) assert.equal(f.doses, 0);
      if (fault === 'purge') {
        xy(f.final.pos, DUST);
        assert.ok(f.final.sealed && f.final.waste > 0 && f.final.load === 0 && f.final.retained === 0);
      }
      if (fault === 'unsealed') {
        xy(f.final.pos, T);
        assert.ok(!f.final.sealed && f.final.waste === 0);
      }
      if (fault === 'restrict') {
        xy(f.final.pos, S);
        assert.equal(f.final.pressure, -24);
      }
    }
    faultTests.push({
      id,
      fault,
      reason: f.reason,
      doses: f.doses,
      accepted: f.accepted,
      audit: f.ok,
      foreign_mg: f.final.foreign,
      seconds: fmt(f.end),
      waste_mg: fmt(f.final.waste),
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
      pdRack,
      pdTips: Array.from({ length: 16 }, (_, i) => tipAt(i, true)),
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
    assert.equal(r.stock.tips, stock.tips + (r.slot === 0 ? 1 : 0));
    assert.equal(r.stock.pistons, stock.pistons + Number(r.pd));
    if (id >= 3) assert.ok(r.stock.heads[r.slot].volume < stock.heads[r.slot].volume);
    if (id >= 3) assert.equal(r.carried, stock.heads[r.slot].heel);
    stock = r.stock;
    chain.push({
      id,
      slot: r.slot,
      carried_mg: r.carried,
      retained_mg: r.final.retained,
      tips: stock.tips,
      pistons: stock.pistons,
      bottles_uL: stock.heads.slice(1, 4).map((v) => fmt(v.volume)),
    });
  }
  // Check the two liquid drives separately to avoid conflating a tool change with viscosity.
  for (const head of ['pd', 'air']) {
    let previousTime = 0;
    for (const prop of [100, 500, 1000, 1412, 2000]) {
      const r = plan({ ...config(2), head, prop });
      verify(r);
      assert.ok(r.ok && summary(r).aspiration_s > previousTime);
      previousTime = summary(r).aspiration_s;
    }
  }
  for (const [vol, pd] of [
    [99, false],
    [100, true],
    [950, true],
    [951, false],
    [1001, false],
  ]) {
    const c = { ...config(2), rho: 1.5, target: vol * 1.5 };
    assert.equal(plan(c).pd, pd);
    assert.equal(!!validate({ ...c, head: 'pd' }), vol < 100 || vol > 1000);
  }
  const empty = inventory();
  empty.pistons = 16;
  assert.ok(!plan(config(2), empty).accepted);
  assert.ok(plan({ ...config(2), head: 'air' }, empty).ok);
  assert.throws(() => plan({ ...config(2), head: 'pd', target: 100 }));
  assert.equal(plan({ ...config(2), target: 100 }).slot, 0);
  for (const fault of ['restrict', 'prior', 'fine', 'dirty', 'drift', 'wrong', 'spill', 'used']) {
    const airCase = plan({ ...config(2), head: 'air', fault });
    verify(airCase);
    assert.ok(!airCase.accepted);
  }
  const series = [];
  for (const id of [3, 4, 5]) {
    let inv = inventory(),
      received = 0,
      elapsed = 0;
    const start = inv.heads[id - 2].volume * config(id).rho;
    for (let i = 0; i < 10; i++) {
      const r = plan(config(id), inv);
      verify(r);
      assert.ok(r.ok);
      if (i) assert.ok(r.carried > 0);
      received += r.final.cup;
      elapsed += r.end;
      inv = r.stock;
      assert.ok(Math.abs(start - r.final.src - r.final.retained - received) < 1e-6);
    }
    series.push({
      id,
      cycles: 10,
      received_mg: fmt(received),
      retained_mg: fmt(inv.heads[id - 2].heel),
      seconds: fmt(elapsed),
    });
  }
  const viscosity = [];
  for (const prop of [1.002, 100, 500, 1000, 1412, 2000]) {
    const r = plan({ ...config(2), prop, head: 'air' });
    verify(r);
    viscosity.push({
      ...summary(r),
      prop,
      rate: r.h.rate,
      pressure_kPa: Math.min(...r.events.map((e) => e.b.pressure)),
    });
  }
  for (let i = 1; i < viscosity.length; i++)
    assert.ok(viscosity[i].aspiration_s > viscosity[i - 1].aspiration_s);
  const air = hydraulics(config(2)),
    pull = aspiration(400, air);
  assert.ok(Math.abs(pull.atStop + pull.tail + pull.remainder - 400) < 1e-8);
  assert.ok(pull.atStop < 360 && pull.tail > 40 && pull.pressure <= 18.000001);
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
        sha256: Object.fromEntries(
          [
            'test.mjs',
            'engine.js',
            'policy.js',
            'flow.js',
            '../v4/engine.js',
            'history/64d8774/checks.json',
          ].map((f) => [f, hash(f)]),
        ),
        defaults,
        grid_passed: count,
        series,
        viscosity,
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

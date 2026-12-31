import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  plan,
  cursor,
  bottles,
  rack,
  pump,
  liquidHeight,
  inventory,
  xs,
  Y,
  tipMotion,
  fork,
  C,
  ab,
  bc,
  phases,
  tray,
  spec,
} from './engine.js';
import reviews from '../../../library/review-v1.json' with { type: 'json' };
import parts from '../../../library/parts/v1.json' with { type: 'json' };
import instruments from '../../../library/instruments/v1.json' with { type: 'json' };

test('provisional inventory preserves conflicts and independent source records', () => {
  assert.equal(Object.keys(inventory).length, Object.keys(parts).length + Object.keys(instruments).length);
  for (const v of Object.values(inventory)) {
    assert.equal(v.status, 'provisional');
    assert.ok(v.basis && v.origin && v.name && v.spec);
    if (v.basis !== 'concept') assert.match(v.url, /^https:\/\//);
  }
  for (const r of reviews) for (const id of r.ids) assert.ok(inventory[id], id);
  assert.notEqual(spec('ep15').taper, spec('ep15-open').estimate.taper);
  assert.ok(fork.thickness < tray.foot - 4);
  assert.ok(fork.jamStop < rack.width / 2);
});
const near = (x, y) => assert.ok(Math.abs(x - y) < 1e-6, x + ' vs ' + y);
function audit(route) {
  const { from, to, volume, fault, id } = route.config;
  const begin = route.at(0),
    end = route.at(route.duration);
  assert.equal(begin.y, Y(from));
  assert.equal(begin.x, xs[0]);
  let previous = 0;
  for (const e of route.steps) {
    near(e.t, previous);
    assert.ok(e.dt > 0);
    previous += e.dt;
    for (let i = 0; i < 3; i++) {
      if ((e.start['y' + i] !== e.end['y' + i] && e.vertical !== undefined) || e.turn === i) {
        assert.ok(!e.start['x' + i] && !e.start['z' + i] && !e.end['x' + i] && !e.end['z' + i]);
      }
    }
    for (const u of [0.0, 0.5, 0.999]) {
      const s = route.at(e.t + u * e.dt);
      near(s.source + s.dest + s.tool + s.spill, route.initial);
      assert.ok([s.source, s.dest, s.tool, s.spill].every((n) => n >= 0));
      const strokes = xs.map((x, i) => Math.hypot(s['x' + i], s['z' + i]));
      assert.ok(strokes.every((n) => n <= fork.reach) && strokes.filter((n) => n > 0).length <= 1);
      if (e.aspirate) {
        near(s.x, 0);
        near(s.z, rack.rear);
        near(s.head, 0);
        near(s.tip, liquidHeight(id, s.source) - pump.immersion);
      }
      if (e.pour) {
        near(s.head, pump.offset);
        near(s.tip, spec('beaker50').height - 6);
      }
      if (s.head > 0 && s.head < pump.offset) near(s.tip, pump.clear);
      if (s.owner === 'H12' || s.owner === 'H23') {
        const a = s.owner === 'H12';
        near(s.x, ((a ? -1 : 1) * rack.width) / 2);
        near(s.z, rack.front);
        assert.ok(Math.abs(s.y - Y(a ? ab : bc)) <= fork.lift);
      }
    }
  }
  near(previous, route.duration);
  const owners = [...new Set(route.steps.map((s) => s.end.owner))];
  assert.ok(owners.includes('H12'));
  if (fault === 'spill') {
    near(end.angle, Math.PI / 2);
    assert.ok(end.spill > 0);
    near(end.dest, 0);
    assert.ok(!owners.includes('H23'));
    assert.equal(end.owner, 'B');
  } else {
    assert.ok(owners.includes('H23'));
    near(end.dest, volume);
    near(end.tool, 0);
    near(end.spill, 0);
    near(end.x, xs[2]);
    near(end.y, Y(to));
    near(end.z, rack.rear);
    assert.equal(end.owner, to === C ? 'C' : '出库架');
    assert.equal(route.marks.length, phases.length);
  }
}
for (const fault of ['none', 'jam', 'spill'])
  test(fault + ' / 225 boundary and intermediate configurations', () => {
    for (const id of bottles)
      for (let from = 1; from <= 5; from++)
        for (let to = 1; to <= 5; to++)
          for (const volume of [100, 800, 1000]) {
            const route = plan({ id, from, to, volume, fault });
            audit(route);
            const player = cursor(route);
            const stopped = player.seek(route.duration + 1);
            if (fault === 'none') {
              assert.ok(!player.fault);
              continue;
            }
            assert.equal(player.fault, fault);
            assert.equal(stopped.dest, 0);
            if (fault === 'jam') {
              near(stopped.x0, fork.jamStop);
              near(stopped.obstacle, 1);
              near(stopped.y, Y(ab) + fork.lift);
              assert.equal(stopped.owner, 'L1');
              assert.ok(player.release());
              assert.ok(!player.release());
              near(player.seek(route.duration).dest, volume);
            } else {
              assert.ok(!player.release());
              assert.equal(player.fault, 'spill');
            }
          }
  });
test('all selectable volumes use the same ledger for three bottle profiles', () => {
  for (const id of bottles) {
    for (let v = 100; v <= 1000; v += 50) {
      const route = plan({ id, volume: v });
      near(route.at(route.duration).dest, v);
    }
    const f = tipMotion(id);
    assert.ok(f.duration > 0);
    near(f.angleAt(1), Math.PI / 2);
    for (let n = 1; n <= 100; n++) assert.ok(f.angleAt(n / 100) > f.angleAt((n - 1) / 100));
  }
});
test('settings outside the range fail closed', () => {
  for (const invalid of [
    { id: 'ep15' },
    { from: 0 },
    { to: 6 },
    { to: 1.5 },
    { volume: 1100 },
    { volume: NaN },
    { fault: 'x' },
  ])
    assert.throws(() => plan(invalid));
});

import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { load } from './replay.js';
import checks from './checks.json' with { type: 'json' };
import sweep from './sweep.json' with { type: 'json' };
import grip from './grip.json' with { type: 'json' };
import originalGrip from '../island_v1/grip.json' with { type: 'json' };
import archived from '../island_v1/checks.json' with { type: 'json' };
import fleet from '../v3/checks.json' with { type: 'json' };
import cfg from '../../../library/assemblies/island-b-v2.json' with { type: 'json' };

const file = (path) => readFileSync(new URL(path, import.meta.url));
const sha = (path) => createHash('sha256').update(file(path)).digest('hex');
const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, [a, b]);
const { runs, probes, metadata, summary } = checks;
const layout = cfg.layout;

test('Contact, bench, audit and packed trajectories correspond to the same inputs', () => {
  for (const [path, digest] of Object.entries(metadata.sha256)) assert.equal(sha(path), digest, path);
  assert.equal(sha('traces.json'), metadata.tracesSHA256);
  assert.equal(sha('blocked.json'), metadata.blockedSHA256);
  const paths = Object.fromEntries(Object.keys(metadata.sha256).map((p) => [p.split('/').at(-1), p]));
  paths['checks.json'] = 'checks.json';
  paths['traces.json'] = 'traces.json';
  paths['audit.js'] = '../island_v1/audit.js';
  for (const manifest of [grip.meta.sha256, sweep.sha256]) {
    for (const [name, digest] of Object.entries(manifest))
      assert.equal(sha(paths[name] ?? name), digest, name);
  }
  assert.equal(cfg.status, 'provisional');
  assert.equal(grip.meta.sideHalfClosedMM, cfg.arm.closedHalf);
});

test('The 12 paired bench cases retain both historical 500 mL failures', () => {
  assert.equal(grip.cases.length, 12);
  assert.equal(originalGrip.cases.filter((c) => !c.passed).length, 2);
  for (const row of grip.cases) {
    const peers = originalGrip.cases.filter((r) => r.id === row.id && r.mu === row.mu && r.dt === row.dt);
    assert.equal(peers.length, 1);
    assert.equal(peers[0].passed, !(row.id === 'gl500' && row.mu === 0.15));
    assert.equal(row.massKg, peers[0].massKg);
    assert.ok(row.passed && row.supportedAndReleased);
    assert.equal(row.bilateralToeSamples, row.travelSamples);
    assert.ok(row.minTravelHeightMM >= 195 && row.peakTiltDeg <= 10 && row.peakSettledErrorMM <= 5);
  }
});

test('Every CSV row pairs one nominal run, one v1 schedule and the correct v3 archive', () => {
  const [header, ...data] = file('comparison.csv')
    .toString()
    .trim()
    .split('\n')
    .map((row) => row.split(','));
  assert.equal(data.length, 15);
  const primary = runs.filter((r) => r.mu === 0.58 && r.dt === 0.001);
  assert.equal(primary.length, 15);
  for (const values of data) {
    const row = Object.fromEntries(header.map((key, i) => [key, values[i]]));
    const match = (r) => r.id === row.id && r.f === Number(row.f);
    const v2 = primary.find(match),
      old = archived.rows.find(match),
      trip = fleet.runs[row.v3_index];
    assert.ok(match(trip) && trip.passed && trip.dt === 0.001);
    assert.equal(old.fleet.index, Number(row.v3_index));
    assert.equal(trip.duration, old.fleet.rawDuration);
    assert.equal(v2.to, old.to);
    assert.equal(v2.dose, old.dose);
    for (const [key, r] of [
      ['v2', v2],
      ['v1', old.island],
      ['fleet', old.fleet],
    ]) {
      near(r.duration - r.rawDuration, 14.9);
      for (const field of ['duration', 'rawDuration', 'distance', 'bottleDistance', 'legs', 'handoffs']) {
        near(r[field], Number(row[key + '_' + field]));
      }
      if (key !== 'v2') near(v2.duration - r.duration, Number(row['delta_s_vs_' + key]));
    }
  }
});

test('60 whole-machine runs retain full-rate checks and physically distinct payloads', async () => {
  assert.equal(summary.stepPairs, 30);
  assert.equal(summary.disagreements, 0);
  assert.equal(runs.length, 60);
  let count = 0;
  for (const id of cfg.bottleIds)
    for (const f of [1, 2, 3, 4, 5])
      for (const mu of [0.58, 0.15])
        for (const dt of [0.001, 0.0005]) {
          const q = await load(id, f, mu, dt);
          const r = q.result;
          assert.equal(r.passed, true);
          assert.equal(r.to, 6 - f);
          assert.equal(r.dose, 8);
          assert.equal(r.samples, Math.ceil(q.duration / dt) + 1);
          assert.equal(r.unsupportedSteps, 0);
          assert.deepEqual(r.collisions, []);
          assert.ok(r.maxTilt <= 10 && r.maxCarrierTilt <= 10 && r.maxOffset <= 5 && r.finalError <= 5);
          assert.ok(r.towerGap >= 15 && r.nozzleGap >= 15 && r.headError <= 5);
          assert.ok(
            r.speed.verticalMMs <= cfg.arm.verticalSpeed && r.speed.horizontalMMs <= cfg.arm.tipSpeed,
          );
          r.speed.angularRadS.forEach((v, i) => assert.ok(v <= cfg.arm.angularSpeed[i]));
          assert.equal(r.transfer.length, 4);
          assert.ok(r.transfer.every((p) => p.minHook > 0 && p.minY >= 213));
          assert.deepEqual(
            r.release.map((p) => p.seat),
            ['A', 'B', 'C', 'O'],
          );
          assert.ok(r.release.every((p) => p.force > 0));
          const initial = q.at(0);
          assert.equal(initial.x, -layout.windowX - layout.drawerTravel);
          assert.equal(initial.z, layout.slotZ[f - 1]);
          let previous = -1;
          for (const t of q.times) {
            const s = q.at(t);
            assert.ok(t > previous && (previous < 0 || t - previous < 0.0411));
            assert.ok(s.carrier.every(Number.isFinite) && Number.isFinite(s.x + s.z + s.bottom));
            near(Math.hypot(...s.qb), 1);
            near(Math.hypot(...s.carrier.slice(3)), 1);
            near(Math.hypot(s.x - s.carrier[0], s.z - s.carrier[2]), s.offset, 0.016);
            if (t >= 0.2) assert.ok(s.plateForce > 0);
            previous = t;
            count++;
          }
          for (const seg of q.pieces) {
            const s = q.at(seg.t + seg.dt / 2);
            if (seg.travel) assert.ok(s.hookL > 0 && s.hookR > 0 && s.carrier[1] >= 213);
            if (seg.name === 'B · 固定供液') {
              assert.equal(s.support, 'B 供液座');
              near(s.delivered, 4);
              near(s.B, layout.nestTravel, 0.1);
            }
            if (seg.name === 'C · 模拟仪器运行') {
              assert.equal(s.support, 'C 仪器座');
              assert.match(s.receipt, /运行中/);
              near(s.C, layout.nestTravel, 0.1);
            }
          }
          const last = q.at(q.duration);
          assert.equal(last.support, '归还匣');
          assert.equal(last.receipt, '允许取回');
          assert.equal(last.delivered, 8);
          assert.equal(last.hookL + last.hookR, 0);
          near(last.x, layout.windowX + layout.drawerTravel, 5);
          near(last.z, layout.slotZ[q.to - 1], 5);
        }
  assert.equal(count, sweep.samples);
});

test('Old tower conflicts only with the largest carrier, new poses retain support and separation', () => {
  assert.equal(sweep.cases.length, runs.length);
  for (const [i, c] of sweep.cases.entries()) {
    for (const field of ['id', 'mu', 'f', 'dt']) assert.equal(c[field], runs[i][field]);
    for (const [pair, value] of Object.entries(c.minima)) {
      if (pair === 'oldTower') assert.equal(value.mm < 0, c.id === 'gl500');
      else assert.ok(value.mm > 0, pair);
    }
  }
  assert.ok(sweep.worst.loadedDepth.mm >= 10 && sweep.worst.stemLip.mm >= 1);
  assert.ok(sweep.worst.carrierTower.mm >= 15);
});

test('The three diagnostic jobs end at first obstruction, before any water is booked', async () => {
  assert.equal(probes.length, 3);
  for (const p of probes) {
    const q = await load(p.id, p.f, p.mu, p.dt, true);
    const last = q.at(q.duration);
    assert.equal(q.duration, p.contacts[0].t);
    assert.match(p.contacts[0].pair, /obstruction \/ B/);
    assert.equal(last.delivered, 0);
    assert.equal(last.receipt, '未送入');
    assert.match(last.stop, /挡块/);
    assert.equal(q.at(q.duration - 0.001).stop, '');
  }
  await assert.rejects(load('gl500', 2, 0.15, 0.001, true), RangeError);
  await assert.rejects(load('gl500', 4, 0.2, 0.001), RangeError);
});

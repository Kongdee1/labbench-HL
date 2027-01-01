// Run with node --test test.js. No viewer, renderer or bundler required.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import checks from '../v3/checks.json' with { type: 'json' };
import traces from '../v3/traces.json' with { type: 'json' };
import grip from './grip.json' with { type: 'json' };
import { island, arm, L, service as p, spec, bottleIds, faults } from './engine.js';
import { instrument, supply } from './service.js';
import { fleet, fleetArchives } from './fleet.js';

import { audit } from './audit.js';
import batch from './checks.json' with { type: 'json' };

const eps = 1e-7;
const near = (a, b) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);
const ids = ['gl100', 'gl250', 'gl500'];
const orders = ids.flatMap((id) => [1, 2, 3, 4, 5].map((f) => [id, f]));
const nominal = checks.runs.flatMap((r, i) =>
  r.dt === 0.001 && r.drop === 0 && r.block === 0 && r.gust === false && r.restart === '' ? [i] : [],
);
const stage = (job, name) => job.stages.find((s) => s.name === name).t;
const fillTime = (dose) => 2 * p.fillSlide + p.check + dose / p.fillRate + p.verify;
const instrumentTime = 2 * p.instrumentSlide + 2 * p.ack + p.busy + p.release;
const atDose = (elapsed, dose) => Math.min(dose, Math.max(0, (elapsed - p.fillSlide - p.check) * p.fillRate));

test('B 开阀、关阀及 C 接收、完成、取回许可的时序', () => {
  for (const dose of [1, 8, 15]) {
    const b = supply(dose);
    near(b.duration, fillTime(dose));
    assert.deepEqual(
      b.labels.map((l) => l.dt),
      [p.fillSlide, p.check, dose / p.fillRate, p.verify, p.fillSlide],
    );
    for (const [i, { t, dt }] of b.labels.entries()) {
      for (const u of [0, 0.25, 0.5, 0.75, 0.99999]) {
        const s = b.at(t + u * dt);
        assert.equal(!!s.flow, i === 2);
        near(s.delivered, atDose(t + u * dt, dose));
        if (s.flow) near(s.slide, 1);
      }
    }
    near(b.at(b.duration).slide, 0);
  }
  const c = instrument();
  near(c.duration, instrumentTime);
  assert.deepEqual(
    c.labels.map((l) => l.dt),
    [p.instrumentSlide, p.ack, p.busy, p.ack, p.instrumentSlide, p.release],
  );
  assert.deepEqual(
    c.labels.map((l) => c.at(l.t).receipt),
    ['已落座', '等待接收', '已接收 · 运行中', '已完成 · 未释放', '已完成 · 未释放', '等待许可'],
  );
  assert.equal(c.at(c.duration - eps).receipt, '等待许可');
  assert.equal(c.at(c.duration).receipt, '允许取回');
  near(c.at(c.duration).slide, 0);
});

// Include exact boundaries and seek backwards after completion to catch stateful replay.
function sample(job, times, inspect) {
  assert.deepEqual(job.at(-1), job.at(0));
  assert.deepEqual(job.at(job.duration + 1), job.at(job.duration));
  let prev = job.at(0);
  for (const t of [...new Set([0, ...times, job.duration])].sort((a, b) => a - b)) {
    const s = job.at(t);
    assert.ok(s.delivered >= prev.delivered - eps, `delivery reversed at ${t}`);
    inspect(s, t, prev);
    prev = s;
  }
  const mid = job.at(job.duration / 2);
  job.at(0);
  job.at(job.duration);
  assert.deepEqual(job.at(job.duration / 2), mid);
}

function checkIsland(job) {
  const { id, f, to, target, dose, segments, events } = job;
  const b = stage(job, 'B 供液'),
    c = stage(job, 'C 交接');
  assert.deepEqual([to, target, job.stopped, job.legs], [6 - f, 'Q0' + f, '', 4]);
  near(job.duration - job.rawDuration, fillTime(dose) + instrumentTime);
  assert.deepEqual(
    events.map((e) => e.action),
    [
      `预留 I0${f} / O0${to}`,
      '读取身份',
      '取离 I',
      '支撑 A',
      '取离 A',
      '支撑 B',
      '供液完成',
      '取离 B',
      '支撑 C',
      '允许取回',
      '取离 C',
      '支撑 O',
      '核销占用',
    ],
  );
  const when = (action) => events.find((e) => e.action === action).t;
  near(when('供液完成'), b + fillTime(dose));
  near(when('允许取回'), c + instrumentTime);
  near(when('核销占用'), job.duration);
  const times = [];
  let end = 0;
  for (const { name, t, dt } of segments) {
    near(t, end);
    assert.ok(dt > 0);
    end = t + dt;
    const start = job.at(t),
      finish = job.at(end);
    if (name === '闭合夹指' || name === '解除夹持') {
      near(dt, arm.gripSeconds);
      const close = name === '闭合夹指';
      near(start.gap, close ? arm.open : arm.neckDiameter);
      near(finish.gap, close ? arm.neckDiameter : arm.open);
      assert.equal(finish.holder, close ? 'arm' : start.holder);
    }
    if (start.src !== finish.src || start.dst !== finish.dst) near(dt, L.drawerSeconds);
    if (start.y !== finish.y) near(dt, (1.875 * Math.abs(start.y - finish.y)) / arm.verticalSpeed);
    for (let i = 0; i < 32; i++) times.push(t + (dt * i) / 32);
  }
  near(end, job.duration);
  for (const [start, svc] of [
    [b, supply(dose)],
    [c, instrument()],
  ]) {
    for (const { t, dt } of svc.labels) times.push(start + t, start + t + dt / 2);
  }
  const holders = [];
  sample(job, times, (s, t, prev) => {
    near(s.t, t);
    assert.ok(s.stage >= prev.stage && !s.stop);
    assert.equal(s.reserved, t >= events[0].t && t < job.duration);
    assert.equal(s.read, t < when('读取身份') ? '待核' : target);
    near(s.delivered, atDose(t - b, dose));
    near(s.water + s.delivered, p.waterStart);
    near(s.volume, 0.8 * spec(id).capacityML + s.delivered);
    assert.ok(s.volume <= spec(id).capacityML);
    if (s.flow) assert.equal(s.holder, 'B');
    if (t >= b && t < when('供液完成')) assert.equal(s.holder, 'B');
    if (t >= c && t < when('允许取回')) {
      assert.equal(s.holder, 'C');
      assert.equal(s.receipt, instrument().at(t - c).receipt);
    }
    if (t >= when('允许取回')) assert.equal(s.receipt, '允许取回');
    if (holders.at(-1) !== s.holder) holders.push(s.holder);
    if (s.holder === 'arm') {
      assert.ok(s.reserved && s.read === target);
      near(s.gap, arm.neckDiameter);
      near(s.slide, 0);
      near(s.x, s.tcp[0]);
      near(s.z, s.tcp[1]);
      near(s.bottom, s.y - spec(id).height + arm.contactOffset);
    } else {
      near(s.bottom, L.deckY);
      if (s.holder === 'I' || s.holder === 'O') {
        const src = s.holder === 'I';
        near(s.x, (src ? -1 : 1) * (L.windowX + L.drawerTravel * (1 - (src ? s.src : s.dst))));
        near(s.z, L.slotZ[(src ? f : to) - 1]);
      } else {
        near(s.x, L[s.holder][0]);
        near(s.z, L[s.holder][1] - s.slide * L.nestTravel);
      }
    }
    const dt = s.t - prev.t;
    assert.ok(Math.hypot(s.tcp[0] - prev.tcp[0], s.tcp[1] - prev.tcp[1]) <= arm.tipSpeed * dt + eps);
    assert.ok(s.y >= arm.minY && s.y <= arm.maxY);
    const angles = (q) => [q.a, q.b - q.a, -q.b];
    angles(s).forEach((angle, i) => {
      const [lo, hi] = arm.jointRanges[i];
      assert.ok(angle >= lo && angle <= hi);
      assert.ok(Math.abs(angle - angles(prev)[i]) <= arm.angularSpeed[i] * dt + eps);
    });
  });
  assert.deepEqual(holders, ['I', 'arm', 'A', 'arm', 'B', 'arm', 'C', 'arm', 'O']);
  for (const e of events) {
    const s = job.at(e.t);
    assert.equal(s.holder, e.holder);
    near(s.delivered, e.delivered);
    if (/^(取离|支撑)/.test(e.action)) {
      const before = job.at(e.t - eps);
      near(s.x, before.x);
      near(s.z, before.z);
      near(s.bottom, before.bottom);
      near(s.gap, arm.neckDiameter);
    }
  }
  const done = job.at(job.duration);
  assert.deepEqual([done.src, done.dst, done.slide, done.gap], [0, 0, 0, arm.open]);
  done.tcp.forEach((v, i) => near(v, L.park[i]));
}

function checkFleet(id, f, dose) {
  const job = fleet(id, f, dose);
  const r = checks.runs[job.index];
  assert.ok(nominal.includes(job.index));
  assert.deepEqual([r.id, r.f, r.duration, r.passed], [id, f, job.rawDuration, job.passed]);
  const sameStation = f === 1 || f === 3;
  assert.deepEqual([job.legs, job.distance], sameStation ? [5, 3260] : [6, 3920]);
  const rawB = r.marks.find((m) => m[1] === 4)[0],
    rawC = r.marks.find((m) => m[1] === 7)[0];
  const b = stage(job, 'B 供液'),
    c = stage(job, 'C 交接');
  near(b, rawB);
  near(c, rawC + fillTime(dose));
  near(job.duration, r.duration + fillTime(dose) + instrumentTime);
  const times = job.stages.map((s) => s.t);
  for (const [start, svc] of [
    [b, supply(dose)],
    [c, instrument()],
  ]) {
    for (const { t, dt } of svc.labels) times.push(start + t, start + t + dt / 2);
    times.push(start + svc.duration);
  }
  for (let t = 0; t < job.duration; t += 0.05) times.push(t);
  sample(job, times, (s, t, prev) => {
    assert.ok(s.rawTime >= prev.rawTime - eps);
    near(s.delivered, atDose(t - b, dose));
    const elapsed = (start, duration) => Math.max(0, Math.min(duration, t - start));
    near(s.rawTime, t - elapsed(b, fillTime(dose)) - elapsed(c, instrumentTime));
    if (t >= b && t < b + fillTime(dose)) {
      assert.equal(s.station, 'B');
      assert.equal(s.name, supply(dose).at(t - b).name);
    } else if (t >= c && t < c + instrumentTime) {
      assert.equal(s.station, 'C');
      assert.equal(s.name, instrument().at(t - c).name);
    } else {
      assert.equal(s.station, null);
      assert.equal(s.name, r.marks.findLast((m) => m[0] <= s.rawTime)[2]);
    }
  });
  return job.index;
}

for (const [id, f] of orders) {
  test(`${id} · I0${f} → O0${6 - f} · 8 mL 配对工单`, () => {
    checkIsland(island(id, f, 8));
    checkFleet(id, f, 8);
  });
}
for (const dose of [1, 15]) {
  test(`${dose} mL 改量不改变运输时间或原档索引`, () => {
    const job = island('gl100', 5, dose);
    checkIsland(job);
    near(job.rawDuration, island('gl100', 5, 8).rawDuration);
    assert.equal(checkFleet('gl100', 5, dose), fleet('gl100', 5, 8).index);
  });
}

const stops = {
  // Holder, transfers, source drawer, read code (null = requested), station slide, receipt, delivered mL.
  busy: ['I', 0, 0, '待核', 0, '未送入', 0],
  half: ['I', 0, 0.5, '待核', 0, '未送入', 0],
  wrong: ['I', 0, 1, 'Q99', 0, '未送入', 0],
  empty: ['B', 2, 0, null, 0, '未送入', 0],
  lost: ['C', 3, 0, null, 1, '完成状态待核', 8],
  lock: ['C', 3, 0, null, 0, '等待许可', 8],
};
for (const [fault, [holder, legs, src, read, slide, receipt, dose]] of Object.entries(stops)) {
  test(`${faults[fault]} · 15 单均在许可边界停止`, () => {
    for (const [id, f] of orders) {
      const job = island(id, f, 8, fault);
      const stop = stage(job, '停止');
      assert.ok(job.stopped);
      assert.equal(job.at(stop - eps).stop, '');
      const s = job.at(job.duration);
      assert.deepEqual(s, { ...job.at(stop), t: job.duration });
      assert.deepEqual(
        [s.stop, s.holder, job.legs, s.src, s.read, s.slide, s.receipt, s.delivered],
        [job.stopped, holder, legs, src, read ?? job.target, slide, receipt, dose],
      );
      assert.equal(s.gap, arm.open);
      assert.equal(s.reserved, fault !== 'busy');
      assert.equal(job.events.filter((e) => e.action === '供液完成').length, dose ? 1 : 0);
      assert.deepEqual(
        job.events.filter((e) => e.action.startsWith('取离')).map((e) => e.action),
        ['取离 I', '取离 A', '取离 B'].slice(0, legs),
      );
      sample(
        job,
        job.segments.flatMap(({ t, dt }) => [t, t + dt / 2]),
        (frame) => {
          assert.equal(frame.dst, 0);
          assert.notEqual(frame.receipt, '允许取回');
          assert.ok(frame.delivered <= dose && frame.water >= 0);
          near(frame.water + frame.delivered, job.water);
          if (frame.holder === 'arm') assert.equal(frame.read, job.target);
          if (!dose) assert.ok(!frame.flow);
        },
      );
    }
  });
}

test('未知工单和越界参数在排程前拒绝', () => {
  assert.deepEqual(bottleIds, ids);
  assert.deepEqual(Object.keys(faults).sort(), ['none', ...Object.keys(stops)].sort());
  for (const plan of [fleet, island]) {
    assert.throws(() => plan('other', 1, 8), RangeError);
    for (const f of [0, 2.5, 6]) assert.throws(() => plan('gl100', f, 8), RangeError);
    for (const dose of [0, 1.5, 16, NaN]) assert.throws(() => plan('gl100', 1, dose), RangeError);
  }
  assert.throws(() => island('gl100', 1, 8, 'toString'), RangeError);
});

test('构建只保留 v3 的 15 组正常工单与同索引轨迹，排除 v2、附加及扰动档案', async () => {
  assert.equal(nominal.length, 15);
  assert.deepEqual(
    orders.map(([id, f]) => fleet(id, f, 8).index).sort((a, b) => a - b),
    nominal,
  );
  // Exercise the actual build hook without installing esbuild or producing a viewer.
  let load;
  fleetArchives.setup({
    onLoad({ filter }, handler) {
      load = async (file) => {
        const path = new URL('../' + file + '.json', import.meta.url).pathname;
        assert.ok(filter.test(path), path);
        const data = await handler({ path });
        assert.equal(data.loader, 'json');
        return JSON.parse(data.contents);
      };
    },
  });
  assert.deepEqual(await load('v2/checks'), { runs: [] });
  assert.deepEqual(await load('v2/traces'), []);
  assert.deepEqual(await load('v3/extra'), { runs: [], traces: [] });
  const { runs } = await load('v3/checks'),
    packed = await load('v3/traces');
  assert.equal(runs.length, checks.runs.length);
  assert.equal(packed.length, checks.runs.length);
  for (let i = 0; i < runs.length; i++) {
    const keep = nominal.includes(i);
    assert.deepEqual(runs[i], keep ? checks.runs[i] : null, 'run ' + i);
    assert.equal(packed[i], keep ? traces[i] : null, 'trace ' + i);
    if (keep) assert.ok(packed[i]?.length);
  }
});

test('台架结果与源文件哈希一致，12 项诊断包含失败记录', () => {
  const { meta, cases } = grip;
  for (const path of ['./grip.py', '../../../library/parts/v1.json', '../../../library/contact-v2.json']) {
    const bytes = readFileSync(new URL(path, import.meta.url));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), meta.sha256[path.split('/').at(-1)], path);
  }
  assert.equal(meta.padLimitN, arm.forceLimitPerFingerN);
  assert.equal(meta.neckDiameterMM, arm.neckDiameter);
  assert.equal(meta.contactBelowTopMM, arm.contactOffset);
  assert.deepEqual(meta.padSizeMM, [arm.fingerThickness, arm.padHeight, arm.fingerDepth]);
  assert.equal(cases.length, 12);
  for (const id of ids)
    for (const mu of [0.58, 0.15])
      for (const dt of [0.001, 0.0005]) {
        const row = cases.find((r) => r.id === id && r.mu === mu && r.dt === dt);
        assert.ok(row);
        assert.ok(row.peakFingerDriveN <= meta.padLimitN);
        assert.equal(row.passed, row.failures.length === 0);
        assert.equal(
          row.passed,
          row.minPadNormalInTravelN > 0 &&
            row.minTravelHeightMM >= 195 &&
            row.peakTravelTiltDeg <= 10 &&
            row.supportedAndReleased &&
            row.peakSettledErrorMM <= 5,
        );
      }
  assert.deepEqual(
    cases.filter((r) => !r.passed).map((r) => [r.id, r.mu]),
    [
      ['gl500', 0.15],
      ['gl500', 0.15],
    ],
  );
});

test('供液塔必须给滑座和导轨让位，退回原落地塔时能复现干涉', () => {
  const q = island('gl500', 4);
  const result = audit(q);
  assert.ok(result.ok);
  near(result.minClearance, 3);
  near(result.minRailGap, 10);
  near(result.minNestGap, 17);
  near(result.bottleDistance - result.distance, 2 * L.drawerTravel + 4 * L.nestTravel);
  const tower = L.obstacles.find((o) => o.name === 'B.tower');
  const snapshot = structuredClone(tower);
  try {
    tower.center[1] = 158;
    tower.size[1] = 316;
    const r = audit(q);
    assert.equal(r.ok, false);
    assert.ok(r.issues.includes('滑座干涉 B / B.tower'));
    assert.ok(r.issues.includes('导轨干涉 B / B.tower'));
  } finally {
    Object.assign(tower, snapshot);
  }
});

test('审计能识别夹持、供液和许可的反例', () => {
  const q = island();
  for (const [at, issue] of [
    [(s) => (s.holder === 'arm' ? { ...s, gap: arm.open } : s), '带载约束'],
    [(s) => (s.flow ? { ...s, slide: 0.9 } : s), '供液联锁'],
    [(s) => (s.receipt === '允许取回' ? { ...s, receipt: '等待许可' } : s), '仪器未授权'],
  ]) {
    const r = audit({ ...q, at: (t) => at(q.at(t)) });
    assert.ok(!r.ok && r.issues.includes(issue));
  }
});

test('批次记录与输入版本一致，15 对工单和 90 个停止检查分列', () => {
  for (const [path, hash] of Object.entries(batch.metadata.sha256)) {
    const data = readFileSync(new URL(path, import.meta.url));
    assert.equal(createHash('sha256').update(data).digest('hex'), hash, path);
  }
  assert.equal(batch.rows.length, 15);
  assert.equal(batch.probes.length, 90);
  assert.equal(batch.summary.faults.passed, 90);
  for (const r of batch.rows) {
    assert.ok(r.audit.ok && r.sensitivity.ok && r.fleet.passed);
    near(r.island.bottleDistance - r.island.distance, 1088);
    near(r.island.duration - r.fleet.duration, r.island.rawDuration - r.fleet.rawDuration);
  }
});

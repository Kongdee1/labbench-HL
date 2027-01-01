// Sampled kinematics, mm, s, rad, mL. This is not continuous collision detection.
// Products of an XZ rounded rectangle and a Y interval represent the envelopes.
// A point with radius is a cylinder. Boxes have radius 0.
import { arm, L, service, slot, spec } from './engine.js';

const eps = 1e-7;
const near = (a, b) => Math.abs(a - b) < eps;
const inside = (x, lo, hi) => x >= lo - eps && x <= hi + eps;
const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
const joints = (s) => [s.a, s.b - s.a, -s.b];

function obstacles(q) {
  const fixed = L.obstacles.map(({ name, center: [x, y, z], size: [w, h, d] }) => ({
    name,
    x,
    z,
    w: w / 2,
    d: d / 2,
    r: 0,
    lo: y - h / 2,
    hi: y + h / 2,
  }));
  function cylinder(name, x, z, r, lo, hi) {
    fixed.push({ name, x, z, w: 0, d: 0, r, lo, hi });
  }
  cylinder('B.nozzle', 0, -557, 6, 203, 214);
  cylinder('mast', 0, 0, arm.baseRadius, 0, 467); // include base at all heights
  const other = spec('gl250');
  if (q.fault === 'busy')
    cylinder('O0' + q.to, ...slot('O', q.to, 0), other.diameter / 2, L.deckY, L.deckY + other.height + 10);
  const neighbors = fixed.length;
  for (let i = 1; i <= L.slotZ.length; i++) {
    if (i !== q.f)
      cylinder('I0' + i, ...slot('I', i, 0), other.diameter / 2, L.deckY, L.deckY + other.height + 10); // capped, full OD through cap
  }
  return { fixed, neighbors };
}

// Euclidean clearance outside the volumes. Non-positive values denote contact.
function clearance(o, x, z, w, d, r, lo, hi) {
  const dx = Math.abs(o.x - x) - o.w - w;
  const dz = Math.abs(o.z - z) - o.d - d;
  const h = (dx > 0 && dz > 0 ? Math.sqrt(dx * dx + dz * dz) : Math.max(dx, dz)) - r - o.r;
  const y = Math.max(lo - o.hi, o.lo - hi);
  return h > 0 && y > 0 ? Math.sqrt(h * h + y * y) : Math.max(h, y);
}

// A fault must interrupt the nominal prefix. Its stop is not a successful delivery.
function checkEvents(q, fail) {
  const plan = [
    `预留 I0${q.f} / O0${q.to}`,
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
  ];
  const count = { busy: 0, half: 1, wrong: 2, empty: 6, lost: 9, lock: 9, none: 13 }[q.fault];
  const expected = plan.slice(0, count);
  if (q.fault === 'lost') expected.push('失联');
  if (q.stopped) expected.push(q.stopped);
  if (
    !!q.stopped !== (q.fault !== 'none') ||
    !same(
      q.events.map((e) => e.action),
      expected,
    )
  )
    fail('事件顺序');
  let last = -1;
  for (const e of q.events) {
    const s = q.at(e.t);
    if (e.t < last || e.t > q.duration || e.holder !== s.holder || !near(e.delivered, s.delivered))
      fail('事件与状态不符');
    last = e.t;
    if (/^(取离|支撑)/.test(e.action)) {
      const seat = e.action.slice(-1);
      const [x, z] = seat === 'I' ? slot('I', q.f, 1) : seat === 'O' ? slot('O', q.to, 1) : (L[seat] ?? []);
      if (
        !near(s.tcp[0], x) ||
        !near(s.tcp[1], z) ||
        !near(s.x, x) ||
        !near(s.z, z) ||
        !near(s.y, L.deckY + spec(q.id).height - arm.contactOffset) ||
        !near(s.gap, arm.neckDiameter) ||
        !near(s.slide, 0) ||
        (seat === 'I' && !near(s.src, 1)) ||
        (seat === 'O' && !near(s.dst, 1))
      )
        fail('交接未对正');
      if (seat === 'C' && e.action === '取离 C' && s.receipt !== '允许取回') fail('仪器未授权');
    }
    if (e.action === '供液完成' && (s.holder !== 'B' || !near(s.delivered, q.dose))) fail('供液回执');
    if (e.action === '允许取回' && (s.holder !== 'C' || s.receipt !== '允许取回')) fail('许可回执');
  }
  return count;
}

export function audit(q, dt = 0.01) {
  if (!Number.isFinite(dt) || dt <= 0) throw RangeError('采样步长必须为正有限数');
  const issues = new Set();
  const fail = (reason) => issues.add(reason);
  const count = checkEvents(q, fail);
  const bottle = spec(q.id),
    { fixed, neighbors } = obstacles(q);
  const reserveAt = count ? q.events[0]?.t : Infinity;
  if (!near(q.water, q.fault === 'empty' ? q.dose / 2 : service.waterStart)) fail('初始储水');
  const peakAngular = [0, 0, 0],
    receipts = [];
  let samples = 0,
    distance = 0,
    bottleDistance = 0,
    peakTip = 0,
    peakVertical = 0;
  let minNestGap = Infinity,
    nestClosest = '',
    minRailGap = Infinity,
    railClosest = '';
  let minClearance = Infinity,
    closest = '',
    previous,
    fills = 0;

  function record(gap, part, obstacle) {
    if (gap < minClearance) {
      minClearance = gap;
      closest = part + ' / ' + obstacle;
    }
    if (gap <= 0) fail('干涉 ' + part + ' / ' + obstacle);
  }
  // Check the entire straight swept volumes of both slides plus their fixed
  // tracks, including the two ends of travel. The upper disk fits this box.
  const [w, h, d] = L.nestSize,
    [rw, rh, rd] = L.trackSize;
  for (const name of ['A', 'B', 'C']) {
    const [x, z] = L[name],
      travel = name === 'A' ? 0 : L.nestTravel;
    for (const o of fixed.slice(0, neighbors)) {
      const gap = clearance(o, x, z - travel / 2, w / 2, (d + travel) / 2, 0, L.deckY - h, L.deckY);
      const rail = clearance(o, x, z - travel / 2, rw / 2, (rd + travel) / 2, 0, 0, rh);
      if (gap < minNestGap) {
        minNestGap = gap;
        nestClosest = name + ' / ' + o.name;
      }
      if (rail < minRailGap) {
        minRailGap = rail;
        railClosest = name + ' / ' + o.name;
      }
      if (gap <= 0) fail('滑座干涉 ' + name + ' / ' + o.name);
      if (rail <= 0) fail('导轨干涉 ' + name + ' / ' + o.name);
    }
  }
  function sweep(s) {
    // Upper links start at Y=467, above the external fixtures and bottles.
    // The wrist may cross link 1. Project its center onto the finite link axis.
    const [x, z] = s.tcp,
      { y } = s;
    const ux = Math.cos(s.a),
      uz = Math.sin(s.a);
    const along = Math.max(0, Math.min(arm.L1, x * ux + z * uz));
    record(Math.hypot(x - along * ux, z - along * uz) - 65 - 39, 'wrist', 'link1');
    // Conservative boxes include the wider finger shoes. Excludes designed
    // contacts (tool with its own bottle, decks, nests), drawer hardware, wires,
    // flexible parts, tipping, slippage and fluid dynamics.
    // A single five-pocket tray moves all four unselected bottles together.
    const drawerX = slot('I', q.f, s.src)[0];
    for (let i = neighbors; i < fixed.length; i++) fixed[i].x = drawerX;
    for (const o of fixed) {
      record(
        clearance(o, s.x, s.z, 0, 0, bottle.diameter / 2, s.bottom, s.bottom + bottle.height),
        'bottle',
        o.name,
      );
      record(clearance(o, x, z, arm.palmWidth / 2, arm.palmDepth / 2, 0, y + 30, y + 70), 'palm', o.name);
      record(clearance(o, x, z, 0, 0, 21, y + 70, y + 565), 'quill', o.name);
      const offset = s.gap / 2 + 6.5;
      record(clearance(o, x - offset, z, 6.5, 13.5, 0, y - arm.padHeight / 2, y + 30), 'jaw-L', o.name);
      record(clearance(o, x + offset, z, 6.5, 13.5, 0, y - arm.padHeight / 2, y + 30), 'jaw-R', o.name);
    }
  }
  function sample(t) {
    const s = q.at(t),
      angles = joints(s);
    samples++;
    if (!inside(s.y, arm.minY, arm.maxY) || !inside(s.gap, arm.neckDiameter, arm.open))
      fail('升降或夹指行程');
    if (angles.some((v, i) => !inside(v, ...arm.jointRanges[i]))) fail('关节角度');
    if (previous) {
      const elapsed = t - previous.t;
      const delta = Math.hypot(s.tcp[0] - previous.tcp[0], s.tcp[1] - previous.tcp[1]);
      const before = joints(previous);
      if (previous.holder === 'arm') distance += delta;
      bottleDistance += Math.hypot(s.x - previous.x, s.z - previous.z);
      peakTip = Math.max(peakTip, delta / elapsed);
      peakVertical = Math.max(peakVertical, Math.abs(s.y - previous.y) / elapsed);
      for (let i = 0; i < angles.length; i++)
        peakAngular[i] = Math.max(peakAngular[i], Math.abs(angles[i] - before[i]) / elapsed);
      const added = s.delivered - previous.delivered;
      if (!inside(added, 0, elapsed * service.fillRate) || (added > eps && !(s.flow || previous.flow)))
        fail('供液速率');
      if (s.flow && !previous.flow) fills++;
    }
    if (s.reserved !== (t >= reserveAt && (q.stopped !== '' || t < q.duration))) fail('预留状态');
    if (
      s.holder === 'arm' &&
      (!s.reserved ||
        s.read !== q.target ||
        !near(s.gap, arm.neckDiameter) ||
        !near(s.x, s.tcp[0]) ||
        !near(s.z, s.tcp[1]) ||
        !near(s.bottom, s.y - bottle.height + arm.contactOffset))
    )
      fail('带载约束');
    if (s.holder !== 'arm' && !near(s.bottom, L.deckY)) fail('支撑高度');
    if (
      ![s.src, s.dst, s.slide].every((v) => inside(v, 0, 1)) ||
      (s.slide > eps && !['B', 'C'].includes(s.holder))
    )
      fail('接收座或抽屉越界');
    if (
      s.flow &&
      (s.holder !== 'B' ||
        !near(s.slide, 1) ||
        !near(s.x, 0) ||
        !near(s.z, -557) ||
        s.read !== q.target ||
        !s.reserved)
    )
      fail('供液联锁');
    if (
      !inside(s.delivered, 0, q.dose) ||
      !near(s.delivered + s.water, q.water) ||
      s.water < 0 ||
      !near(s.volume, bottle.capacityML * 0.8 + s.delivered) ||
      s.volume > bottle.capacityML
    )
      fail('水量守恒或容量');
    if (s.receipt !== receipts.at(-1)) {
      receipts.push(s.receipt);
      if (s.receipt !== '未送入' && s.holder !== 'C') fail('仪器回执时未落座');
    }
    sweep(s);
    previous = s;
  }
  // Subdivide each segment separately so all hand-off boundaries are exact.
  for (const part of q.segments) {
    const n = Math.ceil(part.dt / dt);
    for (let k = 0; k < n; k++) sample(part.t + (part.dt * k) / n);
  }
  sample(q.duration);
  if (
    !(
      peakTip <= arm.tipSpeed + eps &&
      peakVertical <= arm.verticalSpeed + eps &&
      peakAngular.every((v, i) => v <= arm.angularSpeed[i] + eps)
    )
  )
    fail('速度越界');

  const end = previous,
    filled = count >= 7;
  if (fills !== Number(filled) || !near(end.delivered, filled ? q.dose : 0)) fail('供液次数或总量');
  const expected = ['未送入'];
  if (count >= 9) {
    expected.push('已落座', '等待接收', '已接收 · 运行中');
    if (q.fault === 'lost') expected.push('完成状态待核');
    else expected.push('已完成 · 未释放', '等待许可');
    if (!q.stopped) expected.push('允许取回');
  }
  if (!same(receipts, expected)) fail('仪器交接顺序');
  if (!q.stopped) {
    const [x, z] = slot('O', 6 - q.f, 0);
    if (!near(bottleDistance - distance, 2 * L.drawerTravel + 4 * L.nestTravel)) fail('辅助带载行程');
    if (
      q.to !== 6 - q.f ||
      q.target !== 'Q0' + q.f ||
      end.holder !== 'O' ||
      end.read !== q.target ||
      !near(end.x, x) ||
      !near(end.z, z) ||
      end.reserved ||
      end.src ||
      end.dst ||
      end.slide ||
      !near(end.gap, arm.open) ||
      !end.tcp.every((v, i) => near(v, L.park[i]))
    )
      fail('归还状态');
  }
  return {
    ok: !issues.size,
    distance,
    bottleDistance,
    issues: [...issues],
    samples,
    minNestGap,
    nestClosest,
    minRailGap,
    railClosest,
    minClearance,
    closest,
    peakTip,
    peakVertical,
    peakAngular,
  };
}

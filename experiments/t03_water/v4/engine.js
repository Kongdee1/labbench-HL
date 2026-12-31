// Units: mm, s, µL, mg, g/mL, mPa·s. +X right, +Y back, +Z up.
// This is an engineering demonstrator, independent of the frozen P4.1 benchmark.
export const media = [
  ['水', 'H₂O', 0.9982, 1.002, '#188ec2'],
  ['PBS', '1×', 1.01, 1.023, '#258f9e'],
  ['甘油', '纯液', 1.26, 1412, '#cf8c30'],
  ['氯化钠', 'NaCl', 1.14, 0.88, '#ebf3fa'],
  ['酵母干粉', '干粉', 0.65, 0.68, '#bc8441'],
  ['酵母培养基', '干粉', 0.55, 0.55, '#e5bb6e'],
].map(([name, tag, rho, prop, color], i) => ({ name, tag, rho, prop, color, powder: i >= 3 }));
export const S = [55, 132],
  T = [215, 173],
  W = [121, 49],
  HIGH = 167,
  PAN = 74;
export const xyz = (point, z) => [...point, z];
export const stages = ['准备', '取样', '转移', '分配', '称量', '排余', '核验'];
export const round = (v) => Math.round(v * 1000) / 1000,
  meter = (v) => Math.round(v * 10) / 10;
export const area = Math.PI * 19 ** 2;
export const base = 50,
  floor = base + 2,
  sourceLevel = (volume) => floor + volume / area;
export const rim = (tube) => PAN + (tube ? 4 + 38.9 : 60);
export const config = (i) => ({ id: i, rho: media[i].rho, prop: media[i].prop, target: 500, tube: i < 3 });
export function validate(c) {
  const p = media[c.id]?.powder;
  if (!media[c.id] || ![c.target, c.prop, c.rho].every(Number.isFinite)) return '请填写完整参数。';
  if (c.rho < 0.2 || c.rho > 2.5) return '密度范围为 0.2–2.5 g/mL。';
  if (p ? c.prop < 0.1 || c.prop > 1 : c.prop < 0.5 || c.prop > 2000)
    return p ? '流动系数范围为 0.1–1。' : '黏度范围为 0.5–2,000 mPa·s。';
  if (c.target < 100 || c.target > 2000) return '目标范围为 100–2,000 mg。';
  if (p && c.tube) return '粉末取样头与管口不匹配，请使用烧杯。';
  if (c.tube && c.target / c.rho > 1200) return '超过 EP 管工作上限 1,200 µL，请减量或改用烧杯。';
  return '';
}
export const smooth = (p) => p * p * p * (10 + p * (6 * p - 15));
export function plan(c) {
  const invalid = validate(c);
  if (invalid) throw Error(invalid);
  const powder = media[c.id].powder,
    vis = powder ? 0 : Math.log10(1 + c.prop) / 3.3;
  const tolerance = c.target * 0.002,
    events = [],
    initial = 36000 * c.rho;
  const within = (delta) => Math.abs(delta) <= tolerance + 1e-10; // inclusive at floating-point ties
  const state = { t: 0, pos: xyz(S, HIGH), src: initial, load: 0, cup: 0, waste: 0, reading: 0 };
  function add(stage, label, duration, delta = {}, kind = '', detail = '') {
    const a = { ...state };
    Object.assign(state, delta, { t: state.t + duration });
    events.push({ stage, label, kind, detail, a, b: { ...state } });
  }
  const same = (p, q) => p[0] === q[0] && p[1] === q[1];
  function move(stage, label, pos) {
    const [x, y, z] = pos;
    const distance = Math.hypot(...pos.map((v, i) => v - state.pos[i]));
    if (!distance) return;
    const horizontal = !same(pos, state.pos);
    if (
      x < 0 ||
      y < 0 ||
      x > 300 ||
      y > 300 ||
      z > 180 ||
      z < 0 ||
      (horizontal && (state.pos[2] < HIGH || z < HIGH))
    )
      throw Error('轴行程或净空不足');
    // Minimum jerk profile, peak speed = 1.875 d/T, peak acceleration < 5.78 d/T².
    const vmax = horizontal ? 260 : 150;
    add(
      stage,
      label,
      Math.max(0.45, (1.875 * distance) / vmax, Math.sqrt((5.78 * distance) / 800)),
      { pos },
      'move',
    );
  }
  function clear(stage) {
    move(stage, '提升至转移高度', xyz(state.pos.slice(0, 2), HIGH));
  }
  function dispose() {
    if (!state.load) return;
    clear(5);
    move(5, '转至废料杯', xyz(W, HIGH));
    move(5, '对准废料杯', xyz(W, 119));
    add(5, powder ? '排出余粉' : '排出余液', 0.65, { waste: state.waste + state.load, load: 0 }, 'discard');
    clear(5);
  }
  const verify = (msg) => {
    add(4, msg, 1.25 + vis * 0.6, { reading: meter(state.cup) }, 'weigh');
  };
  add(0, '确认接收容器并去皮', 0.85, {}, 'zero');
  let gain = 1,
    doses = 0,
    trips = 0,
    returned = false;
  // The controller receives the stable balance indication and an estimated tool load.
  while (doses < 24) {
    const gap = c.target - state.reading;
    // Keep half a display division in reserve when approaching from below.
    if (within(gap) && (gap <= 0 || gap + 0.05 <= tolerance + 1e-10)) break;
    if (gap < 0) {
      if (powder || returned) break;
      dispose();
      move(4, '回到接收位', xyz(T, HIGH));
      const level = liquidTop(c, state.reading);
      // Do not draw from a very shallow layer or touch the vessel floor.
      if (level < (c.tube ? PAN + 5 + 2 : PAN + 2 + 2)) break;
      move(4, '接近液面', xyz(T, meter(level - 1)));
      const back = round(Math.min(state.cup, Math.max(c.rho, -gap), 1000 * c.rho));
      add(4, '超量回吸', 1, { load: back, cup: state.cup - back }, 'return');
      returned = true;
      clear(4);
      verify('回吸后复核');
      continue;
    }
    if (state.load < Math.max(1, c.rho)) {
      dispose();
      clear(1);
      move(1, '返回来源位', xyz(S, HIGH));
      const vol = Math.min(1000, Math.ceil((1.13 * gap) / c.rho + 12));
      const z = meter(sourceLevel(state.src / c.rho) - (powder ? 13 : 3.5));
      if (z <= floor + 1 || state.src / c.rho < vol) break;
      move(1, powder ? '探头进入粉床' : '液面定位与浸入', xyz(S, z));
      const picked = round(vol * c.rho * (powder ? 0.73 + 0.24 * c.prop : 1 - 0.035 * vis));
      add(
        1,
        powder ? '计量腔取粉' : '活塞吸取',
        0.55 + (vol / 650) * (powder ? 1.2 / c.prop : 1 + 2.7 * vis),
        { load: picked, src: state.src - picked },
        'sample',
        vol + ' µL',
      );
      trips++;
      clear(2);
      move(2, '水平转移', xyz(T, HIGH));
      move(2, '对准接收口', xyz(T, meter(rim(c.tube) + (powder ? 6 : 3))));
    }
    if (!same(state.pos, T) || state.pos[2] < rim(c.tube)) throw Error('未对准接收口');
    const old = state.reading;
    // A 7% reserve smaller than one piston increment cannot be topped up.
    const coarse = gap > 12 && (powder || 0.07 * gap >= c.rho);
    const desired = (Math.round((((coarse ? 0.93 : 1) * gap) / gain / c.rho) * 10) / 10) * c.rho;
    // The powder gate controls open time. A full-cycle pulse can empty a
    // partly filled chamber. Only the liquid piston is limited by its stroke.
    const command = Math.min(powder ? 1000 * c.rho : state.load, Math.max(powder ? 0.08 : c.rho, desired));
    // Simplified transfer loss, packing and minimum increment, not a fluid solver.
    const factor = powder
      ? (0.74 + 0.26 * c.prop) * (1 + 0.013 * Math.sin(1.9 * doses))
      : 1 - 0.057 * vis - 0.003;
    const quantum = powder ? 0.12 : 0.001;
    const amount = round(Math.min(state.load, Math.round((command * factor) / quantum) * quantum));
    if ((state.cup + amount) / c.rho > (c.tube ? 1500 : 50000) || amount <= 0) break;
    const time = 0.38 + (amount / c.rho / 560) * (powder ? 1 / c.prop : 1 + 3.2 * vis);
    add(
      3,
      doses === 0 ? '首轮分配' : '反馈补加',
      time,
      { load: round(state.load - amount), cup: round(state.cup + amount) },
      'dose',
      command.toFixed(1) + ' mg',
    );
    doses++;
    verify('等待稳定读数');
    if (command > 10 && state.load > 0)
      gain = Math.min(1.2, Math.max(0.5, (state.reading - old) / command));
  }
  dispose();
  clear(5);
  const ok = within(state.cup - c.target) && within(state.reading - c.target);
  add(6, ok ? '交付合格' : '未达到目标', 0.7, {}, 'finish');
  const end = state.t;
  return { c, initial, events, doses, trips, tolerance, end, ok, final: state };
}
// EP inner volume approximation: 17 mm frustum followed by an 8.7 mm bore.
export function tubeVolume(h) {
  const t = Math.min(h, 17),
    r = 1.45 + ((4.35 - 1.45) * t) / 17;
  return (Math.PI * t * (1.45 ** 2 + 1.45 * r + r * r)) / 3 + Math.max(0, h - 17) * Math.PI * 4.35 ** 2;
}
export function tubeHeight(v) {
  let a = 0,
    b = 37.8;
  for (let i = 0; i < 24; i++) {
    let h = (a + b) / 2;
    if (tubeVolume(h) > v) b = h;
    else a = h;
  }
  return (a + b) / 2;
}
export const liquidTop = (c, m) =>
  c.tube ? PAN + 5.1 + tubeHeight(m / c.rho) : PAN + 2 + m / c.rho / area;
export function sample(plan, t) {
  t = Math.max(0, Math.min(t, plan.end));
  const e = plan.events.find((e) => e.b.t > t) || plan.events.at(-1);
  const { a, b, kind } = e,
    u = (t - a.t) / (b.t - a.t),
    p = smooth(u);
  const s = { t, e, u, pos: a.pos.map((n, i) => n + (b.pos[i] - n) * p) };
  for (const k of ['src', 'load', 'cup', 'waste']) s[k] = a[k] + (b[k] - a[k]) * p;
  s.reading = a.reading;
  if (kind === 'weigh') {
    const delayed = a.reading + (a.cup - a.reading) * smooth(0.86);
    s.reading = meter(b.reading + (delayed - b.reading) * Math.exp(-9 * u) * Math.cos(6 * u));
  }
  if (kind === 'dose' || kind === 'return')
    s.reading = meter(a.cup + (b.cup - a.cup) * smooth(Math.max(0, u - 0.14)));
  return s;
}

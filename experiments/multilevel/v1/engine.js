// Coordinates in mm. X right, Y up, Z toward viewer. A pallet position is the centre of its feet.
import parts from '../../../library/parts/v1.json' with { type: 'json' };
import instruments from '../../../library/instruments/v1.json' with { type: 'json' };
export const inventory = { ...parts, ...instruments };
export const spec = (id) => inventory[id].spec;
export const rack = spec('rack'),
  tray = spec('tray'),
  fork = spec('fork'),
  pump = spec('dispenser'),
  car = spec('car');
export const xs = [-rack.width, 0, rack.width],
  Y = (f) => rack.first + rack.pitch * (f - 1);
export const [ab, bc] = spec('bridge').levels,
  A = spec('reader').floor,
  B = pump.floor,
  C = spec('check').floor;
export const bottles = ['gl100', 'gl250', 'gl500'];
export const pad = Y(B) + tray.height;
export const area = (id) => Math.PI * (spec(id).diameter / 2 - spec(id).estimate.wall) ** 2;
export const liquidHeight = (id, uL) => spec(id).estimate.bottom + uL / area(id);
export const phases = ['货架取出', 'A 核验', '二层交接', 'B 取液', 'B 分配', '四层交接', 'C 复核', '入库'];
export const defaults = { id: 'gl250', from: 4, to: 2, volume: 800, fault: 'none' };
const clamp = (x) => Math.max(0, Math.min(1, x));
const ease = (x) => x * x * x * (10 + x * (-15 + 6 * x));
function validate(c) {
  if (
    !bottles.includes(c.id) ||
    ![c.from, c.to].every((f) => Number.isInteger(f) && f >= 1 && f <= rack.levels) ||
    !Number.isFinite(c.volume) ||
    c.volume < pump.volumeUL[0] ||
    c.volume > pump.volumeUL[1] ||
    !['none', 'jam', 'spill'].includes(c.fault)
  )
    throw Error('配置超出原型范围');
  const bottle = spec(c.id);
  if (
    bottle.height + tray.height + fork.lift + 32 >= rack.pitch ||
    bottle.diameter > tray.width ||
    Math.max(rack.front - rack.rear, rack.width / 2) > fork.reach
  )
    throw Error('托盘、行程或层间净空不匹配');
  const low = liquidHeight(c.id, bottle.capacityML * 800 - c.volume) - pump.immersion;
  if (pump.clear - low > pump.travel || bottle.height - low >= pump.tipLength || pump.clear <= bottle.height)
    throw Error('吸头行程或净空不足');
}
// Approximate the tipping phase as a rigid cylinder rolling over a fixed bottom edge.
// Integrate from just beyond the balance angle. No rebound, sloshing or slip.
export function tipMotion(id) {
  const { height: h, diameter: d } = spec(id),
    r = d / 2;
  const inertia = (3 * r * r + h * h) / 12 + r * r + (h * h) / 4;
  const dt = 1 / 1000,
    angles = [Math.atan2(r, h / 2) + 0.035];
  let omega = 0,
    theta = angles[0];
  while (theta < Math.PI / 2 && angles.length < 2000) {
    omega += ((9810 * ((h / 2) * Math.sin(theta) - r * Math.cos(theta))) / inertia) * dt;
    theta = Math.min(Math.PI / 2, theta + omega * dt);
    angles.push(theta);
  }
  if (theta < Math.PI / 2) throw Error('侧倒未收敛');
  return {
    start: angles[0],
    duration: (angles.length - 1) * dt,
    angleAt(u) {
      const index = clamp(u) * (angles.length - 1),
        i = Math.floor(index);
      return angles[i] + ((angles[i + 1] ?? angles[i]) - angles[i]) * (index - i);
    },
  };
}
export function plan(config = {}) {
  const c = { ...defaults, ...config };
  validate(c);
  const capacity = spec(c.id).capacityML,
    initial = capacity * 800;
  const { front, rear } = rack,
    low = tray.foot - 4,
    carry = tray.foot + fork.lift;
  const start = {
    x: xs[0],
    y: Y(c.from),
    z: rear,
    owner: c.from === A ? 'A' : '入库架',
    angle: 0,
    source: initial,
    spill: 0,
    tool: 0,
    dest: 0,
    obstacle: 0,
    tip: pump.clear,
    head: 0,
    scan: 0,
    stream: 0,
  };
  xs.forEach((x, i) =>
    Object.assign(start, { ['y' + i]: Y([1, 5, 1][i]) + low, ['x' + i]: 0, ['z' + i]: 0, ['turn' + i]: 0 }),
  );
  const steps = [],
    marks = [],
    keys = Object.keys(start).filter((k) => typeof start[k] === 'number');
  let s = start,
    t = 0,
    phase = 0,
    halt = null;
  function step(name, dt, change = {}, info = {}) {
    let end = { ...s, ...change };
    steps.push({ phase, name, t, dt, start: s, end, ...info });
    t += dt;
    s = end;
  }
  function stage(n) {
    phase = n;
    marks[n] = t;
  }
  function up(i, f, loaded) {
    const target = Y(f) + (loaded ? carry : low),
      k = 'y' + i;
    if ((s.x !== xs[i] && loaded) || s['x' + i] || s['z' + i]) throw Error('伸叉未回中');
    if (s[k] !== target)
      step(
        'L' + (i + 1) + ' · 对准 ' + f + 'F',
        Math.abs(s[k] - target) / car.verticalSpeed + 0.43,
        { [k]: target, ...(loaded ? { y: Y(f) + fork.lift } : {}) },
        { vertical: i },
      );
  }
  function exchange(i, f, dx, dz, place, take, jam = false) {
    const tag = 'L' + (i + 1),
      ox = 'x' + i,
      oz = 'z' + i,
      oy = 'y' + i;
    up(i, f, !take);
    const fx = xs[i] + dx,
      fz = front + dz;
    if (
      Math.abs(s.x - (take ? fx : xs[i])) > 1e-6 ||
      Math.abs(s.z - (take ? fz : front)) > 1e-6 ||
      s.owner !== (take ? place : tag)
    )
      throw Error('交接位置或持有者不一致');
    const turn = dx === 0 ? 0 : Math.PI / 2;
    if (s['turn' + i] !== turn) step(tag + ' · 回中换向', 0.65, { ['turn' + i]: turn }, { turn: i });
    const move = (label, q, loaded, extra = {}) => {
      const seconds = Math.hypot(dx * q - s[ox], dz * q - s[oz]) / car.horizontalSpeed + 0.24;
      step(
        tag + ' · ' + label,
        seconds,
        { [ox]: dx * q, [oz]: dz * q, ...(loaded ? { x: xs[i] + dx * q, z: front + dz * q } : {}), ...extra },
        { fork: i },
      );
    };
    if (jam) {
      step('检测交接通道', 0.25, { obstacle: 1 });
      move('阻挡信号，制动', fork.jamStop / dx, true);
      halt = { type: 'jam', time: t };
      step('保持支撑 · 检查退路', 0.7, { obstacle: 0 });
      move('退回原位复核', 0, true);
    }
    move(take ? '空叉进入 ' + place : '送入 ' + place, 1, !take);
    step(
      take ? '接触托盘底面' : '支脚落座',
      0.32,
      { [oy]: Y(f) + tray.foot, ...(!take ? { y: Y(f) } : {}) },
      { fork: i },
    );
    step(
      take ? '举升离座' : '核对支撑并卸载',
      0.36,
      { [oy]: Y(f) + (take ? carry : low), ...(take ? { y: Y(f) + fork.lift, owner: tag } : {}) },
      { fork: i },
    );
    move(take ? '载物回中' : '空叉退出', 0, take, { owner: take ? tag : place });
  }
  const get = (i, f, to) => exchange(i, f, 0, rear - front, to, true);
  const put = (i, f, to) => exchange(i, f, 0, rear - front, to, false);
  function hand(i, f) {
    const target = 'H' + (i + 1) + (i + 2);
    const j = i + 1;
    // Queue the receiving car in parallel with the sender; no shared fork motion.
    const begin = steps.length;
    up(i, f, true);
    const k = 'y' + j,
      endY = Y(f) + low,
      elapsed = Math.abs(s[k] - endY) / car.verticalSpeed + 0.43;
    if (steps.length > begin) {
      const last = steps.at(-1);
      t -= last.dt;
      last.dt = Math.max(last.dt, elapsed);
      t += last.dt;
      last.end[k] = endY;
      last.name = 'L' + (i + 1) + ' / L' + (j + 1) + ' · 并行到 ' + f + 'F';
    } else up(j, f, false);
    exchange(i, f, rack.width / 2, 0, target, false, i === 0 && c.fault === 'jam');
    step(target + ' · 核对托盘与空叉信号', 0.72);
    exchange(j, f, -rack.width / 2, 0, target, true);
  }
  function scan(label) {
    step(label + ' · 扫描', 0.85, { scan: 1 });
    step(label + ' · 核对', 0.55, { scan: 0 });
  }
  function finish() {
    const duration = t;
    function at(time) {
      const pos = Math.max(0, Math.min(duration, time));
      const frame = steps.find((e) => pos < e.t + e.dt) || steps.at(-1);
      const { start: a, end: b } = frame,
        u = clamp((pos - frame.t) / frame.dt);
      const k = pos === duration ? 1 : frame.fall ? u * u : ease(u);
      const state = { ...a };
      for (const key of keys) state[key] = a[key] + (b[key] - a[key]) * k;
      if (frame.fall) state.angle = frame.fall.angleAt(u);
      if (u >= 1 || pos === duration) state.owner = b.owner;

      if (frame.pour) state.stream = Math.sin(Math.PI * u);
      return { ...state, time: pos, phase: frame.phase, name: frame.name, frame };
    }
    return { at, duration, steps, marks, config: c, halt, initial };
  }
  stage(0);
  if (c.from !== A) {
    get(0, c.from, '入库架');
    put(0, A, 'A');
  } else step('已在 A 入口 · 确认底托', 0.6);
  stage(1);
  scan('A · 条码及高度');
  get(0, A, 'A');
  stage(2);
  hand(0, ab);
  stage(3);
  put(1, B, 'B');
  step('B · 核对瓶口与液面', 0.8);
  if (c.fault === 'spill') {
    const fall = tipMotion(c.id);
    step('外部扰动 · 托盘内失稳', 0.42, { angle: fall.start });
    step(
      '容器侧倒 · 停止供液',
      fall.duration,
      { angle: Math.PI / 2, source: initial * 0.8, spill: initial * 0.2 },
      { fall },
    );
    step('泄漏告警 · 封锁共享区', 0.9, { source: initial * 0.25, spill: initial * 0.75 });
    halt = { type: 'spill', time: t };
    return finish();
  }
  const h = liquidHeight(c.id, initial) - pump.immersion;
  step('移液头 · 下探至液面下方', 1.65, { tip: h });
  step(
    '吸取 · 跟随液面',
    1.8,
    {
      source: initial - c.volume,
      tool: c.volume,
      tip: liquidHeight(c.id, initial - c.volume) - pump.immersion,
    },
    { aspirate: true },
  );
  step('移液头 · 提离瓶口', 1.25, { tip: pump.clear });
  stage(4);
  step('横移至接收杯', 1.45, { head: pump.offset });
  step('下降至杯口', 1.15, { tip: spec('beaker50').height - 6 });
  step('分配模拟水', 1.5, { tool: 0, dest: c.volume }, { pour: true });
  step('退出接收杯', 1.2, { tip: pump.clear });
  step('复核体积账本', 0.8);
  get(1, B, 'B');
  stage(5);
  hand(1, bc);
  stage(6);
  put(2, C, 'C');
  scan('C · 姿态及身份');
  stage(7);
  if (c.to !== C) {
    get(2, C, 'C');
    put(2, c.to, '出库架');
  }
  step('目标层 · 稳定确认', 0.85);
  return finish();
}
// Execution boundary for the viewer. A seek cannot skip a pending interlock.
export function cursor(route) {
  let time = 0,
    cleared = false;
  function limit() {
    return !cleared && route.halt ? route.halt.time : route.duration;
  }
  return {
    get time() {
      return time;
    },
    get limit() {
      return limit();
    },
    get cleared() {
      return cleared;
    },
    get fault() {
      return !cleared && time === limit() ? route.halt?.type : null;
    },
    seek(v) {
      if (!Number.isFinite(v)) throw Error('时间无效');
      time = Math.max(0, Math.min(limit(), v));
      return route.at(time);
    },
    release() {
      if (this.fault !== 'jam') return false;
      cleared = true;
      return true;
    },
  };
}

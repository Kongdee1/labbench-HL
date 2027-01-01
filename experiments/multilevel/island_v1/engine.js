import config from '../../../library/assemblies/island-b-v1.json' with { type: 'json' };
import parts from '../../../library/parts/v1.json' with { type: 'json' };
import { smooth, supply, instrument } from './service.js';

export const { arm, layout: L, service, bottleIds } = config;
export const spec = (id) => parts[id].spec;
export const faults = {
  none: '正常工单',
  busy: '目标格已占',
  half: '抽屉半开',
  wrong: '单件错码',
  empty: '固定水源不足',
  lost: '完成回执丢失',
  lock: '设备未释放',
};
export function slot(side, index, extension) {
  return [(side === 'I' ? -1 : 1) * (L.windowX + (1 - extension) * L.drawerTravel), L.slotZ[index - 1]];
}
// Absolute link angles, one continuous elbow branch. The wrist cancels forearm yaw.
export function inverse([x, z]) {
  const { L1, L2 } = arm;
  const c = (x * x + z * z - L1 * L1 - L2 * L2) / (2 * L1 * L2);
  if (Math.abs(c) > 1) throw RangeError('超出臂展');
  const elbow = Math.acos(c);
  const a =
    Math.atan2(z, x) - (x < 0 && z >= 0 ? 2 * Math.PI : 0) - Math.atan2(L2 * Math.sin(elbow), L1 + L2 * c);
  return { a, b: a + elbow };
}
export function forward({ a, b }) {
  return [arm.L1 * Math.cos(a) + arm.L2 * Math.cos(b), arm.L1 * Math.sin(a) + arm.L2 * Math.sin(b)];
}
const blend = (a, b, u) => a + (b - a) * u;
const location = { I: '入库匣', A: '核验座', B: '供液座', C: '仪器座', O: '归还匣', arm: '夹具' };
export function island(id = 'gl250', f = 4, dose = 8, fault = 'none') {
  if (
    !bottleIds.includes(id) ||
    !Number.isInteger(f) ||
    f < 1 ||
    f > 5 ||
    !Number.isInteger(dose) ||
    dose < 1 ||
    dose > 15 ||
    !Object.hasOwn(faults, fault)
  )
    throw RangeError('无效工单');
  const to = 6 - f;
  const target = 'Q0' + f;
  const height = spec(id).height,
    grip = height - arm.contactOffset;
  const low = L.deckY + grip,
    high = arm.carryBottom + grip;
  const water = fault === 'empty' ? dose / 2 : service.waterStart;
  const nodes = { I: slot('I', f, 1), A: L.A, B: L.B, C: L.C, O: slot('O', to, 1) };
  const segments = [],
    stages = [],
    events = [];
  let state = {
    ...inverse(L.park),
    y: high,
    gap: arm.open,
    src: 0,
    dst: 0,
    holder: 'I',
    read: '待核',
    reserved: false,
    receipt: '未送入',
    delivered: 0,
    slide: 0,
  };
  let time = 0,
    extra = 0,
    legs = 0,
    stopped = '';
  function mark(name) {
    stages.push({ t: time, name });
  }
  function event(action) {
    events.push({ t: time, action, holder: state.holder, delivered: state.delivered });
  }
  // Every segment is immutable and reversible by seeking. Completion events commit once.
  function step(name, dt, changes = {}, sample = null) {
    const start = state;
    const at = (u) => {
      const frame = { ...start, name };
      if (sample) Object.assign(frame, sample(u * dt));
      else
        for (const [key, value] of Object.entries(changes)) frame[key] = blend(start[key], value, smooth(u));
      return frame;
    };
    segments.push({ t: time, name, dt, at });
    time += dt;
    state = at(1);
  }
  function apply(changes, label) {
    state = { ...state, ...changes };
    event(label);
  }
  function stop(reason) {
    stopped = reason;
    mark('停止');
    event(reason);
    step(reason, 0.8);
  }
  function turn(dest, name) {
    const pose = inverse(nodes[dest] ?? L.park);
    const d1 = pose.a - state.a,
      d2 = pose.b - state.b;
    // Quintic easing peaks at 1.875. Bound Jacobian speed along the joint interpolation.
    const angle = Math.min(pose.b - pose.a, state.b - state.a);
    const maxCos = d1 * d2 >= 0 ? Math.cos(angle) : Math.cos(Math.max(pose.b - pose.a, state.b - state.a));
    const span = Math.sqrt((arm.L1 * d1) ** 2 + (arm.L2 * d2) ** 2 + 2 * arm.L1 * arm.L2 * d1 * d2 * maxCos);
    const dt =
      1.875 *
      Math.max(span / arm.tipSpeed, ...[d1, d2 - d1, -d2].map((d, i) => Math.abs(d) / arm.angularSpeed[i]));
    if (dt > 1e-6) step(name, dt, pose);
  }
  function vertical(name, y) {
    step(name, (1.875 * Math.abs(state.y - y)) / arm.verticalSpeed, { y });
  }
  function transfer(from, toSeat) {
    if (
      state.holder !== from ||
      !state.reserved ||
      state.read !== target ||
      (from === 'C' && state.receipt !== '允许取回')
    )
      throw Error('无权移动');
    turn(from, '空夹具对准' + location[from]);
    vertical('下降至瓶颈', low);
    step('闭合夹指', arm.gripSeconds, { gap: arm.neckDiameter });
    apply({ holder: 'arm' }, '取离 ' + from);
    vertical('垂直提离', high);
    if (from === 'I') step('关闭源抽屉', L.drawerSeconds, { src: 0 });
    if (toSeat === 'O') step('打开归还格 O0' + to, L.drawerSeconds, { dst: 1 });
    turn(toSeat, '搬运至' + location[toSeat]);
    vertical('落座 · ' + location[toSeat], low);
    apply({ holder: toSeat }, '支撑 ' + toSeat);
    legs++;
    step('解除夹持', arm.gripSeconds, { gap: arm.open });
    vertical('撤出夹具', high);
  }
  function process(svc, stage, stopAt) {
    const limit = stopAt ? svc.labels.find((x) => x.name === stopAt).t : svc.duration;
    mark(stage);
    step(stage, limit, {}, (t) => svc.at(t));
    extra += limit;
  }
  function build() {
    mark('选格');
    step('核对工单与目标空位', 0.55);
    if (fault === 'busy') return stop('归还格已占 · 拒绝出库');
    apply({ reserved: true }, '预留 I0' + f + ' / O0' + to);
    step('抽出 I0' + f, L.drawerSeconds * (fault === 'half' ? 0.5 : 1), { src: fault === 'half' ? 0.5 : 1 });
    if (fault === 'half') return stop('未到伸出限位 · 禁止抓取');
    step('窗口核对单件码', 0.55);
    apply({ read: fault === 'wrong' ? 'Q99' : target }, '读取身份');
    if (state.read !== target) return stop('读码不符 · 原位待核');
    mark('单件拣选');
    transfer('I', 'A');
    mark('A 核验');
    step('A · 条码及高度', 1.4);
    transfer('A', 'B');
    step('B · 核对瓶口与余量', 0.8);
    if (water < dose) return stop('水源不足 · 关阀待核');
    process(supply(dose), 'B 供液');
    event('供液完成');
    transfer('B', 'C');
    step('C · 姿态及身份', 1.4);
    if (fault === 'lost') {
      process(instrument(), 'C 交接', 'C · 记录完成回执');
      apply({ receipt: '完成状态待核' }, '失联');
      return stop('回执丢失 · 保留原单，不重发');
    }
    if (fault === 'lock') {
      process(instrument(), 'C 交接', 'C · 核对取回许可');
      return stop('未释放 · 禁止取回');
    }
    process(instrument(), 'C 交接');
    event('允许取回');
    mark('出舱');
    transfer('C', 'O');
    mark('归档');
    step('送入归还匣', L.drawerSeconds, { dst: 0 });
    turn('park', '空夹具回待机位');
    step('目标格 · 稳定确认', 0.85);
    apply({ reserved: false }, '核销占用');
  }
  build();
  function at(t) {
    t = Math.max(0, Math.min(t, time));
    const segment = segments.findLast((s) => s.t <= t);
    const s = t === time ? { ...state } : segment.at((t - segment.t) / segment.dt);
    const tcp = forward(s);
    let [x, z] =
      s.holder === 'arm'
        ? tcp
        : s.holder === 'I'
          ? slot('I', f, s.src)
          : s.holder === 'O'
            ? slot('O', to, s.dst)
            : nodes[s.holder];
    if (s.holder === 'B' || s.holder === 'C') z -= L.nestTravel * s.slide;
    return {
      ...s,
      t,
      tcp,
      x,
      z,
      bottom: s.holder === 'arm' ? s.y - grip : L.deckY,
      holderName: location[s.holder],
      water: water - s.delivered,
      volume: spec(id).capacityML * 0.8 + s.delivered,
      stop: stopped && t >= segments.at(-1).t ? stopped : '',
      stage: stages.findLastIndex((a) => a.t <= t),
    };
  }
  return {
    id,
    f,
    to,
    target,
    dose,
    fault,
    water,
    stages,
    events,
    segments,
    at,
    legs,
    duration: time,
    rawDuration: time - extra,
    stopped,
  };
}

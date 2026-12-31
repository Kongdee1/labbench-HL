// mm, s, µL and mg. Position is the nominal outlet datum, even while uncoupled.
import {
  media,
  config as preset,
  validate as validateV4,
  round,
  meter,
  smooth,
  sourceLevel,
  rim,
  xyz,
  HIGH,
} from '../v4/engine.js';
import { checkTool, toolFor, names, pickup, correction, portion, reconcile } from './policy.js';
export {
  media,
  base,
  area,
  PAN,
  liquidTop,
  tubeHeight,
  smooth,
  sourceLevel,
  rim,
  HIGH,
} from '../v4/engine.js';
export const S = [48, 158],
  T = [223, 113],
  W = [116, 49],
  BIN = [40, 48],
  DUST = [115, 109];
export const docks = [35, 108, 181, 254].map((x) => [x, 284]);
export const parked = 22,
  rack = [116, 175],
  tipAt = (i) => [rack[0] - 18 + (i % 4) * 12, rack[1] - 18 + Math.floor(i / 4) * 12];
export const stages = ['换头', '取样', '转移', '分配', '双称', '清退', '归位', '核验'];
export const faults = {
  none: '正常交付',
  short: '供料不足 4%',
  wrong: '错装工具',
  lot: '批次不符',
  unlock: '未锁紧',
  dirty: '异物残留',
  prior: '跨批接触记录',
  blind: '微量残留漏检',
  used: '耗材已使用',
  drift: '工具秤漂移 +5 mg',
  fine: '固定秤偏高 +5 mg',
  spill: '途中洒落 6 mg',
  blocked: '归位槽被占',
};
export const config = (i) => ({ ...preset(i), lot: 'A', fault: 'none' });
export const validate = (c) =>
  validateV4(c) ||
  (!Object.hasOwn(faults, c.fault) || !['A', 'B'].includes(c.lot) ? '检查批次与场景。' : '');
export function inventory() {
  return {
    heads: names.map((_, slot) => ({
      slot,
      material: slot ? slot + 2 : null,
      batch: 'A',
      custody: slot ? slot + 2 + '/A' : 'dry',
      clean: true,
      residue: 0,
      volume: 12000,
    })),
    tips: 0,
    quarantined: false,
  };
}
const at = (pos, xy) => pos[0] === xy[0] && pos[1] === xy[1];
export function plan(input, previous = inventory(), noise = {}) {
  const c = { ...config(input.id), ...input };
  const err = validate(c);
  if (err) throw Error(err);
  const stock = structuredClone(previous),
    slot = toolFor(c.id),
    head = stock.heads[slot],
    dock = docks[slot];
  const powder = media[c.id].powder,
    vis = powder ? 0 : Math.log10(1 + c.prop) / 3.3;
  const fault = c.fault,
    events = [],
    initial = (powder ? head.volume : 36000) * c.rho;
  const tolerance = c.target * 0.002,
    within = (n) => Math.abs(n) <= tolerance + 1e-10;
  const state = {
    t: 0,
    pos: stock.home || xyz([146, 210], HIGH),
    mounted: false,
    tip: false,
    tips: stock.tips,
    src: initial,
    load: 0,
    cup: 0,
    waste: 0,
    spill: 0,
    reading: 0,
    coarse: null,
    checked: false,
    delta: null,
    used: false,
    trace: 0,
    foreign: 0,
  };
  const startTips = stock.tips;
  let trips = 0,
    doses = 0,
    reason = '',
    gain = 1,
    accepted = false;
  function add(stage, label, duration, delta = {}, kind = 'check') {
    const a = { ...state };
    Object.assign(state, delta, { t: a.t + duration });
    events.push({ stage, label, kind, a, b: { ...state } });
  }
  function move(stage, label, pos) {
    const horizontal = !at(state.pos, pos),
      d = Math.hypot(...pos.map((v, i) => v - state.pos[i]));
    if (!d) return;
    if (
      pos.some((v, i) => v < 0 || v > [300, 300, 180][i]) ||
      (horizontal && Math.min(pos[2], state.pos[2]) < HIGH)
    )
      throw Error('关节超程或横移净空不足');
    add(
      stage,
      label,
      Math.max(0.45, (1.875 * d) / (horizontal ? 260 : 150), Math.sqrt((5.78 * d) / 800)),
      { pos },
      'move',
    );
  }
  const lift = (i) => move(i, '升至安全高度', xyz(state.pos.slice(0, 2), HIGH));
  function visit(i, p, z, label) {
    lift(i);
    move(i, label, xyz(p, HIGH));
    move(i, label, xyz(p, z));
  }
  // Simulator-only transducers. Powder stock stays inside its dedicated head.
  const resolution = noise.step ?? 1;
  // 93.8 g coupled pair, plus assumed per-adapter dry mass and a disposable tip.
  const emptyMg = 93800 + (powder ? 95000 : 54000);
  const fullMg = emptyMg + (powder ? initial : 2100 + 1000 * c.rho);
  const receiverMg = (c.tube ? 24000 : 52000) + c.target;
  function weigh(stage, label, shift = 0) {
    const net = powder ? state.src + state.load : state.load;
    const tare = emptyMg + (state.tip ? 2100 : 0);
    const gross = tare + net + shift + (noise.tool ?? 0) * Math.sin(events.length * 7);
    const value = Math.round((gross - tare) / resolution) * resolution;
    add(stage, label, 0.52, { coarse: value }, 'coarse');
    return value;
  }
  function stop(msg) {
    reason = msg;
    stock.quarantined = true;
    add(7, msg, 1.25, { checked: false }, 'stop');
  }
  function release() {
    if (powder || !state.tip) return;
    visit(5, W, 119, '移至废液杯');
    add(5, '排空枪头余液', 0.52, { waste: state.waste + state.load, load: 0 }, 'discard');
    visit(5, BIN, 94, '移至废枪头箱');
    add(5, '脱卸一次性枪头', 0.7, { tip: false, coarse: null, used: false }, 'eject');
    lift(5);
  }
  function work() {
    if (fullMg > 500000 || receiverMg > 220000) return stop('超出额定载荷');
    if (stock.quarantined) return stop('工作站待复检');
    add(0, '固定天平去皮', 0.7, {}, 'zero');
    visit(0, dock, parked, '对接工具库 · ' + names[slot]);
    if (fault === 'dirty') head.residue = 0.5;
    if (['prior', 'blind'].includes(fault)) head.residue = 0.04;
    if (fault === 'prior') head.custody = 'foreign/B';
    // A simulated residue flag with a finite detection limit. The tracer ledger is audit-only.
    const scan = {
      slot: head.slot,
      material: head.material,
      batch: head.batch,
      clean: head.clean,
      custody: head.custody,
      locked: fault !== 'unlock',
      trace: head.residue >= 0.1,
    };
    if (fault === 'wrong') scan.slot = (slot + 1) % 4;
    if (fault === 'lot') scan.batch = 'B';
    if (fault === 'used' && powder) scan.clean = false;
    add(0, '读取身份与批次', 0.6, { trace: head.residue, scan }, 'scan');
    const error = checkTool(c, scan);
    if (error) return stop(error);
    add(0, '锁紧快换接口 · ' + names[slot], 0.78, { mounted: true, checked: true }, 'lock');
    lift(0);
    let last,
      picked = 0;
    if (powder) {
      trips++;
      add(1, '确认专瓶与出料针关闭', 0.6, {}, 'sample');
      last = weigh(1, '称量专瓶初始净载');
      if (last < c.target + 2) return stop('专瓶余量不足');
    }
    while (doses < 24) {
      const gap = c.target - state.reading;
      if (within(gap) && (gap <= 0 || gap + 0.05 <= tolerance + 1e-10)) break;
      if (gap <= 0) return stop('超量隔离 · 禁止回源');
      if (!powder && (!state.tip || last <= 0)) {
        release();
        if (stock.tips >= 16) return stop('新枪头不足');
        visit(1, tipAt(stock.tips), 12, '定位新枪头');
        if (fault === 'used') return stop('枪头使用记录异常');
        stock.tips++;
        add(1, '压装过滤枪头', 0.56, { tip: true, tips: stock.tips }, 'fit');
        lift(1);
        add(1, '空枪头去皮', 0.52, { coarse: 0 }, 'tare');
        let stroke = 0;
        const take = (vol) => {
          if (state.used || !state.checked || !state.tip || stroke + vol > 1000.0001)
            throw Error('违反取样联锁');
          const z = meter(sourceLevel(state.src / c.rho) - 3.5);
          visit(1, S, z, '液面定位');
          const pickedNow = round(
            vol * c.rho * (1 - 0.035 * vis) * (noise.fill ?? (fault === 'short' ? 0.96 : 1)),
          );
          add(
            1,
            stroke ? '按粗称补吸' : '吸取液体',
            0.55 + (vol / 650) * (1 + 2.7 * vis),
            { load: round(state.load + pickedNow), src: state.src - pickedNow },
            'sample',
          );
          stroke += vol;
          move(1, '离开液面', xyz(S, 123));
          last = weigh(1, '静置 · 工具端粗称');
        };
        take(pickup(c, gap));
        const extra = correction(c, gap, last, stroke);
        if (extra) take(extra);
        trips++;
      }
      if (!at(state.pos, T)) {
        picked = last;
        lift(2);
        move(2, '水平转移', xyz(T, HIGH));
        if (fault === 'spill') {
          const amount = 6;
          add(
            2,
            '在途损失',
            0.35,
            {
              spill: state.spill + amount,
              ...(powder ? { src: state.src - amount } : { load: state.load - amount }),
            },
            'loss',
          );
        }
        const arrival = weigh(2, '复核在途损失');
        if (!reconcile(picked, arrival, 0)) return stop('在途质量不符');
        last = arrival;
        move(2, '对准接收口', xyz(T, meter(rim(c.tube) + (powder ? 6 : 3))));
      }
      if (
        !state.mounted ||
        !state.checked ||
        (!powder && !state.tip) ||
        !at(state.pos, T) ||
        state.pos[2] < rim(c.tube)
      )
        throw Error('禁止分配');
      const old = state.reading,
        command = portion(c, gap, gain, powder);
      const factor =
        (powder ? (0.74 + 0.26 * c.prop) * (1 + 0.013 * Math.sin(1.9 * doses)) : 1 - 0.057 * vis - 0.003) *
        (noise.flow ?? (powder && fault === 'short' ? 0.96 : 1));
      const quantum = powder ? 0.12 : 0.001;
      const dose = round(
        Math.min(
          powder ? state.src / 1.003 : state.load,
          Math.round((command * factor) / quantum) * quantum,
        ),
      );
      if (dose <= 0) return stop('无出料 · 隔离');
      // A small fraction stays in the metering passage until a separate purge.
      const heel = powder ? round(dose * (0.001 + 0.002 * (1 - c.prop))) : 0;
      const delta = powder
        ? { src: state.src - dose - heel, load: state.load + heel }
        : { load: round(state.load - dose) };
      add(
        3,
        doses ? '按净重补加' : powder ? '开针 · 首轮给粉' : '首轮分配',
        0.38 + (dose / c.rho / 560) * (powder ? 1 / c.prop : 1 + 3.2 * vis),
        {
          ...delta,
          cup: round(state.cup + dose),
          used: true,
          foreign: state.foreign + state.trace,
          trace: 0,
        },
        'dose',
      );
      doses++;
      head.residue = state.trace;
      const fine = meter(
        state.cup + state.foreign + (fault === 'fine' ? 5 : 0) + (noise.fine ?? 0) * Math.sin(doses * 2),
      );
      add(4, '固定天平 · 等待稳定', 1.25 + vis * 0.6, { reading: fine }, 'weigh');
      const next = weigh(4, '工具端复称', fault === 'drift' ? 5 : 0);
      const received = fine - old;
      add(4, '对照失重与增重', 0.4, { delta: meter(last - next - received) }, 'compare');
      if (!reconcile(last, next, received)) return stop('双称不符 · 隔离');
      if (command > 10 && (powder || next > 0)) gain = Math.max(0.5, Math.min(1.2, received / command));
      last = next;
    }
    if (!within(state.reading - c.target)) return stop('未达目标 · 隔离');
    if (powder) {
      visit(5, DUST, 85, '移至独立废粉口');
      add(5, '清退针道余粉', 0.72, { waste: state.waste + state.load, load: 0 }, 'discard');
      add(5, '关闭出料针', 0.44, {}, 'seal');
    } else release();
    lift(6);
    move(6, '返回专属工具位', xyz(dock, HIGH));
    if (fault === 'blocked') return stop('归位槽被占');
    move(6, '落座确认', xyz(dock, parked));
    add(6, '解锁并归还 · ' + names[slot], 0.72, { mounted: false, coarse: null }, 'unlock');
    head.custody = powder ? c.id + '/' + c.lot : 'dry';
    lift(6);
    accepted = true;
    add(7, '双称通过 · 工具已归位', 0.9, {}, 'finish');
  }
  work();
  stock.home = state.pos;
  if (powder) head.volume = state.src / c.rho;
  // Audit is downstream of control. Never use this flag for the release decision.
  const ok = accepted && within(state.cup - c.target) && !state.trace && !state.foreign && !state.spill;
  return {
    c,
    events,
    initial,
    final: state,
    end: state.t,
    trips,
    doses,
    slot,
    tolerance,
    accepted,
    ok,
    reason,
    stock,
    startTips,
    fullMg,
    receiverMg,
  };
}
export function sample(plan, t) {
  t = Math.max(0, Math.min(t, plan.end));
  const e = plan.events.find((e) => e.b.t > t) || plan.events.at(-1);
  const { a, b, kind } = e,
    u = (t - a.t) / (b.t - a.t),
    p = smooth(u);
  const s = { ...(t >= b.t ? b : a), t, e, u, pos: a.pos.map((n, i) => n + (b.pos[i] - n) * p) };
  for (const k of ['src', 'load', 'cup', 'waste', 'spill', 'trace', 'foreign'])
    s[k] = a[k] + (b[k] - a[k]) * p;
  if (kind === 'weigh' || kind === 'dose')
    s.reading = meter(a.reading + (b.reading - a.reading) * smooth(u));
  return s;
}

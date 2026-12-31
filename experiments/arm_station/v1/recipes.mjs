// Same tool library and consumables throughout a batch. A level-regulated source
// is topped up from the finite supply ledger between cups.
import { readFileSync } from 'node:fs';
import {
  config,
  plan,
  inventory,
  S,
  T,
  W,
  BIN,
  DUST,
  docks,
  rack,
  pdRack,
  parked,
  tipAt,
  HIGH,
} from '../../t03_water/v5/engine.js';
const tips = (pd) => Array.from({ length: 16 }, (_, i) => tipAt(i, pd));
const layout = { S, T, W, BIN, DUST, docks, rack, pdRack, parked, tips: tips(false), pdTips: tips(true) };
let stock = inventory();
const cases = [];
for (const order of JSON.parse(readFileSync(0, 'utf8'))) {
  stock.home = [...T, HIGH];
  const c = {
    ...config(order.medium),
    tube: false,
    head: order.head,
    target: order.target,
    fault: order.fault,
  };
  const r = plan(c, stock, order.noise);
  const events = r.events.map(({ kind, label, a, b, command_uL }) => ({
    kind,
    label,
    t: b.t,
    xyz: b.pos,
    phase: [b.mounted, b.tip, b.tips],
    command_uL,
    read: b.reading,
    mg: [b.src, b.load, b.cup, b.waste, b.spill, b.retained],
    delta: b.delta,
    foreign: b.foreign,
  }));
  if (r.accepted) {
    const end = events.at(-1);
    events.push({ ...end, kind: 'move', label: '返回交接姿态', t: end.t + 2.5, xyz: [...T, HIGH] });
  }
  cases.push({
    events,
    slot: r.slot,
    tube: false,
    pd: r.pd,
    powder: false,
    initial: r.initial,
    rho: c.rho,
    startTips: r.startTips,
    accepted: r.accepted,
    reason: r.reason,
    doses: r.doses,
  });
  stock = r.stock;
  if (!r.accepted) break;
}
process.stdout.write(JSON.stringify({ layout, cases }));

// The original V5 metering controller is unchanged. Export its commands and audit ledger.
import { readFileSync } from 'node:fs';
import {
  plan,
  config,
  faults,
  supported,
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
} from '../../t03_water/v5/engine.js';

const cases = {
  water500: config(0),
  water1000: { ...config(0), target: 1000, tube: false },
  glycerolAir: { ...config(2), head: 'air' },
  glycerolPD: { ...config(2), head: 'pd' },
  salt500: config(3),
};
const tips = (pd) => Array.from({ length: 16 }, (_, i) => tipAt(i, pd));
const layout = { S, T, W, BIN, DUST, docks, rack, pdRack, parked, tips: tips(false), pdTips: tips(true) };
const jobs = JSON.parse(readFileSync(0, 'utf8'));
const runs = [];
for (const [name, c] of Object.entries(cases)) {
  for (const { seed, noise } of jobs) {
    const variants = seed === 0 ? Object.keys(faults).filter((k) => supported(c, k)) : ['none'];
    for (const fault of variants) {
      const r = plan({ ...c, fault }, undefined, noise);
      const events = r.events.map(({ kind, label, stage, a, b, command_uL }) => ({
        kind,
        label,
        stage,
        t: b.t,
        xyz: b.pos,
        phase: [b.mounted, b.tip, b.tips],
        command_uL,
        mg: [b.src, b.load, b.cup, b.waste, b.spill, b.retained],
        read: b.reading,
        tool: b.coarse,
        delta: b.delta,
        foreign: b.foreign,
      }));
      runs.push({
        name,
        seed,
        noise,
        fault,
        c: r.c,
        pd: r.pd,
        powder: r.powder,
        slot: r.slot,
        tube: c.tube,
        initial: r.initial,
        trips: r.trips,
        doses: r.doses,
        final: r.final,
        reason: r.reason,
        accepted: r.accepted,
        truth: r.ok,
        events,
      });
    }
  }
}
process.stdout.write(JSON.stringify({ layout, runs }));

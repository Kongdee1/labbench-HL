// Re-time the public development plan only. No hidden state enters the controller.
import { readFileSync } from 'node:fs';
import { config, plan, faults, supported, sample } from '../../t03_water/v5/engine.js';
const { gantry, tools } = JSON.parse(readFileSync(new URL('../../../library/assemblies/bench-v1.json', import.meta.url)));
const { travel_mm: [x, y, z], min_z_mm, speed_mm_s: speed } = gantry;
const lo = [-x / 2, -y / 2, min_z_mm], hi = [x / 2, y / 2, z];
function retime(p) {
  if (!(p.receiverMg > 0 && p.receiverMg <= tools.meter.gross_g * 1000)) throw Error('gross');
  let elapsed = 0;
  for (const { a, b, kind } of p.events) {
    let duration = b.t - a.t;
    for (const point of [a.pos, b.pos]) {
      for (let i = 0; i < 3; i++) {
        const value = point[i] + tools.meter.origin_mm[i];
        if (!(value >= lo[i] && value <= hi[i])) throw Error('travel');
      }
    }
    if (kind === 'move') {
      // Peak derivative of the existing quintic interpolation.
      duration = Math.max(duration, ...b.pos.map((q, i) => 1.875 * Math.abs(q - a.pos[i]) / speed[i]));
    }
    a.t = elapsed;
    elapsed += duration;
    b.t = elapsed;
  }
  p.end = elapsed;
  p.final.t = elapsed;
  return p;
}
const rows = [];
const preset = config(0);
for (const fault of Object.keys(faults).filter(k => supported(preset, k))) {
  const p = plan({ ...preset, fault });
  const before = p.end;
  retime(p);
  const peak = [0, 0, 0];
  for (const { a, b } of p.events) {
    const t = (a.t + b.t) / 2;
    const left = sample(p, t - 1e-5), right = sample(p, t + 1e-5);
    peak.forEach((v, i) => {
      peak[i] = Math.max(v, Math.abs(right.pos[i] - left.pos[i]) / 2e-5);
      if (!(peak[i] <= speed[i] + 1e-5)) throw Error('speed');
    });
  }
  rows.push({ fault, before, seconds: p.end, peak_mm_s: peak, accepted: p.accepted, audit_ok: p.ok, reason: p.reason });
}
console.log(JSON.stringify({ node: process.version, rows }));

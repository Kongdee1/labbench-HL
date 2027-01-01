// Time in seconds, carried distances in mm, delivered water in mL.
// Preserve v3 archive indices across both Node and the standalone viewer.
import checks from '../v3/checks.json' with { type: 'json' };
import { plan } from '../v1/engine.js';
import { supply, instrument } from './service.js';

const nominal = (r) => r && r.dt === 0.001 && r.drop === 0 && r.block === 0 && !r.gust && !r.restart;

// Build only. The original v3 projection also imports v2 and stress tests.
// Leave empty slots in both v3 arrays so its decoder can keep using run.index.
export const fleetArchives = {
  name: 'nominal-v3',
  setup(build) {
    build.onLoad(
      { filter: /[\\/]multilevel[\\/]v[23][\\/](checks|traces|extra)\.json$/ },
      async ({ path }) => {
        let data;
        if (/[\\/]v2[\\/]/.test(path)) data = path.endsWith('checks.json') ? { runs: [] } : [];
        else if (path.endsWith('extra.json')) data = { runs: [], traces: [] };
        else if (path.endsWith('checks.json'))
          data = { runs: checks.runs.map((r) => (nominal(r) ? r : null)) };
        else {
          const { default: traces } = await import('../v3/traces.json', { with: { type: 'json' } });
          data = traces.map((trace, i) => (nominal(checks.runs[i]) ? trace : null));
        }
        return { loader: 'json', contents: JSON.stringify(data) };
      },
    );
  },
};

export function fleet(id, f, dose) {
  const index = checks.runs.findIndex((r) => nominal(r) && r.id === id && r.f === f);
  if (index < 0) throw RangeError('找不到对应的三车 v3 原始工单');
  if (!Number.isInteger(dose) || dose < 1 || dose > 15) throw RangeError('供液量应为 1 至 15 mL 的整数');
  const { marks, duration: rawDuration, passed } = checks.runs[index];
  // Use commanded pallet translations to exclude fork approach and contact jitter.
  const { steps } = plan({ id, from: f, to: 6 - f });
  const distance = steps.reduce(
    (total, { start, end }) => total + Math.hypot(end.x - start.x, end.z - start.z),
    0,
  );
  const legs = marks.filter(([, , name]) => name === '举升离座').length;

  const fill = supply(dose),
    handoff = instrument();
  const phase = (n) => marks.find(([, p]) => p === n)[0];
  const checkpoint = (prefix) => marks.find(([, , name]) => name.startsWith(prefix))[0];
  // Phase 4 and phase 7 start just after each archived station check.
  // Insert time without changing the stored trajectory, score or contact events.
  const rawB = phase(4),
    rawC = phase(7);
  const startB = rawB,
    endB = startB + fill.duration;
  const startC = rawC + fill.duration,
    endC = startC + handoff.duration;
  const duration = rawDuration + fill.duration + handoff.duration;
  const stages = [
    { t: 0, name: '起点' },
    { t: phase(1), name: 'A 核验' },
    { t: checkpoint('H12'), name: 'H12' },
    { t: startB, name: 'B 供液' },
    { t: checkpoint('H23') + fill.duration, name: 'H23' },
    { t: startC, name: 'C 交接' },
    { t: checkpoint('目标层') + fill.duration + handoff.duration, name: '入库' },
  ];
  function at(time) {
    const t = Math.max(0, Math.min(time, duration));
    if (t >= startB && t < endB) {
      const { name, delivered } = fill.at(t - startB);
      return { rawTime: rawB, name, delivered, station: 'B' };
    }
    if (t >= startC && t < endC) {
      return { rawTime: rawC, name: handoff.at(t - startC).name, delivered: dose, station: 'C' };
    }
    // Snap floating-point roundoff at seek boundaries before looking up the label.
    const elapsed = t - (t >= endB ? fill.duration : 0) - (t >= endC ? handoff.duration : 0);
    const rawTime = Math.round(elapsed * 1e9) / 1e9;
    const name = marks.findLast(([mark]) => mark <= rawTime)[2];
    return { rawTime, name, delivered: t >= endB ? dose : 0, station: null };
  }
  return { index, rawDuration, duration, passed, distance, legs, stages, at };
}

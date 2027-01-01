// Build position commands only. Never send planned bottle or carrier poses to the solver.
import cfg from '../../../library/assemblies/island-b-v2.json' with { type: 'json' };
import { island, arm as oldArm, spec } from '../island_v1/engine.js';
import { supply, instrument } from '../island_v1/service.js';
const { arm, layout: L } = cfg;
export function plan(id, f) {
  const source = island(id, f, 8),
    pieces = [],
    stages = [];
  let duration = 0;
  const y0 = L.deckY + arm.reference;
  const y1 = arm.carryBottom + arm.reference + arm.takeup;
  const blank = spec(id).height - oldArm.contactOffset;
  function axes(s) {
    const half = s.gap === oldArm.open ? arm.openHalf : arm.closedHalf;
    return [
      s.a,
      s.b - s.a,
      -s.b,
      Math.abs(s.y - blank - L.deckY) < 0.01 ? y0 : y1,
      half,
      half,
      L.drawerTravel * s.src,
      L.drawerTravel * s.dst,
      s.holder === 'B' ? L.nestTravel * s.slide : 0,
      s.holder === 'C' ? L.nestTravel * s.slide : 0,
    ];
  }
  const move = (name, start, end, dt, holder, stage) => {
    // The quintic has peak slope 1.875 and peak curvature 10/sqrt(3).
    // Bound both tangential and centripetal components along both rotating links.
    const a = end[0] - start[0],
      b = a + end[1] - start[1];
    if (a || b) {
      const span = arm.L1 * Math.abs(a) + arm.L2 * Math.abs(b);
      const k = arm.L1 * a * a + arm.L2 * b * b;
      dt = Math.max(dt, Math.sqrt(((10 / Math.sqrt(3)) * span + 1.875 ** 2 * k) / arm.tipAcceleration));
    }
    if (end[3] !== start[3]) dt = (1.875 * Math.abs(end[3] - start[3])) / arm.verticalCommand;
    // Approach the underside at rest, so the 2 mm running clearance cannot
    // turn into an impact. Reverse the same curve to set down before opening.
    const takeUp = holder === 'arm' && start[3] !== end[3] ? 0.2 : 0;
    if (takeUp) dt += takeUp - (1.875 * arm.takeup) / arm.verticalCommand;
    pieces.push({
      takeUp,
      name,
      t: duration,
      dt,
      start,
      end,
      holder,
      stage,
      travel: holder === 'arm' && !!(a || b),
      opening: name === '打开托钩',
      exit: name === '撤出夹具',
    });
    duration += dt;
  };
  for (const seg of source.segments) {
    const start = seg.at(0),
      end = seg.at(1);
    const st = source.stages.find((s) => s.t === seg.t);
    if (st) stages.push({ ...st, t: duration });
    const stage = stages.length - 1;
    const svc = seg.name === 'B 供液' ? supply(8) : seg.name === 'C 交接' ? instrument() : null;
    if (svc) {
      for (const label of svc.labels) {
        const state = (u) => axes({ ...start, ...label.update(u) });
        move(label.name, state(0), state(1), label.dt, start.holder, stage);
      }
    } else {
      const name =
        { 下降至瓶颈: '下降至底座', 闭合夹指: '托钩入边', 解除夹持: '打开托钩' }[seg.name] ?? seg.name;
      move(name, axes(start), axes(end), seg.dt, start.holder, stage);
    }
  }
  return {
    id,
    f,
    to: 6 - f,
    dose: 8,
    fault: 'none',
    pieces,
    stages,
    duration,
    rawDuration: duration - supply(8).duration - instrument().duration,
  };
}
export function serviceState(q, t) {
  const b = q.stages.find((s) => s.name === 'B 供液').t;
  const c = q.stages.find((s) => s.name === 'C 交接').t;
  const fill = supply(q.dose),
    unit = instrument();
  const { delivered = 0, flow = false } = t < b ? {} : fill.at(t - b);
  const receipt = t < c ? '未送入' : unit.at(t - c).receipt;
  return {
    receipt,
    flow,
    delivered,
    water: cfg.service.waterStart - delivered,
    volume: spec(q.id).capacityML * 0.8 + delivered,
  };
}

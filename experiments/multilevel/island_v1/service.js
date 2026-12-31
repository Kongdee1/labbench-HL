// The two schedules share identical virtual processing windows. Units: seconds, mL.
import parts from '../../../library/assemblies/island-b-v1.json' with { type: 'json' };
const p = parts.service;
export const smooth = (u) => u * u * u * (10 + u * (-15 + 6 * u));
function schedule(steps) {
  let duration = 0;
  const labels = steps.map(([name, dt, update]) => {
    const item = { t: duration, name, dt, update };
    duration += dt;
    return item;
  });
  function at(t) {
    const s = labels.findLast((a) => a.t <= t + 1e-9) ?? labels[0];
    const u = Math.min(1, Math.max(0, (t - s.t) / s.dt));
    return { name: s.name, ...s.update(u) };
  }
  return { duration, at, labels };
}
export function supply(dose) {
  const d = p.fillSlide;
  return schedule([
    ['B · 送入固定出口', d, (u) => ({ slide: smooth(u), delivered: 0 })],
    ['B · 核对供水与瓶号', p.check, () => ({ slide: 1, delivered: 0 })],
    ['B · 固定供液', dose / p.fillRate, (u) => ({ slide: 1, delivered: dose * u, flow: u < 1 })],
    ['B · 关阀与核量', p.verify, () => ({ slide: 1, delivered: dose })],
    ['B · 接收座退出', d, (u) => ({ slide: 1 - smooth(u), delivered: dose })],
  ]);
}
export function instrument() {
  const d = p.instrumentSlide;
  return schedule([
    ['C · 入舱', d, (u) => ({ slide: smooth(u), receipt: '已落座' })],
    ['C · 请求接收', p.ack, () => ({ slide: 1, receipt: '等待接收' })],
    ['C · 模拟仪器运行', p.busy, () => ({ slide: 1, receipt: '已接收 · 运行中' })],
    ['C · 记录完成回执', p.ack, () => ({ slide: 1, receipt: '已完成 · 未释放' })],
    ['C · 接收座退出', d, (u) => ({ slide: 1 - smooth(u), receipt: '已完成 · 未释放' })],
    ['C · 核对取回许可', p.release, (u) => ({ slide: 0, receipt: u === 1 ? '允许取回' : '等待许可' })],
  ]);
}

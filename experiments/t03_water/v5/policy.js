// Policy inputs are job settings, measurements and actuator acknowledgements only.
export const PD = 4;
export const inRange = (c) => c.target / c.rho >= 100 && c.target / c.rho <= 1000;
export function toolFor(c) {
  if (c.id >= 3) return c.id - 2;
  return c.head === 'pd' || (c.head === 'auto' && c.prop >= 100 && inRange(c) && c.target / c.rho <= 950)
    ? PD
    : 0;
}
export const names = ['L1', 'P1', 'P2', 'P3', 'L2'];
export function checkTool(c, scan) {
  if (scan.slot !== toolFor(c) || scan.batch !== c.lot || scan.material !== (c.id < 3 ? null : c.id))
    return '工具或批次不匹配';
  if (!scan.custody || scan.custody !== (c.id < 3 ? 'dry' : c.id + '/' + c.lot))
    return '接触记录异常 · 隔离';
  if (!scan.clean || scan.trace) return '检测到异物残留';
  if (!scan.locked) return '锁紧未确认';
  return '';
}
export function pickup(c, gap, h) {
  if (h.limited) {
    // Same 3 mg reserve for both liquid drives.
    return Math.min(1000, Math.ceil(((gap + 3) / (1 - h.film) / c.rho) * 10) / 10);
  }
  // A viscosity prior, then a stationary check before leaving the source.
  const expected = 1 - 0.0104 * Math.log10(1 + c.prop);
  return Math.min(1000, Math.ceil(((gap + 2) / expected / c.rho) * 10) / 10);
}
export function correction(c, gap, coarse, stroke) {
  const room = Math.floor((1000 - stroke) * 10) / 10;
  if (room < 1 || coarse >= gap + 0.5) return 0;
  return Math.min(room, Math.max(1, Math.ceil(((gap + 2 - coarse) / c.rho) * 10) / 10));
}
export function reconcile(before, after, received) {
  // Two 1 mg quantisations plus a 0.1 mg indication and a small stability allowance.
  return Math.abs(before - after - received) <= 1.6;
}
export function portion(c, gap, gain, powder) {
  const coarse = gap > 12 && (powder || 0.07 * gap >= c.rho);
  const desire = ((coarse ? 0.93 : 1) * gap) / gain;
  if (powder) return Math.min(1000 * c.rho, Math.max(0.12, desire));
  return Math.min(1000, Math.max(1, Math.round((desire / c.rho) * 10) / 10)) * c.rho;
}

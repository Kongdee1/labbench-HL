// Equivalent liquid resistance and linearised air compliance.
// Geometry and pressure limits are development assumptions, not OEM settings.
// CP1000 outlet bore 1.02 mm. The effective piston diameter is a design assumption.
export const pistonArea = Math.PI * 2.8 ** 2;
export function hydraulics(c, pd = false, geometry = {}) {
  const bore = geometry.bore ?? (pd ? 1.02 : 0.9);
  const radius = bore * 0.5e-3,
    length = 8e-3;
  const R = ((8 * (c.prop * 1e-3) * length) / (Math.PI * radius ** 4)) * 1e-12; // kPa per (µL/s)
  const compliance = geometry.compliance ?? (pd ? 0.05 : 2.5); // µL/kPa
  const tau = R * compliance;
  const rate = Math.min(650, 18 / R);
  return {
    bore,
    compliance,
    R,
    tau,
    rate,
    limited: pd || rate < 650,
    film: Math.min(0.012, (0.007 * c.prop) / 1412),
  };
}
// For a constant piston speed, flow lags the piston; after stopping it decays.
export function aspiration(vol, h, restriction = 1) {
  const tau = h.tau * restriction;
  const duration = vol / h.rate;
  const lag = h.rate * tau * -Math.expm1(-duration / tau);
  const pressure = lag / (h.tau / h.R);
  const hold = Math.max(0.55, 4.5 * h.tau);
  const remainder = lag * Math.exp(-hold / tau);
  return { duration, tau, pressure, hold, atStop: vol - lag, tail: lag - remainder, remainder };
}
export function progress(kind, t, duration, tau) {
  const decay = (x) => -Math.expm1(-x / tau);
  if (kind === 'settle') return decay(t) / decay(duration);
  return (t - tau * decay(t)) / (duration - tau * decay(duration));
}

// Offline consistency tests for the room sketch. No simulator or benchmark access.
const assert = require('node:assert/strict');
const { routes, vertices, metres, estimate, stations, screen } = require('./sizing.js');
const { arm } = require('../../../library/assemblies/island-b-v2.json');
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, String([a, b]));

for (const path of Object.values(routes)) {
  assert.ok(path.startsWith('P') && path.endsWith('P'));
  const points = vertices(path);
  for (const [i, [x, y]] of points.entries()) {
    assert.ok(x > 0 && x < 8 && y > 0 && y < 6);
    if (i) assert.ok(x === points[i - 1][0] || y === points[i - 1][1]);
  }
}
close(metres(routes.core), 20.7);
close(metres(routes.clean), 5.1);
close(metres(routes.return), 5.1);
const a = estimate(12, 1, 8, 5),
  b = estimate(12, 4, 8, 5);
close(a.distance, 370.8);
close(b.distance, 279);
assert.equal(b.stops, 72);
assert.equal(b.slots, 48);
close(b.density, 1);
close(b.seconds, 1134);
assert.equal(estimate(13, 4, 8, 5).exchanges, 4);
assert.equal(estimate(1, 6, 8, 2).exchanges, 1);
assert.throws(() => estimate(1, 0, 5, 5), RangeError);
for (const pos of [
  [-792, 0],
  [792, 0],
  [0, -706],
  [0, 416],
])
  assert.equal(screen(arm, pos).ok, false);
const radius = arm.jointRanges[1].map((t) =>
  Math.sqrt(arm.L1 ** 2 + arm.L2 ** 2 + 2 * arm.L1 * arm.L2 * Math.cos(t)),
);
console.log('v2 wrist radius in mm', radius);
for (const [name, point] of Object.entries(stations)) {
  const {
    ok,
    angles: [s, e, w],
  } = screen(arm, point);
  assert.ok(ok, name);
  close(arm.L1 * Math.cos(s) + arm.L2 * Math.cos(s + e), point[0]);
  close(arm.L1 * Math.sin(s) + arm.L2 * Math.sin(s + e), point[1]);
  close(s + e + w, 0);
  console.log(
    name,
    point,
    [s, e, w].map((v) => v.toFixed(3)),
  );
}
console.log('Illustrative workloads only', a, b);

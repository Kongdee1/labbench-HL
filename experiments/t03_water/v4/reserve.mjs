// Reproduce the three water-only development runs without editing the v4 engine.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';

const revision = '6718f16da415c282ce0a099af3c0fd5999cf9d78';
const source = execFileSync('git', ['show', revision + ':experiments/t03_water/v4/engine.js'], {
  cwd: import.meta.dirname, encoding: 'utf8',
});
const expression = '(1.13 * gap) / c.rho + 12';
assert.equal(source.split(expression).length, 2);
const runs = [];
for (const [factor, extra_uL] of [[1.13, 12], [1.02, 2], [1, 0]]) {
  const code = source.replace(expression, '(' + factor + ' * gap) / c.rho + ' + extra_uL);
  const { config, plan } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
  const task = config(0);
  const { initial, final, tolerance, trips, doses, ok } = plan(task);
  const drawn = initial - final.src;
  assert.ok(Math.abs(drawn - final.cup - final.waste - final.load) < 1e-7);
  runs.push({
    factor, extra_uL, sha256: createHash('sha256').update(code).digest('hex'),
    task, tolerance_mg: tolerance, drawn_mg: +drawn.toFixed(3),
    delivered_mg: final.cup, display_mg: final.reading, discarded_mg: final.waste,
    trips, doses, seconds: +final.t.toFixed(3), ok,
  });
}
console.log(JSON.stringify({ revision, node: process.version, runs }, null, 2));

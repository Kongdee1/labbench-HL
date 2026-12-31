import * as T from 'three';
import { model } from '../../../t03_water/v5/model.js';
import { sample, plan, stages } from '../../../t03_water/v5/engine.js';
import { armModel } from '../../../../library/models/ur12e-v1.js';
const $ = (id) => document.getElementById(id);
let job,
  record,
  t = 0,
  playing = false,
  last = 0;
function robot(scene, tool) {
  const base = new T.Group();
  base.position.z = 640;
  base.rotation.x = -Math.PI / 2;
  scene.add(base);
  const update = armModel(T, base, false, false);
  const mount = new T.Mesh(
    new T.BoxGeometry(90, 20, 48),
    new T.MeshStandardMaterial({ color: 0x38506a }),
  );
  mount.position.y = 346;
  tool.add(mount);
  const stand = new T.Mesh(
    new T.BoxGeometry(335, 30, 310),
    new T.MeshStandardMaterial({ color: 0x263a4e }),
  );
  stand.position.set(0, -15, 640);
  scene.add(stand);
  return (_, state) => {
    const frames = record.frames;
    let lo = 0,
      hi = frames.length - 1;
    while (hi - lo > 1) {
      const m = (hi + lo) >> 1;
      if (frames[m][0] <= state.t) lo = m;
      else hi = m;
    }
    const [a, x] = frames[lo],
      [b, y] = frames[hi],
      u = (state.t - a) / (b - a);
    update(x.map((p, i) => p.map((v, j) => v + (y[i][j] - v) * u)));
  };
}
const renderer = model(document.querySelector('canvas'), robot);
const mg = (x, d = 1) => (x == null ? '—' : x.toFixed(d) + ' mg');
function draw() {
  if (!job || !$('view').open || !$('stage').clientWidth) return;
  const state = sample(job, t);
  renderer.draw(job, state);
  $('read').textContent =
    t >= job.end ? '已完成 · 工具归位' : stages[state.e.stage] + '　·　' + state.e.label;
  $('count').textContent = t.toFixed(1) + ' / ' + job.end.toFixed(1) + ' s';
  $('step').value = Math.round((t / job.end) * 10000);
  $('scale').textContent = mg(t >= state.e.b.t ? state.e.b.reading : state.e.a.reading);
  $('tool').textContent = mg(state.coarse, 0);
  $('cup').textContent = mg(state.cup, 3);
  $('waste').textContent = mg(state.waste, 3);
}
function stop() {
  playing = false;
  $('play').textContent = '播放';
}
function load() {
  stop();
  t = 0;
  record = STUDY[$('job').value];
  job = plan(record.config);
  if (Math.abs(job.end - record.end) > 1e-7 || Math.abs(job.final.cup - record.net) > 1e-7)
    throw Error('轨迹与记录不符');
  $('event').replaceChildren(new Option('跳至动作', ''));
  job.events.forEach((e, i) => {
    if (e.kind !== 'move' || e.label === '水平转移')
      $('event').add(new Option(e.a.t.toFixed(1) + ' s · ' + e.label, i));
  });
  $('measure').textContent =
    '本单终值　' +
    job.trips +
    ' 次取料，' +
    job.doses +
    ' 次分配，杯内 ' +
    mg(record.net, 3) +
    '。另行模拟复称得到 ' +
    record.mg.map((v) => mg(v, 2)).join(' 和 ') +
    '。';
  $('miss').textContent =
    '同一配置另测旧残留 ' +
    mg(record.residue, 2) +
    '，低于 0.1 mg 模拟检出阈值，' +
    (record.miss ? '出现误放行。' : '已拦截。') +
    '五种配置都出现这一问题。';
  renderer.view($('camera').value);
  draw();
}
$('job').onchange = load;
$('camera').onchange = () => {
  renderer.view($('camera').value);
  draw();
};
$('event').onchange = () => {
  if (!$('event').value) return;
  stop();
  const e = job.events[+$('event').value];
  t = (e.a.t + e.b.t) / 2;
  $('event').selectedIndex = 0;
  draw();
};
$('step').oninput = () => {
  stop();
  t = (job.end * Number($('step').value)) / 10000;
  draw();
};
$('play').onclick = () => {
  if (playing) return stop();
  if (t >= job.end) t = 0;
  last = performance.now();
  playing = true;
  $('play').textContent = '暂停';
};
function tick(now) {
  if (playing) {
    t = Math.min(job.end, t + Math.max(0, now - last) * 0.001 * Number($('speed').value));
    last = now;
    draw();
    if (t >= job.end) stop();
  }
  requestAnimationFrame(tick);
}
$('toggle').onclick = () => {
  const hide = document.body.classList.toggle('hide');
  $('toggle').setAttribute('aria-expanded', String(!hide));
};
document
  .querySelectorAll('nav a')
  .forEach((a) => (a.onclick = () => (document.querySelector(a.hash).open = true)));
$('view').ontoggle = () => {
  if (!$('view').open) stop();
  else draw();
};
renderer.controls.addEventListener('change', () => {
  if (!playing) requestAnimationFrame(draw);
});
new ResizeObserver(draw).observe($('stage'));
load();
requestAnimationFrame(tick);

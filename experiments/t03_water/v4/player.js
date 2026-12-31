import { media, stages, config, validate, plan, sample } from './engine.js';
import { model } from './model.js';
const $ = (id) => document.getElementById(id);
const scene = model($('world'));
let id = 0,
  run,
  t = 0,
  last,
  playing = false,
  dirty = true,
  trace = [];
const mass = (n) => n.toFixed(1) + ' <span>mg</span>';
const row = (title, v) => '<div class="data">' + title + '<b>' + v + '</b></div>';
function play(on) {
  playing = on;
  last = performance.now();
  $('play').textContent = on ? 'Ⅱ' : '▶';
  $('play').ariaLabel = on ? '暂停' : '播放';
}
function draw() {
  const s = sample(run, t),
    { c } = run;
  scene.draw(run, s);
  $('stage').textContent =
    '0' + (s.e.stage + 1) + ' / 07　' + media[c.id].name + '　→　' + (c.tube ? 'EP 管' : '烧杯');
  $('action').textContent = s.e.label;
  $('axes').textContent = s.pos.map((v, i) => 'XYZ'[i] + ' ' + v.toFixed(1)).join('　') + ' mm';
  $('mass').innerHTML = mass(s.reading);
  $('load').innerHTML = mass(s.load);
  $('gap').innerHTML = mass(c.target - s.reading);
  $('scale').textContent = s.e.kind === 'weigh' ? '天平稳定中' : '天平净读数';
  $('seek').value = t;
  $('time').textContent = t.toFixed(1) + ' / ' + run.end.toFixed(1) + ' s';
  [...$('steps').children].forEach((b, i) => b.classList.toggle('on', i === s.e.stage));
  const x = (230 * t) / run.end,
    y = 60 - (49 * s.reading) / c.target;
  const points = trace.slice(0, Math.floor((t / run.end) * 230) + 1).join(' ') + ' ' + x + ',' + y;
  $('plot').innerHTML =
    '<path stroke="#ad7443" stroke-dasharray="4 3" d="M0 11H230"/>' +
    '<polygon fill="#d4efeb" points="0,60 ' +
    points +
    ' ' +
    x +
    ',60"/>' +
    '<polyline fill="none" stroke="#00796e" stroke-width="2" points="' +
    points +
    '"/><circle fill="#00796e" cx="' +
    x +
    '" cy="' +
    y +
    '" r="3"/>';
  const count = (kind) => run.events.filter((e) => e.kind === kind && e.b.t <= t).length;
  $('audit').innerHTML =
    row('取样 / 分配', count('sample') + ' / ' + count('dose') + ' 次') +
    row('来源减少', (run.initial - s.src).toFixed(1) + ' mg') +
    row('废料杯', s.waste.toFixed(1) + ' mg') +
    row(
      '接收量核验',
      s.e.stage === 6 ? (run.ok ? '通过' : '未通过') + ' · ' + s.cup.toFixed(2) + ' mg' : '待完成',
    );
  dirty = false;
}
function seek(time) {
  play(false);
  t = Math.max(0, Math.min(time, run.end));
  draw();
}
function view(v) {
  scene.view(v);
  dirty = true;
  for (let b of $('views').children) b.classList.toggle('on', b.dataset.mode === v);
}
function update() {
  play(false);
  const c = {
    id,
    target: $('target').valueAsNumber,
    rho: $('rho').valueAsNumber,
    prop: $('prop').valueAsNumber,
    tube: $('vessel').value === 'ep',
  };
  const error = validate(c);
  $('error').textContent = error;
  for (const b of [$('play'), $('run'), $('seek'), $('reset'), $('record'), ...$('steps').children])
    b.disabled = !!error;
  $('volume').textContent = error ? '' : '约 ' + (c.target / c.rho).toFixed(1) + ' µL';
  $('tol').textContent = error ? '' : '容差 ±' + (c.target * 0.002).toFixed(2) + ' mg';
  if (error) return;
  run = plan(c);
  trace = Array.from(
    { length: 231 },
    (_, i) => i + ',' + (60 - (49 * sample(run, (i / 230) * run.end).reading) / c.target),
  );
  $('seek').max = run.end;
  for (const [i, b] of [...$('steps').children].entries())
    b.disabled = !run.events.some((e) => e.stage === i);
  seek(0);
}
function choose(i) {
  id = i;
  const c = config(i),
    p = media[i].powder;
  [...$('materials').children].forEach((b, n) => b.classList.toggle('on', n === i));
  for (const k of ['rho', 'prop', 'target']) $(k).value = c[k];
  $('rhoLabel').textContent = p ? '堆积密度' : '密度';
  $('propLabel').textContent = p ? '流动系数 · 0.1–1' : '动力黏度 · mPa·s';
  $('assume').textContent = p
    ? i === 3
      ? '堆积密度参考氯化钠样品。流动系数为假设值。'
      : '惰性颗粒代理。堆积密度和流动系数均为假设值。'
    : '预设参考 20 °C。颜色仅用于区分样品。';
  $('vessel').value = c.tube ? 'ep' : 'cup';
  $('vessel').options[0].disabled = p;
  view('auto');
  update();
}
media.forEach((m, i) => {
  const b = document.createElement('button');
  b.innerHTML = m.name + '<span>' + m.tag + '</span>';
  b.onclick = () => choose(i);
  $('materials').append(b);
});
stages.forEach((stage, i) => {
  const b = document.createElement('button');
  b.textContent = stage;
  b.onclick = () => {
    const e =
      run.events.find(
        (e) =>
          e.kind === ['zero', 'sample', '', 'dose', 'weigh', 'discard', 'finish'][i] ||
          (i === 2 && e.label === '水平转移'),
      ) || run.events.find((e) => e.stage === i);
    seek(i === 6 ? run.end : e.a.t + [0, 0.87, 0.5, 0.64, 0.9, 0.45, 1][i] * (e.b.t - e.a.t));
  };
  $('steps').append(b);
});
for (const b of $('views').children) b.onclick = () => view(b.dataset.mode);
for (const k of ['rho', 'prop', 'target', 'vessel']) $(k).oninput = update;
$('defaults').onclick = () => choose(id);
$('play').onclick = () => {
  if (t === run.end) t = 0;
  play(!playing);
};
$('reset').onclick = () => seek(0);
$('run').onclick = () => {
  seek(0);
  play(true);
};
$('seek').oninput = () => seek(+$('seek').value);
function info(title, html) {
  play(false);
  $('heading').textContent = title;
  $('info').innerHTML = html;
  $('dialog').showModal();
}
$('close').onclick = () => $('dialog').close();
$('record').onclick = () => {
  const done = run.events.filter((e) => e.b.t <= t);
  info(
    '动作记录 · ' + media[id].name,
    '<p>仅显示已完成的动作。时间为仿真秒数，质量单位为 mg。</p><pre id="log">结束时间     工具      天平    动作\n' +
      done
        .map(
          (e) =>
            [e.b.t.toFixed(2), e.b.load.toFixed(1), e.b.reading.toFixed(1)]
              .map((x) => x.padStart(8))
              .join(' ') +
            '    ' +
            e.label,
        )
        .join('\n') +
      '</pre><button id="export">导出已完成动作 · JSON</button>',
  );
  $('export').onclick = () => {
    const log = {
      simulation: 'T03-v4',
      material: media[id].name,
      config: run.c,
      units: {
        pos: 'mm (XYZ)',
        t: 's',
        mass: 'mg',
        rho: 'g/mL',
        prop: media[id].powder ? 'dimensionless' : 'mPa·s',
      },
      initial_mg: run.initial,
      as_of_s: t,
      completed: done,
      verified: t === run.end ? run.ok : null,
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(log, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.download = 'T03-v4-' + media[id].name + '-' + run.c.target + 'mg.json';
    a.href = url;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
};
$('spec').onclick = () =>
  info(
    '模型与规格',
    '<p>三轴直线龙门的工作行程为 300 × 300 × 180 mm。坐标原点在工作区左前方，Z 为工具尖端距台面的高度。仿真采用理想位置跟踪。</p>' +
      '<p>来源杯和废料杯均为 50 mL。天平上放置 1.5 mL EP 管或 50 mL 烧杯。EP 管的演示工作上限设为 1,200 µL。</p>' +
      '<p>单次液体取样上限 1,000 µL。粉末头以 1 mL 取样腔为参考，自动开闭机构属于概念设计。切换材料会重置任务。</p>' +
      '<p>反馈按 0.1 mg 分度读数补加，最后用质量账本核验 ±0.2% 的演示容差。模型未验证实物精度，未接入硬件。<a href="README.md" target="_blank">查看尺寸来源与验证范围</a></p>',
  );
scene.controls.addEventListener('change', () => {
  dirty = true;
});
scene.controls.addEventListener('start', () => {
  for (const b of $('views').children) b.classList.remove('on');
});
new ResizeObserver(() => {
  dirty = true;
}).observe($('world'));
function tick(now) {
  if (playing) {
    t = Math.min(run.end, t + (Math.max(0, now - last) / 1000) * parseFloat($('speed').value));
    last = now;
    if (t === run.end) play(false);
    dirty = true;
  }
  if (dirty) draw();
  requestAnimationFrame(tick);
}
choose(0);
requestAnimationFrame(tick);
window.station = {
  choose,
  seek,
  view,
  get plan() {
    return run;
  },
};

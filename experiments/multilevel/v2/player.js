import { createView } from '../v1/model.js';
import { load, contactPlugin, runs } from './projection.js';
import scans from './sweep.json' with { type: 'json' };
import issues from '../../../library/review-v2.json' with { type: 'json' };
const $ = (id) => document.getElementById(id);
const views = document.querySelectorAll('[data-view]');
const verdict = {
  end: '到达目标层',
  lost: '托盘未跟随 · 偏差超限',
  jam: '持续受阻 · 伸叉卡滞',
  tip: '瓶轴倾角达到 60°',
  placement: '落座复核失败',
};
const kind = {
  jam: '伸叉卡滞',
  collision: '首次碰撞',
  unstable: '倾角超过 10°',
  tip: '倾倒',
  lost: '托盘偏差超过 95 mm',
  placement: '落座失败',
  offCentre: '瓶底偏移超出半盘宽',
};
const stage = [
  '左列取出',
  'A 站取放',
  'H12 交接',
  'B 站放置',
  'B 站取出',
  'H23 交接',
  'C 站取放',
  '右列入库',
];
const classify = (r) =>
  r.restart || (r.block ? String(r.block) : r.gust ? 'gust' : r.drop ? 'lower' : 'original');
const normal = (r) => !r.restart && !r.block && !r.gust;
const standard = (r) => r.dt === 0.001;
const firstHit = (r) => r.events.find((e) => e.kind === 'collision') ?? r.events[0];
const button = (el, text, cb) => {
  const b = document.createElement('button');
  b.textContent = text;
  b.onclick = cb;
  el.append(b);
  return b;
};
const on = (button, value) => {
  button.setAttribute('aria-pressed', String(value));
  button.classList.toggle('on', value);
};
const when = (t) => t.toFixed(4).replace(/0$/, '') + ' s';
const part = (name) =>
  name
    .replace(
      /tray.foot(-?1)\.(-?1)/,
      (_, i, j) => (i === '1' ? '右' : '左') + (j === '1' ? '前' : '后') + '支脚',
    )
    .replace('.hub', ' 转盘')
    .replace('.obstacle', ' 挡块')
    .replace('tray.plate', '托盘')
    .replace(/\.tine[0-9].*/, ' 叉尖');
let view,
  run,
  trace,
  now = 0,
  playing = false,
  last = 0,
  loading = 0,
  xray = true;
function mode(value) {
  view.mode = value;
  views.forEach((b) => on(b, b.dataset.view === value));
  if (trace) draw(true);
}
function pause() {
  playing = false;
  $('play').textContent = '播放';
}
function jump(t, angle) {
  pause();
  now = Math.max(0, Math.min(run.duration, t));
  if (angle) mode(angle);
  else draw(true);
}
function draw(snap) {
  const s = trace.at(now);
  s.xray = xray;
  view.render(s, run.id, snap);
  const yaw =
    (Math.atan2(2 * (s.qt.w * s.qt.y + s.qt.x * s.qt.z), 1 - 2 * (s.qt.y * s.qt.y + s.qt.z * s.qt.z)) * 180) /
    Math.PI;
  for (const [key, n, bad] of [
    ['tilt', s.tilt, s.tilt > 10],
    ['slip', s.offset, s.offset > 5],
    ['lag', s.lag, s.lag > 5],
    ['error', s.error, s.error > 5],
    ['yaw', yaw, false],
    ['force', s.force, s.force > 0],
  ]) {
    $(key).textContent = n.toFixed(2);
    $(key).classList.toggle('hot', bad);
  }
  $('support').textContent =
    '支撑接触 ' + (s.contact.replaceAll('bottle', '瓶底').replaceAll('+', ' / ') || '无');
  $('time').value = now;
  $('cursor').style.left = (100 * now) / run.duration + '%';
  $('clock').textContent = when(now) + ' / ' + when(run.duration);
  $('label').textContent = stage[s.phase] + '　' + s.mark[2];
  $('caption').textContent = s.pins.length
    ? part(s.pins[0].pair) + '　·　红点为首触位置'
    : now >= run.duration
      ? verdict[run.stop]
      : '拖动旋转 · 滚轮缩放 · 点击下方阶段定位';
  [...$('steps').children].forEach((b) => on(b, Number(b.dataset.phase) === s.phase));
}
function graph() {
  if (!trace) return;
  const c = $('graph');
  c.width = c.clientWidth * 2;
  c.height = c.clientHeight * 2;
  const g = c.getContext('2d');
  for (const [i, color, peak] of [
    [31, '#007278', run.peak[1]],
    [30, '#be6028', run.peak[0]],
  ]) {
    g.strokeStyle = color;
    g.lineWidth = 3;
    g.beginPath();
    for (const row of trace.rows)
      g.lineTo(
        (row[0] / 10000 / run.duration) * c.width,
        c.height - 5 - (row[i] / 100 / Math.max(0.02, peak)) * (c.height - 12),
      );
    g.stroke();
  }
  for (const e of run.events) {
    g.fillStyle = '#ac4128';
    g.fillRect((e.time / run.duration) * c.width, 0, 4, 21);
  }
}
function panel() {
  const hit = firstHit(run);
  $('note').textContent =
    (run.restart
      ? '从 ' + run.restart + ' 独立起步，仅验证本段，不计为整程。'
      : run.drop
        ? '仅作定位对照。下移会增加与横梁的包络重叠，未定型。'
        : '原车在首次载物回中时发生干涉，另选分段用例查看 L2 和 L3。') +
    (run.gust ? '　H23 上施加 8 N 侧推 90 ms。' : '');
  $('compare').textContent = classify(run) === 'original' ? '切换下移对照' : '查看原尺寸';
  $('event').textContent = hit ? '定位异常' : '定位换向';
  $('time').max = run.duration;
  $('outcome').textContent = run.passed ? '完成两次交接与入库' : verdict[run.stop];
  $('outcome').classList.toggle('pass', run.passed);
  $('events').replaceChildren();
  $('steps').replaceChildren();
  const stages = new Set();
  for (const [t, i, n] of run.marks) {
    if (stages.has(i)) continue;
    stages.add(i);
    const b = button($('steps'), stage[i], () => jump(t, 'load'));
    b.dataset.phase = i;
  }
  const rows = [];
  for (const [t, i, name] of run.marks) {
    if (name.includes('换向')) rows.push([t + 0.325, name, 'top']);
    if (name.startsWith('H')) rows.push([t, name.substring(0, 3) + ' · 落座复核', 'load']);
  }
  for (const e of run.events)
    rows.push([
      e.time,
      kind[e.kind] + ' ' + part(e.pair),
      e.kind === 'collision' || e.kind === 'jam' ? 'base' : 'load',
      true,
    ]);
  for (const [t, name, camera, problem] of rows.sort((a, b) => a[0] - b[0])) {
    const b = button($('events'), name, () => jump(t, camera));
    const tag = document.createElement('b');
    tag.textContent = when(t);
    b.prepend(tag);
    if (problem) b.classList.add('danger');
  }
}
function locate() {
  const e = firstHit(run);
  if (e) jump(e.time, e.kind === 'collision' ? 'base' : 'load');
  else jump(run.marks.find((m) => m[2].includes('换向'))[0] + 0.325, 'top');
}
async function select(syncTime) {
  const pending = ++loading;
  pause();
  const scenario = $('scenario').value;
  const options = runs.filter((r) => classify(r) === scenario && r.id === $('size').value);
  const routes = [...new Set(options.map((o) => o.f))];
  const prior = +$('route').value || 4;
  $('route').replaceChildren();
  for (const f of routes)
    $('route').add(
      new Option(['H12', 'H23', 'B'].includes(scenario) ? '独立分段' : f + 'F → ' + (6 - f) + 'F', f),
    );
  $('route').value = routes.includes(prior) ? prior : routes[0];
  $('route').disabled = routes.length === 1;
  const candidates = options.filter((o) => o.f === +$('route').value);
  $('dt').disabled = candidates.length === 1;
  if ($('dt').disabled) $('dt').value = '1';
  const selection = candidates.find((r) => r.dt * 1000 === +$('dt').value);
  const data = await load(selection);
  if (pending !== loading) return;
  trace = data;
  run = selection;
  panel();
  graph();
  if (typeof syncTime === 'number') jump(syncTime, 'base');
  else locate();
  document.body.dataset.record = String(runs.indexOf(run));
}
function results() {
  const named = (standardRuns) => standardRuns.filter((r) => r.passed).length + ' / ' + standardRuns.length;
  const base = runs.filter((r) => standard(r) && normal(r) && !r.drop);
  const alt = runs.filter((r) => standard(r) && normal(r) && r.drop);
  const extra = runs.filter((r) => r.restart);
  const blocked = runs.filter((r) => standard(r) && r.block);
  const swept = scans.reduce((acc, v) => acc + v.poses, 0);
  $('reportBody').innerHTML =
    '<h2>接触验证 · ' +
    runs.length +
    ' 条刚体轨迹</h2>' +
    '<p>原尺寸在 L1 收叉时受阻。L2 和 L3 的记录分别从固定支座重新开始，不能算作一条连续任务。</p>' +
    '<table><tr><th>1 ms 步长</th><th>本轮结果</th></tr>' +
    '<tr><td>原尺寸</td><td>' +
    named(base) +
    ' 完成</td></tr>' +
    '<tr><td>原尺寸分段</td><td>' +
    extra.filter((r) => !r.passed).length +
    ' / ' +
    extra.length +
    ' 失败</td></tr>' +
    '<tr><td>转盘下移 8 mm</td><td>' +
    named(alt) +
    ' 完成</td></tr>' +
    '<tr><td>下移后分别加挡块</td><td>' +
    blocked.filter((r) => r.stop === 'jam').length +
    ' / ' +
    blocked.length +
    ' 卡滞</td></tr>' +
    '</table><h3>原轨迹几何检查 · ' +
    swept.toLocaleString() +
    ' 个姿态</h3>' +
    '<p>原尺寸的动力学测试在载物换向之前已停止。换向重叠量来自原轨迹的几何扫描。车内固定件和嵌套节的配合另行核对，未参与同车碰撞求解。</p>' +
    '<p>H23 侧推测试中，100 和 250 mL 瓶先滑移后倾倒，500 mL 瓶偏离中心，交接复核失败。</p>' +
    '<h3>当前轨迹峰值</h3><p>瓶轴倾角 ' +
    run.peak[0] +
    '°，瓶底偏移 ' +
    run.peak[1] +
    ' mm，托盘轨迹偏差 ' +
    run.peak[2] +
    ' mm，单点异常法向力 ' +
    run.maxForce +
    ' N。</p>' +
    '<p>伸叉偏差超过 5 mm 且实速低于 20 mm/s 持续 100 ms 记为卡滞。托盘与轨迹偏差超过 95 mm 截止。瓶轴偏离竖直超过 10° 预警，达到 60° 记为倾倒。红点标首触位置，曲线为抽样回放。</p>' +
    '<p>模拟质量、摩擦和力限均未实测。侧推后位移对步长敏感，尤其是 100 mL 瓶。当前结果只用于定位干涉。</p>';
  const heading = document.createElement('h3');
  heading.textContent = '暂用器材库 · ' + issues.length + ' 项冲突与待核条件';
  $('reportBody').append(heading);
  for (const issue of issues) {
    const note = document.createElement('p');
    const title = document.createElement('strong');
    title.textContent = issue.type + '　';
    note.append(title, issue.note);
    $('reportBody').append(note);
  }
  button($('reportBody'), '导出本次记录', () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify({
            run,
            columns:
              't×10000, qpos(SI)×1e5 [3×(lift,turn,s1,s2,s3),tray xyz wxyz,bottle xyz wxyz], tilt/offset/error/lag ×100, contacts, N×100',
            rows: trace.rows,
          }),
        ],
        { type: 'application/json' },
      ),
    );
    a.download = 'contact-' + runs.indexOf(run) + '.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  $('details').showModal();
}
function tick(t) {
  if (playing) {
    now = Math.min(
      run.duration,
      now + (Math.max(0, Math.min(120, t - last)) * Number($('speed').value)) / 1000,
    );
    if (now >= run.duration) pause();
    draw(false);
  }
  last = t;
  requestAnimationFrame(tick);
}
async function start() {
  view = createView($('scene'), contactPlugin);
  view.controls.addEventListener('start', () => mode('free'));
  view.controls.addEventListener('change', () => {
    if (view.mode === 'free' && trace) draw(false);
  });
  views.forEach((b) => (b.onclick = () => mode(b.dataset.view)));
  on($('xray'), xray);
  $('xray').onclick = () => {
    xray = !xray;
    on($('xray'), xray);
    draw(true);
  };
  $('compare').onclick = () => {
    const baseline = classify(run) === 'original';
    $('scenario').value = baseline ? 'lower' : 'original';
    select(
      normal(run)
        ? Math.min(
            now,
            runs.find(
              (r) => r.id === run.id && r.f === run.f && r.dt === run.dt && classify(r) === 'original',
            ).duration,
          )
        : undefined,
    );
  };
  for (const k of ['size', 'scenario', 'route', 'dt']) $(k).onchange = select;
  $('time').oninput = () => jump(Number($('time').value));
  $('event').onclick = locate;
  $('start').onclick = () => jump(0, 'overview');
  $('play').onclick = () => {
    if (playing) return pause();
    if (now >= run.duration) jump(0, 'load');
    playing = true;
    last = performance.now();
    $('play').textContent = '暂停';
  };
  $('report').onclick = () => {
    pause();
    results();
  };
  new ResizeObserver(() => {
    view.resize();
    if (trace) {
      graph();
      draw(true);
    }
  }).observe($('scene'));
  await select();
  requestAnimationFrame(tick);
}
start().catch((e) => {
  $('label').textContent = '无法加载回放，请使用支持 WebGL 2 和 gzip 解压的浏览器。';
  console.error(e);
});

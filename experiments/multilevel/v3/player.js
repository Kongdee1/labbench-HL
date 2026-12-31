import { createView } from '../v1/model.js';
import { load, contactPlugin, runs, older } from './projection.js';
import { inspect } from './inspect.js';
import scans from './sweep.json' with { type: 'json' };
import issues from '../../../library/review-v3.json' with { type: 'json' };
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
  (r.extra ? 'x' : '') +
  (r.restart || (r.block ? String(r.block) : r.gust ? 'gust' : r.drop ? 'lower' : 'original'));
let version = 3;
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
    .replace(/tray\.liner.*/, '瓶体内衬')
    .replace(/tray\.ear.*/, '导向耳')
    .replace('bottle.body', '瓶身')
    .replace(/\.guide-?1/, ' 侧板')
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
  $('version').textContent = run.version === 2 ? 'v2 · 基线' : run.extra ? 'v3 · 补测' : 'v3 · 改版';
  const other = (run.version === 3 ? older : runs)[run.index];
  $('plate').textContent = other
    ? 'v' +
      other.version +
      ' 同工况 · ' +
      verdict[other.stop] +
      '，峰值倾角 ' +
      other.peak[0] +
      '°，瓶底偏移 ' +
      other.peak[1] +
      ' mm。'
    : '该补测工况无 v2 配对。';
  $('note').textContent =
    (run.restart
      ? '从 ' + run.restart + ' 独立起步，仅验证本段，不计为整程。'
      : run.drop
        ? '转盘下移 8 mm 的诊断组，仅用于对照。'
        : run.extra
          ? '原位故障补测，单独统计。'
          : run.version === 2
            ? 'v2 收叉时支脚碰转盘，回放停止在失跟处。'
            : '缩径转盘、四节并排伸叉与分瓶内衬。规格暂用。') +
    (run.gust ? '　H23 上施加 8 N 侧推 90 ms。' : '');
  $('compare').textContent = run.extra ? '无配对' : run.version === 3 ? '切至 v2 基线' : '切至 v3 改版';
  $('compare').disabled = !!run.extra;
  $('event').textContent = hit ? '定位异常' : '定位换向';
  $('time').max = run.duration;
  $('outcome').textContent = run.passed
    ? run.restart
      ? '本段完成至入库'
      : '完成两次交接与入库'
    : run.stop === 'end'
      ? '落座完成 · 有接触，原判据未通过'
      : verdict[run.stop];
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
  if (scenario.startsWith('x')) version = 3;
  const options = (version === 3 ? runs : older).filter(
    (r) => classify(r) === scenario && r.id === $('size').value,
  );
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
  else if (run.version === 3 && normal(run) && !run.drop) jump(firstHit(older[run.index]).time, 'base');
  else locate();
  document.body.dataset.record = run.version + '-' + run.index;
}
function results() {
  const base = runs.filter((r) => !r.extra && standard(r));
  const table = [
    ['原位整程通过', (r) => normal(r) && !r.drop, (r) => r.passed],
    ['分段通过', (r) => r.restart, (r) => r.passed],
    ['下移 8 mm 通过', (r) => normal(r) && r.drop, (r) => r.passed],
    ['挡块触发卡滞', (r) => r.block, (r) => r.stop === 'jam'],
    ['侧推后倾倒', (r) => r.gust, (r) => r.stop === 'tip'],
    ['侧推后完成落座', (r) => r.gust, (r) => r.stop === 'end' && r.checks.every((c) => c[3])],
    ['侧推按原规则通过', (r) => r.gust, (r) => r.passed],
  ];
  function score(group, success) {
    return group.filter(success).length + ' / ' + group.length;
  }
  const numbers = table
    .map(([label, cond, success]) => {
      const group = base.filter(cond);
      return (
        '<tr><td>' +
        label +
        '</td><td>' +
        score(
          group.map((r) => older[r.index]),
          success,
        ) +
        '</td><td>' +
        score(group, success) +
        '</td></tr>'
      );
    })
    .join('');
  const swept = scans.reduce((acc, v) => acc + v.poses, 0);
  $('reportBody').innerHTML =
    '<h2>五层三车 · 63 组配对</h2>' +
    '<table><tr><th>主试验 · 1 ms</th><th>v2</th><th>v3</th></tr>' +
    numbers +
    '</table>' +
    '<p>原位整程覆盖 3 种瓶和 5 对起止层。挡块与侧推沿用下移组。另有 12 组步长减半复查。v3 原位故障补测 15 条，单独列入场景。</p>' +
    '<p>侧推触发内衬和交接侧板接触，原判据保留碰撞记录。未失稳且落座完成也不能计作无碰撞通过。卡滞要求跟踪误差超过 5 mm、速度低于 20 mm/s 持续 100 ms。瓶轴超过 10° 预警，达到 60° 判倾倒。</p>' +
    '<h3>v3 几何扫描 · ' +
    swept.toLocaleString() +
    ' 个姿态</h3>' +
    '<p>外部干涉 ' +
    scans.reduce((n, s) => n + Object.keys(s.conflicts).length, 0) +
    ' 组。内部配合另行复核。质量、惯量、摩擦与力限沿用 v2，未实测。</p>' +
    '<h3>当前 v' +
    run.version +
    ' 轨迹峰值</h3><p>瓶轴倾角 ' +
    run.peak[0] +
    '°，瓶底偏移 ' +
    run.peak[1] +
    ' mm，托盘轨迹偏差 ' +
    run.peak[2] +
    ' mm，单点异常法向力 ' +
    run.maxForce +
    ' N。</p>';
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
    a.download = 'contact-v' + run.version + '-' + run.index + '.json';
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
  $('partsBtn').onclick = () => {
    pause();
    inspect(run);
  };
  $('compare').onclick = () => {
    version = run.version === 2 ? 3 : 2;
    const next = (version === 3 ? runs : older)[run.index];
    select(Math.min(now, next.duration));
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

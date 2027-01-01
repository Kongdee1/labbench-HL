import { island, bottleIds, faults, spec, service } from './engine.js';
import { fleet } from './fleet.js';
import { fleetView } from './fleet-view.js';
import { islandView } from './scene.js';
import checks from './checks.json' with { type: 'json' };
import grip from './grip.json' with { type: 'json' };
import reviews from '../../../library/review-island-b-v1.json' with { type: 'json' };

const $ = (id) => document.getElementById(id);
const str = (id, value) => ($(id).textContent = value);
function indicate(id, key) {
  for (const b of $(id).querySelectorAll('button'))
    b.setAttribute('aria-pressed', String(key) === b.dataset.key);
}
function options(id, list, fn) {
  if (list)
    $(id).innerHTML = list
      .map(([value, label]) => '<button data-key="' + value + '">' + label + '</button>')
      .join('');
  $(id).onclick = (ev) => {
    const b = ev.target.closest('button');
    if (b) fn(b.dataset.key);
  };
}
let id = 'gl250',
  f = 4,
  dual = false,
  mode = 'overview',
  scope = 'one';
let q,
  old,
  selection,
  view3,
  version = 0,
  ready = false;
let t = 0,
  end = 0,
  running = false,
  last,
  preview = false;
const view = islandView($('island'), pick);
function pick(n) {
  f = Number(n);
  load();
}
options(
  'slots',
  [1, 2, 3, 4, 5].map((n) => [n, 'I0' + n]),
  pick,
);
options(
  'sizes',
  bottleIds.map((id) => [id, spec(id).capacityML + ' mL']),
  (value) => {
    id = value;
    load();
  },
);
options('camera', null, changeMode);
options('fleetJump', null, (key) => {
  const mark = old.stages.find((x) => x.name.startsWith(key + ' '));
  seek(
    mark.t +
      (key === 'B'
        ? service.fillSlide + service.check + q.dose / service.fillRate / 2
        : service.instrumentSlide + service.ack + 1),
  );
});
options('display', null, (value) => {
  if (dual === (value === 'dual')) return;
  dual = value === 'dual';
  if (dual && $('fault').value !== 'none') $('fault').value = 'none';
  load();
});
options('scope', null, (value) => {
  scope = value;
  compare();
});
$('fault').innerHTML = Object.entries(faults)
  .map(
    ([value, label]) =>
      '<option value="' +
      value +
      '">' +
      (value === 'none' ? '正常工单 · 可注入异常' : '异常 · ' + label) +
      '</option>',
  )
  .join('');
$('fault').onchange = () => {
  if ($('fault').value !== 'none') dual = false;
  load();
};
$('dose').oninput = () => load();
function changeMode(key) {
  mode = key;
  str(
    'armTitle',
    key === 'gap'
      ? 'B 供液 · 侧向剖视'
      : key === 'work'
        ? '工作口 · 隐去臂身'
        : dual
          ? '单臂 B · 运动学'
          : '单臂 B　/　运动学预演',
  );
  indicate('camera', key);
  view.mode(key);
  if (ready) view3.mode(key);
}
function compare() {
  const all = scope === 'all';
  indicate('scope', scope);
  const fail = !all && q.stopped;
  if (fail) {
    str('metrics', '异常单只检查停止与保留状态。');
    str('difference', '');
    str('note', '选择正常工单恢复双画面。15 单均值只统计正常工单。');
    return;
  }
  const a = all ? checks.summary.island : { ...selection.island, duration: q.duration };
  const b = all ? checks.summary.fleet : { ...selection.fleet, duration: old.duration };
  const rows = [
    ['运输与核验 / s', 'rawDuration', 2],
    ['含服务 / s', 'duration', 2],
    ['主搬运水平 / mm', 'distance', 0],
    ['全程水平 / mm', 'bottleDistance', 0],
    ['搬运段数', 'legs', all ? 1 : 0],
    ['跨车交接', 'handoffs', 0],
  ];
  $('metrics').innerHTML =
    '<table><thead><tr><th>每单</th><th>单臂 B</th><th>三车 v3</th></tr></thead><tbody>' +
    rows
      .map(
        ([name, key, dp]) =>
          '<tr><td>' +
          name +
          '</td><td>' +
          a[key].toFixed(dp) +
          '</td><td>' +
          b[key].toFixed(dp) +
          '</td></tr>',
      )
      .join('') +
    '</tbody></table>';
  str(
    'difference',
    '单臂预计节省 ' +
      (b.duration - a.duration).toFixed(2) +
      ' s ／ ' +
      (100 * (1 - a.duration / b.duration)).toFixed(1) +
      '%',
  );
  str(
    'note',
    '两侧均加 ' +
      (a.duration - a.rawDuration).toFixed(1) +
      ' s 模拟服务。三车沿用原轨迹，单臂按运动学计时。全程计入抽屉和滑座带瓶行程。',
  );
}
function load(initial = false) {
  const key = ++version;
  if (['work', 'gap'].includes(mode)) mode = 'overview';
  preview = initial;
  running = false;
  q = island(id, f, Number($('dose').value), $('fault').value);
  old = fleet(id, f, q.dose);
  selection = checks.rows.find((r) => r.id === id && r.f === f);
  end = dual ? Math.max(q.duration, old.duration) : q.duration;
  t = initial ? q.segments.find((p) => p.name === '搬运至核验座').t : 0;
  if (q.stopped) scope = 'one';
  str('doseNum', q.dose + ' mL');
  str('return', '归还至 O0' + q.to);
  $('order').innerHTML =
    '<span class="dot"></span>' +
    q.target +
    '　I0' +
    f +
    ' → O0' +
    q.to +
    '　·　' +
    spec(id).capacityML +
    ' mL';
  indicate('slots', f);
  indicate('sizes', id);
  indicate('display', dual ? 'dual' : 'solo');
  $('viewport').classList.toggle('dual', dual);
  $('paired').hidden = !dual;
  $('paired').innerHTML =
    '本单含服务估算　<strong>单臂 ' +
    q.duration.toFixed(2) +
    ' s</strong>　/　三车 ' +
    old.duration.toFixed(2) +
    ' s　·　同一时钟';

  $('seek').max = end;
  options(
    'stages',
    q.stages.map((s, i) => [i, s.name]),
    (index) => {
      const stage = q.stages[index];
      if (mode === 'gap') changeMode('work');
      if (!dual && mode === 'overview' && ['A 核验', 'B 供液', 'C 交接'].includes(stage.name))
        changeMode('work');
      if (mode === 'work' && ['选格', '单件拣选', '出舱', '归档'].includes(stage.name))
        changeMode('overview');
      // Show the key action on stage selection. Scrubbing still covers entry and exit.
      const offset =
        stage.name === '单件拣选'
          ? q.segments.find((p) => p.name === '垂直提离').t - stage.t + 0.55
          : stage.name === 'B 供液'
            ? service.fillSlide + service.check + q.dose / service.fillRate / 2
            : stage.name === 'C 交接'
              ? service.instrumentSlide + service.ack + 1
              : 0;
      seek(stage.t + offset);
    },
  );
  const tests = grip.cases.filter((c) => c.id === id);
  const failed = tests.filter((c) => !c.passed).length;
  const gap = selection.audit.minClearance;
  $('readout').classList.toggle('alarm', !!failed);
  str(
    'readout',
    '8 mL 基准 · 供液塔最近 ' +
      gap.toFixed(0) +
      ' mm。夹持台架 ' +
      (tests.length - failed) +
      '/' +
      tests.length +
      (failed ? '，低摩擦下未提起。' : '，未验证整机接触。'),
  );
  view.select(q);
  ready = false;
  view.resize();
  changeMode(mode);
  compare();
  if (dual) {
    str('fleetStep', '正在读取 v3 档案…');
    activateFleet(key).catch((e) => {
      if (key === version) str('fleetStep', '历史回放读取失败 · ' + e.message);
    });
  }
  redraw();
}
async function activateFleet(key) {
  view3 ??= await fleetView($('fleet'));
  if (key !== version) return;
  await view3.select(id, f, q.dose);
  if (key !== version) return;
  ready = true;
  view3.resize();
  view3.mode(mode);
  redraw();
}
const icon = (play) =>
  '<svg viewBox="0 0 24 24" style="fill:currentColor;stroke:none"><path d="' +
  (play ? 'M5 4h5v16H5zm9 0h5v16h-5z' : 'M6 3l15 9-15 9z') +
  '"/></svg>';
function redraw() {
  const s = q.at(t);
  if (mode === 'work' && running && (s.dst > 0 || s.holder === 'O')) changeMode('overview');
  view.render(s);
  if (dual && ready) {
    view3.render(t);
    str('fleetStep', t >= old.duration ? '已归档' : old.at(t).name);
  }
  str('armStep', s.stop ? '保留现场' : t >= q.duration ? '已归档' : s.name);
  str(
    'holder',
    s.holderName + ' · ' + (s.reserved ? '已预留' : t >= q.duration && !q.stopped ? '已核销' : '未预留'),
  );
  str('grip', Math.round(s.gap) + ' / ' + Math.round(s.bottom) + ' mm');
  str('doseState', s.delivered.toFixed(1) + ' / ' + s.water.toFixed(1) + ' mL');
  str('identity', '读码 ' + s.read);
  str('receipt', s.receipt);
  str(
    'status',
    s.stop ? '联锁停止' : preview ? '拣选预览' : t >= q.duration ? '已归档' : running ? '运行中' : '已暂停',
  );
  str(
    'event',
    s.stop ||
      (preview
        ? '从头播放可看整单'
        : t >= q.duration
          ? dual && t < end
            ? '等待三车回放结束'
            : '已归还至 O0' + q.to
          : q.stages[s.stage].name + ' · ' + s.holderName),
  );
  $('watch').classList.toggle('alarm', !!s.stop);
  $('seek').value = t;
  str('clock', t.toFixed(1) + ' / ' + end.toFixed(1) + ' s');
  const play = running ? '暂停' : preview ? '从头播放' : t >= end ? '重播' : '播放';
  if ($('play').dataset.action !== play) {
    $('play').innerHTML = icon(running) + play;
    $('play').dataset.action = play;
  }
  indicate('stages', s.stage);
}
function seek(value) {
  if (mode === 'gap') changeMode('work');
  preview = running = false;
  t = Math.min(end, Math.max(0, value));
  if (mode === 'work' && (t === 0 || (t >= q.duration && !q.stopped))) changeMode('overview');
  redraw();
}
$('seek').oninput = (e) => seek(Number(e.target.value));
$('rewind').onclick = () => seek(0);
$('play').onclick = () => {
  if (mode === 'gap') changeMode('work');
  if (t >= end || preview) {
    t = 0;
    if (mode === 'work') changeMode('overview');
  }
  preview = false;
  running = !running;
  if (running) last = performance.now();
  redraw();
};
function tick(now) {
  if (running) {
    const dt = Math.min(0.25, Math.max(0, (now - last) / 1000));
    last = now;
    t = Math.min(end, t + dt * Number($('speed').value));
    if (t >= end) running = false;
    redraw();
  }
  requestAnimationFrame(tick);
}
document.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && !$('risksheet').open && e.target === document.body) {
    e.preventDefault();
    $('play').click();
  }
});
const failures = grip.cases.filter((c) => !c.passed);
$('review').innerHTML =
  '<p>全部暂用。15 单检查几何路径，另做 12 次自由瓶夹持。两类结果独立。</p>' +
  reviews.review
    .map(
      (r) =>
        '<h3 class="' +
        (r.type === '冲突' ? 'alarm' : '') +
        '">' +
        r.id +
        '　' +
        r.type +
        ' · ' +
        r.name +
        '</h3><p>' +
        r.detail +
        '</p>',
    )
    .join('') +
  '<h3>夹持台架 · ' +
  failures.length +
  ' 次未通过</h3><table><tr><th>瓶型 / mL</th><th>摩擦系数</th><th>步长 / ms</th><th>结果</th></tr>' +
  grip.cases
    .map(
      (c) =>
        '<tr><td>' +
        spec(c.id).capacityML +
        '</td><td>' +
        c.mu +
        '</td><td>' +
        c.dt * 1000 +
        '</td><td class="' +
        (c.passed ? '' : 'alarm') +
        '">' +
        (c.passed ? '通过' : '未提起') +
        '</td></tr>',
    )
    .join('') +
  '</table>';
const inspect = document.createElement('button');
inspect.className = 'primary';
inspect.textContent = '查看 500 mL 瓶与供液塔间隙';
inspect.onclick = () => {
  $('risksheet').close();
  dual = false;
  id = 'gl500';
  $('fault').value = 'none';
  $('dose').value = 8;
  load();
  $('stages').querySelector('[data-key="3"]').click();
  changeMode('gap');
};
$('review').prepend(inspect);
$('risks').onclick = () => {
  running = false;
  redraw();
  $('risksheet').showModal();
  $('risksheet').scrollTop = 0;
};
$('close').onclick = () => $('risksheet').close();
load(true);
new ResizeObserver(() => {
  view.resize();
  if (dual && ready) view3.resize();
}).observe($('panes'));
requestAnimationFrame(tick);

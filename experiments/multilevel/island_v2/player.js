import survey from './sweep.json' with { type: 'json' };
import { load } from './replay.js';
import { islandView } from './scene.js';
import { island, bottleIds, spec, service } from '../island_v1/engine.js';
import { islandView as legacyView } from '../island_v1/scene.js';
import { fleet } from '../island_v1/fleet.js';
import { fleetView } from '../island_v1/fleet-view.js';
import baseline from '../island_v1/checks.json' with { type: 'json' };
import checks from './checks.json' with { type: 'json' };
import reviews from '../../../library/review-island-b-v2.json' with { type: 'json' };
import oldGrip from '../island_v1/grip.json' with { type: 'json' };
import grip from './grip.json' with { type: 'json' };

const $ = (id) => document.getElementById(id);
function text(id, value) {
  if ($(id).textContent !== value) $(id).textContent = value;
}
function indicate(id, key) {
  for (const b of $(id).querySelectorAll('button')) {
    const pressed = String(key) === b.dataset.key;
    if (b.ariaPressed !== String(pressed)) b.setAttribute('aria-pressed', String(pressed));
  }
}
function options(id, items, select) {
  if (items)
    $(id).replaceChildren(
      ...items.map(([key, name]) => {
        const button = document.createElement('button');
        button.dataset.key = key;
        button.textContent = name;
        return button;
      }),
    );
  $(id).onclick = (e) => {
    const b = e.target.closest('button');
    if (b) select(b.dataset.key);
  };
}
const capacity = (id) => spec(id).capacityML + ' mL';
const dose = 8;
let id = 'gl500',
  f = 4,
  mu = 0.58,
  dt = 0.001;
let probe = false;
let display = 'solo',
  scope = 'one',
  mode = 'overview';
let q,
  legacy,
  cars,
  reference,
  peerView,
  t = 0,
  end = 0,
  liftTime = 0;
let revision = 0,
  ready = false,
  preview = true,
  running = false,
  last;
const view = islandView($('island'), pick);

$('block').onclick = () => {
  probe = !probe;
  display = 'solo';
  preview = false;
  mode = probe ? 'gap' : 'overview';
  t = 0;
  if (probe) {
    f = 4;
    mu = 0.15;
    dt = 0.001;
  }
  openJob();
};
function pick(n) {
  probe = false;
  f = Number(n);
  openJob();
}
options(
  'slots',
  [1, 2, 3, 4, 5].map((n) => [n, 'I0' + n]),
  pick,
);
options(
  'sizes',
  bottleIds.map((key) => [key, capacity(key)]),
  (key) => {
    id = key;
    openJob();
  },
);
options(
  'friction',
  [
    [0.58, '0.58'],
    [0.15, '0.15'],
  ],
  (key) => {
    probe = false;
    mu = Number(key);
    openJob();
  },
);
options(
  'steps',
  [
    [0.001, '1.0'],
    [0.0005, '0.5'],
  ],
  (key) => {
    probe = false;
    dt = Number(key);
    openJob();
  },
);
options('display', null, (key) => {
  if (display === key && !probe) return;
  if (probe) {
    probe = false;
    mode = 'overview';
    t = 0;
  }
  display = key;
  openJob();
});
options('scope', null, (key) => {
  scope = key;
  if (ready && !probe) compare();
});
options('camera', null, (key) => {
  if (!ready) return;
  camera(key);
  if (key === 'hook') seek(liftTime);
  if (key === 'gap') seek(serviceTime(q, 'B'));
});
options('otherJump', null, (key) => {
  if (!ready || !reference) return;
  camera('work');
  seek(serviceTime(reference, key));
});

function camera(key, oldTowerSection = false) {
  mode = key;
  const special = {
    hook: '承托特写 · 前挡块半透明',
    gap: probe ? 'B 侧视 · 注入挡块' : 'B 侧视 · 标称间隙',
    work: '工作口 · 隐去臂身',
  };
  text('armTitle', '单臂 v2 · ' + (special[key] ?? 'MuJoCo'));
  text(
    'hint',
    key === 'hook' || key === 'gap' ? '切到全景可旋转、缩放和选瓶' : '拖动旋转　滚轮缩放　点击左匣选瓶',
  );
  indicate('camera', key);
  if (oldTowerSection) text('armTitle', 'v2 轨迹 · 叠加旧塔几何');
  view.mode(key, oldTowerSection);
  peerView?.mode(key === 'hook' ? 'follow' : key === 'gap' ? 'work' : key);
}
function serviceTime(job, key) {
  if (job.fault === 'blocked') return job.duration;
  const start = job.stages.find((s) => s.name.startsWith(key + ' ')).t;
  return (
    start +
    (key === 'B'
      ? service.fillSlide + service.check + dose / service.fillRate / 2
      : service.instrumentSlide + service.ack + service.busy / 2)
  );
}
function selectStage(index) {
  if (!ready) return;
  const stage = q.stages[index];
  if (stage.name === '单件拣选') {
    camera('hook');
    seek(liftTime);
  } else if (/^[ABC] /.test(stage.name)) {
    camera('work');
    seek(stage.name.startsWith('A') ? stage.t : serviceTime(q, stage.name[0]));
  } else {
    camera('overview');
    seek(stage.t);
  }
}

// Plot maxima of replay frames in time bins. Exact solver peaks and verdicts
// come from checks.json, independently of replay sampling or the screen size.
const channels = [
  ['hookL', '左钩托力', 'N', '#65e0cc'],
  ['hookR', '右钩托力', 'N', '#83c8ff'],
  ['tilt', '瓶身倾角', '°', '#f7c374'],
  ['offset', '相对偏移', 'mm', '#d2b7ff'],
].map(([key, label, unit, color]) => {
  const el = document.createElement('button');
  el.className = 'channel';
  el.style.setProperty('--curve', color);
  el.innerHTML =
    '<span>' +
    label +
    ' / ' +
    unit +
    '<b>—</b></span>' +
    '<svg viewBox="0 0 160 38" preserveAspectRatio="none" aria-hidden="true">' +
    '<path class="axis" d="M0 36 H160"/><path/><line y1="1" y2="37"/></svg>';
  $('channels').append(el);
  return {
    key,
    label,
    unit,
    el,
    value: el.querySelector('b'),
    path: el.querySelector('path:nth-of-type(2)'),
    cursor: el.querySelector('line'),
  };
});
function plot() {
  const bins = 160;
  const data = channels.map(() => ({ values: new Float64Array(bins), peak: 0, time: 0 }));
  let lifted;
  for (const time of q.times) {
    const s = q.at(time);
    if (lifted === undefined && s.bottom > 160 && s.hookL > 0 && s.hookR > 0) lifted = time;
    const x = Math.min(bins - 1, Math.floor((time / q.duration) * bins));
    channels.forEach(({ key }, i) => {
      const d = data[i];
      d.values[x] = Math.max(d.values[x], s[key]);
      if (s[key] > d.peak) {
        d.peak = s[key];
        d.time = time;
      }
    });
  }
  liftTime = lifted ?? q.stages.find((s) => s.name === '单件拣选').t;
  channels.forEach(({ key, label, unit, path, el }, i) => {
    const { peak, time, values } = data[i];
    const coords = Array.from(values, (v, x) => x + ',' + (36 - (33 * v) / (peak || 1)).toFixed(2));
    path.setAttribute('d', 'M' + coords.join(' L'));
    el.title = label + '回放帧峰值 ' + peak.toFixed(3) + ' ' + unit + ' · ' + time.toFixed(3) + ' s';
    el.onclick = () => {
      if (!ready) return;
      camera(key.startsWith('hook') ? 'hook' : 'follow');
      seek(time);
    };
  });
}

function compare() {
  const all = scope === 'all';
  indicate('scope', scope);
  const group = checks.summary.groups.find((g) => g.mu === mu && g.dt === dt);
  const v2 = all ? group : q.result;
  const history = all ? baseline.summary : baseline.rows.find((r) => r.id === id && r.f === f);
  const versions = [v2, history.island, history.fleet];
  const metrics = [
    ['运输与核验 / s', 'rawDuration', 2],
    ['含服务 / s', 'duration', 2],
    ['带载水平 / mm', 'distance', 0],
    ['全程水平 / mm', 'bottleDistance', 0],
    ['搬运段数', 'legs', all ? 1 : 0],
    ['跨车交接', 'handoffs', 0],
  ];
  $('metrics').innerHTML =
    '<table><thead><tr><th>每单</th><th>单臂 v2</th><th>单臂 v1</th><th>三车 v3</th></tr></thead><tbody>' +
    metrics
      .map(
        ([title, key, dp]) =>
          '<tr><td>' +
          title +
          '</td>' +
          versions.map((v) => '<td>' + v[key].toFixed(dp) + '</td>').join('') +
          '</tr>',
      )
      .join('') +
    '</tbody></table>';
  const difference = v2.duration - history.fleet.duration;
  const penalty = v2.duration - history.island.duration;
  text(
    'difference',
    'v2 比 v1 ' +
      (penalty > 0 ? '多 ' : '少 ') +
      Math.abs(penalty).toFixed(2) +
      ' s，比三车' +
      (difference < 0 ? '少 ' : '多 ') +
      Math.abs(difference).toFixed(2) +
      ' s。',
  );
  text(
    'note',
    '本组通过 ' +
      group.passed +
      ' / ' +
      group.count +
      '。v1 按运动学计时。三车沿用原运输轨迹，另加 14.9 s 模拟服务。单臂全程计入抽屉与滑座。' +
      (all ? '均值包含本组全部排程。' : ''),
  );
}
function report() {
  const r = q.result;
  $('comparison').hidden = probe;
  $('clearance').hidden = probe;
  if (probe) {
    text('verdict', '故障注入 · 独立计数');
    $('verdict').classList.add('alarm');
    $('readout').classList.add('alarm');
    text(
      'readout',
      '固定 I04，μ 0.15，步长 1 ms。橙色挡块位于 B 滑座路径。' +
        r.end.toFixed(3) +
        ' s 首次接触即截断仿真，未供液。未模拟制动。',
    );
    $('issue').hidden = false;
    text('issue', '慢放碰撞前 1 秒');
    $('issue').onclick = () => {
      camera('gap');
      seek(r.end - 1);
      $('speed').value = '.25';
      running = true;
      last = performance.now();
      redraw();
    };
    return;
  }
  $('verdict').classList.toggle('alarm', !r.passed);
  text('verdict', r.passed ? '本单通过' : '本单未通过');
  $('readout').classList.toggle('alarm', !r.passed);
  text(
    'readout',
    (r.passed ? '' : r.failures.join('、') + '。') +
      '单钩峰值 ' +
      r.peakHook.toFixed(2) +
      ' N，最大倾角 ' +
      r.maxTilt.toFixed(3) +
      '°，最大偏移 ' +
      r.maxOffset.toFixed(3) +
      ' mm。B 处瓶对塔身、瓶口对出口最小间隙分别为 ' +
      r.towerGap.toFixed(1) +
      '、' +
      r.nozzleGap.toFixed(1) +
      ' mm。',
  );
  const minima = survey.cases.find((c) => c.id === id && c.f === f && c.mu === mu && c.dt === dt).minima;
  const old = minima.oldTower;
  text('overlay', (old.mm < 0 ? '旧塔重叠 ' : '旧塔净空 ') + Math.abs(old.mm).toFixed(2) + ' mm');
  $('overlay').classList.toggle('alarm', old.mm < 0);
  $('overlay').onclick = () => {
    if (!ready) return;
    camera('gap', old);
    seek(old.t);
  };
  text('guide', '最小侧隙 ' + minima.stemLip.mm.toFixed(2) + ' mm');
  $('guide').onclick = () => {
    if (!ready) return;
    camera('hook');
    seek(minima.stemLip.t);
  };
  const first = Object.values(r.first ?? {})
    .filter((e) => Number.isFinite(e.t))
    .sort((a, b) => a.t - b.t)[0];
  $('issue').hidden = !first;
  if (first) {
    text('issue', '查看首次异常 · ' + first.t.toFixed(3) + ' s');
    $('issue').onclick = () => {
      camera('follow');
      seek(first.t);
    };
  }
  compare();
}

// A newer selection supersedes both outstanding gzip decodes. No display
// frame combines a new order with a previous order's trajectory.
async function openJob() {
  const ticket = ++revision;
  text('block', probe ? '退出挡块测试' : 'B 挡块测试');
  if (probe) {
    mode = 'gap';
    preview = false;
  }
  ready = running = false;
  $('loading').hidden = false;
  text('loading', '正在读取接触记录…');
  text('status', '读取中');
  text('event', '');
  text('return', '归还至 O0' + (6 - f));
  text('order', 'Q0' + f + '　I0' + f + ' → O0' + (6 - f) + '　·　' + capacity(id));
  for (const [key, value] of Object.entries({ slots: f, sizes: id, friction: mu, steps: dt, display }))
    indicate(key, value);
  $('old').hidden = display === 'solo';
  $('legacy').hidden = display !== 'v1';
  $('fleet').hidden = display !== 'fleet';
  $('viewport').classList.toggle('dual', display !== 'solo');
  try {
    const same =
      q &&
      (q.fault === 'blocked') === probe &&
      q.id === id &&
      q.f === f &&
      q.result.mu === mu &&
      q.result.dt === dt;
    const next = same ? q : await load(id, f, mu, dt, probe);
    if (ticket !== revision) return;
    reference = peerView = null;
    if (display === 'v1') {
      legacy ??= legacyView($('legacy'), pick);
      reference = island(id, f, dose);
      legacy.select(reference);
      peerView = legacy;
      text('otherTitle', '单臂 v1 · 运动学');
    } else if (display === 'fleet') {
      cars ??= await fleetView($('fleet'));
      if (ticket !== revision) return;
      reference = fleet(id, f, dose);
      await cars.select(id, f, dose);
      if (ticket !== revision) return;
      peerView = cars;
      text('otherTitle', '三车 v3 · 服务仅加时示意');
    }
    q = next;
    view.select(q);
    end = Math.max(q.duration, reference?.duration ?? 0);
    $('seek').max = end;
    options(
      'stages',
      q.stages.map((s, i) => [i, s.name]),
      selectStage,
    );
    if (!same) plot();
    t = preview ? q.pieces.find((s) => s.travel).t : mode === 'gap' ? serviceTime(q, 'B') : Math.min(t, end);
    view.resize();
    peerView?.resize();
    camera(mode);
    report();
    ready = true;
    redraw();
    $('loading').hidden = true;
  } catch (e) {
    if (ticket !== revision) return;
    text('loading', '回放读取失败 · ' + e.message);
    text('status', '读取失败');
    console.error(e);
  }
}
function redraw() {
  if (!ready) return;
  const s = q.at(Math.min(t, q.duration));
  if (mode === 'work' && running && s.dst > 0) camera('overview');
  view.render(s);
  if (peerView) {
    const u = Math.min(t, reference.duration);
    const other = reference.at(u);
    peerView.render(display === 'v1' ? other : u);
    text('otherStep', t >= reference.duration ? '已归档' : other.name);
  }
  const finished = t >= q.duration;
  text(
    'armStep',
    finished ? (probe ? '首次接触 · 记录结束' : q.result.passed ? '已归档' : '未通过') : s.name,
  );
  text('support', s.support);
  text('grip', (s.left + s.right).toFixed(1) + ' / ' + s.bottom.toFixed(1) + ' mm');
  text('doseState', s.delivered.toFixed(1) + ' / ' + s.water.toFixed(1) + ' mL');
  text('receipt', s.receipt);
  text('status', preview ? '提离预览' : t >= end ? '回放结束' : running ? '回放中' : '暂停');
  text(
    'event',
    s.stop ||
      (finished
        ? t < end
          ? 'v2 已结束，等待对照'
          : '归还格 O0' + q.to
        : q.stages[s.stage].name + ' · ' + s.holderName + (reference ? ' · 同步时钟' : '')),
  );
  $('watch').classList.toggle('alarm', !!s.stop || (finished && !q.result.passed));
  for (const channel of channels) {
    const x = 160 * Math.min(t / q.duration, 1);
    channel.cursor.setAttribute('x1', x);
    channel.cursor.setAttribute('x2', x);
    channel.value.textContent = s[channel.key].toFixed(channel.key.startsWith('hook') ? 2 : 3);
  }
  $('seek').value = t;
  text('clock', t.toFixed(2) + ' / ' + end.toFixed(2) + ' s');
  indicate('stages', s.stage);
  const play = running ? '暂停' : preview ? '从头播放' : t >= end ? '重播' : '播放';
  if ($('play').dataset.action !== play) {
    $('play').dataset.action = play;
    $('play').innerHTML =
      '<svg viewBox="0 0 24 24" style="fill:currentColor;stroke:none"><path d="' +
      (running ? 'M5 4h5v16H5zm9 0h5v16h-5z' : 'M6 3l15 9-15 9z') +
      '"/></svg>' +
      play;
  }
}
function seek(value) {
  if (!ready) return;
  running = preview = false;
  t = value >= end - 0.0005 ? end : Math.min(end, Math.max(0, value));
  redraw();
}
$('seek').oninput = (e) => {
  if (mode === 'gap' && !probe) camera('work');
  seek(Number(e.target.value));
};
$('rewind').onclick = () => {
  camera('overview');
  seek(0);
};
$('play').onclick = () => {
  if (!ready) return;
  if (preview || t >= end) {
    t = 0;
    camera('overview');
  } else if (mode === 'gap' && !probe) camera('work');
  preview = false;
  running = !running;
  if (running) last = performance.now();
  redraw();
};
function tick(now) {
  if (running) {
    t = Math.min(end, t + Math.min(0.25, Math.max(0, (now - last) / 1000)) * Number($('speed').value));
    last = now;
    if (t >= end) running = false;
    redraw();
  }
  requestAnimationFrame(tick);
}
document.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && e.target === document.body && !$('risksheet').open) {
    e.preventDefault();
    $('play').click();
  }
});

function reviewSheet() {
  const append = (tag, content) => {
    const node = document.createElement(tag);
    node.textContent = content;
    $('review').append(node);
    return node;
  };
  append('p', '零件尺寸、质量、摩擦与驱动参数均暂用。整机以补水后的质量上界受载。供水与仪器采用模拟信号。');
  const inspect = append('button', '查看 500 mL 瓶的 B 处间隙');
  inspect.className = 'primary';
  inspect.onclick = () => {
    $('risksheet').close();
    probe = false;
    display = 'solo';
    id = 'gl500';
    preview = false;
    mode = 'gap';
    openJob();
  };
  for (const r of reviews.review) {
    const title = append('h3', r.id + '　' + r.type + ' · ' + r.name);
    title.classList.toggle('alarm', r.type === '冲突');
    append('p', r.detail);
    if (r.source) append('a', '查看依据').href = '../../../library/' + r.source;
  }
  append('h3', '独立台架 · 夹颈与承托');
  append('p', '台架采用补水前质量，单独检验提离、横移与释放。整程工单另行统计。');
  const table = append('table', '');
  const verdict = (result) => (result.passed ? '<td>通过</td>' : '<td class="alarm">未通过</td>');
  table.innerHTML =
    '<thead><tr><th>瓶型</th><th>μ</th><th>步长 / ms</th><th>v1 夹颈</th><th>v2 承托</th></tr></thead><tbody>' +
    grip.cases
      .map((r) => {
        const old = oldGrip.cases.find((c) => c.id === r.id && c.mu === r.mu && c.dt === r.dt);
        return (
          '<tr><td>' +
          capacity(r.id) +
          '</td><td>' +
          r.mu +
          '</td><td>' +
          r.dt * 1000 +
          '</td>' +
          verdict(old) +
          verdict(r) +
          '</tr>'
        );
      })
      .join('') +
    '</tbody>';
}
reviewSheet();
$('risks').onclick = () => {
  running = false;
  redraw();
  $('risksheet').showModal();
  $('risksheet').scrollTop = 0;
};
$('close').onclick = () => $('risksheet').close();
new ResizeObserver(() => {
  view.resize();
  if (ready) peerView?.resize();
}).observe($('panes'));
openJob();
requestAnimationFrame(tick);

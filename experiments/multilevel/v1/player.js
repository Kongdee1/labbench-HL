import {
  plan,
  cursor,
  defaults,
  phases,
  bottles,
  inventory,
  spec,
  rack,
  tray,
  Y,
  liquidHeight,
} from './engine.js';
import reviews from '../../../library/review-v1.json' with { type: 'json' };
import { createView } from './model.js';
const $ = (id) => document.getElementById(id);
const canvas = document.querySelector('canvas'),
  cfg = { ...defaults };
let view;
try {
  view = createView(canvas);
} catch (e) {
  $('runstate').textContent = '三维视图初始化失败，请使用支持 WebGL 2 的浏览器。' + e.message;
  throw e;
}
let route,
  clock,
  state,
  playing = false,
  labels = true,
  last = 0;
function button(parent, title, fn) {
  const b = document.createElement('button');
  b.innerHTML = title;
  b.onclick = fn;
  $(parent).append(b);
  return b;
}
function set(b, v) {
  b.classList.toggle('on', v);
  b.setAttribute('aria-pressed', String(v));
}
function selectView(mode) {
  view.mode = mode;
  document.querySelectorAll('[data-view]').forEach((b) => set(b, b.dataset.view === mode));
  if (state) view.render(state, cfg.id, true);
}
view.controls.addEventListener('start', () => selectView('free'));
view.controls.addEventListener('change', () => {
  if (view.mode === 'free' && state) view.render(state, cfg.id);
});
document.querySelectorAll('[data-view]').forEach((b) => (b.onclick = () => selectView(b.dataset.view)));
$('tags').onclick = () => {
  labels = !labels;
  set($('tags'), labels);
  view.labels(labels);
  paint();
};
set($('tags'), true);
bottles.forEach((id) => {
  const b = spec(id);
  button('bottles', b.capacityML + ' mL<small>高 ' + b.height + ' mm</small>', () => reset({ id }));
});
for (const id of ['from', 'to']) {
  for (let n = 1; n <= rack.levels; n++) $(id).add(new Option(n + ' 层', n));
  $(id).value = cfg[id];
  $(id).onchange = () => reset({ [id]: Number($(id).value) });
}
$('volume').oninput = () => reset({ volume: Number($('volume').value) });
document
  .querySelectorAll('[data-fault]')
  .forEach((b) => (b.onclick = () => reset({ fault: b.dataset.fault })));
phases.forEach((label, i) =>
  button('steps', i + 1 + '　' + label, () => {
    let t = route.marks[i];
    if (i === 3) t = route.steps.find((e) => e.aspirate)?.t + 0.82;
    if (!Number.isFinite(t)) t = route.marks[i];
    if (i === 4) t = route.steps.find((e) => e.pour).t + 0.74;
    if (i === 2 || i === 5) t = route.steps.find((e) => e.phase === i && e.name.startsWith('H')).t;
    seek(t);
    selectView('follow');
  }),
);
function play(value) {
  playing = value;
  last = performance.now();
  $('play').textContent = playing
    ? '暂停'
    : clock?.fault
      ? '已停机'
      : clock?.time === route?.duration
        ? '重播'
        : '播放';
  $('play').disabled = !!clock?.fault;
}
function reset(patch = {}) {
  Object.assign(cfg, patch);
  route = plan(cfg);
  clock = cursor(route);
  $('value').textContent = cfg.volume + ' µL';
  $('timeline').max = route.duration;
  Array.from($('bottles').children).forEach((el, i) => set(el, cfg.id === bottles[i]));
  document.querySelectorAll('[data-fault]').forEach((b) => set(b, cfg.fault === b.dataset.fault));
  $('action').textContent = {
    none: 'A 核验 → B 取液 → C 复核。二层、四层分别交接。',
    jam: 'L1 在二层送出时受阻。复核退路后可模拟撤回重试。',
    spill: '瓶子在 B 站侧倒。模拟泄漏并封锁后续动作。',
  }[cfg.fault];
  $('jump').textContent = route.halt ? '直达异常' : '查看交接';
  seek(0);
  selectView('overview');
}
function paint(snap = false) {
  const s = (state = clock.seek(clock.time)),
    fault = clock.fault;
  view.render(s, cfg.id, snap);
  $('timeline').value = s.time;
  $('time').textContent = s.time.toFixed(1) + ' / ' + route.duration.toFixed(1) + ' s';
  $('runstate').innerHTML = '<span>' + phases[s.phase] + '</span>' + (fault ? '联锁停止' : s.name);
  $('status').textContent = fault
    ? '联锁停止'
    : s.time === route.duration
      ? '已入库'
      : playing
        ? '运行中'
        : '已暂停';
  $('owner').textContent = s.owner;
  $('height').textContent = s.angle ? '侧倒' : spec(cfg.id).height;
  $('depth').textContent = s.angle ? '—' : liquidHeight(cfg.id, s.source).toFixed(1);
  $('tip').textContent = s.tip.toFixed(1);
  $('source').textContent = (s.source / 1000).toFixed(3);
  $('tool').textContent = s.tool.toFixed(1);
  $('dest').textContent = s.dest.toFixed(1);
  $('spill').textContent = (s.spill / 1000).toFixed(2);
  $('cars').innerHTML = [0, 1, 2]
    .map((i) => {
      const floor = 1 + (s['y' + i] - tray.foot - Y(1)) / rack.pitch;
      return (
        '<strong>L' +
        (i + 1) +
        '　' +
        (Math.abs(floor - Math.round(floor)) < 0.05 ? Math.round(floor) : floor.toFixed(1)) +
        ' F</strong>'
      );
    })
    .join('');
  Array.from($('steps').children).forEach((b, i) => {
    set(b, i === s.phase);
    b.disabled = route.marks[i] === undefined || route.marks[i] > clock.limit;
  });
  $('alert').hidden = !fault;
  if (fault) {
    const jam = fault === 'jam';
    $('issue').textContent = jam ? '二层 · L1 伸叉受阻' : '五层 · 倾倒与泄漏';
    $('effect').textContent = jam
      ? '保持托盘支撑，L2 等待。模拟确认障碍已清除，再沿原路撤回重试。'
      : '已停供、冻结 B 站和共享通道。洒出量为假设值。禁止续跑，只能新建场景。';
    $('clear').textContent = jam ? '模拟清障并撤回重试' : '重置为正常场景';
  }
}
function seek(t) {
  clock.seek(t);
  play(false);
  paint(true);
}
$('clear').onclick = () => {
  if (clock.release()) {
    play(true);
    paint();
  } else reset({ fault: 'none' });
};
$('jump').onclick = () => {
  const t = route.halt?.time ?? route.steps.find((e) => e.name.startsWith('H12')).t;
  seek(t);
  selectView(route.halt?.type === 'spill' ? 'pump' : 'bridge');
};
$('reset').onclick = () => reset();
$('run').onclick = () => {
  reset();
  selectView('follow');
  play(true);
};
$('play').onclick = () => {
  if (clock.time === route.duration) reset();
  play(!playing);
  paint();
};
$('timeline').oninput = () => seek(Number($('timeline').value));
function tick(now) {
  if (playing) {
    const dt = Math.min(0.17, Math.max(0, (now - last) / 1000));
    last = now;
    clock.seek(clock.time + dt * parseFloat($('speed').value));
    if (clock.time >= clock.limit) play(false);
    paint();
  }
  requestAnimationFrame(tick);
}
function show(html) {
  play(false);
  paint();
  $('content').innerHTML = html;
  $('details').showModal();
  $('details').scrollTop = 0;
}
$('library').onclick = () =>
  show(
    '<h2>器材库 v1 · 全部暂用</h2><p>尺寸单位为 mm。目录规格、历史简化和概念机构均未定型。</p>' +
      reviews
        .map((r) => '<h3>' + r.type + ' · ' + r.ids.join(' / ') + '</h3><p>' + r.note + '</p>')
        .join('') +
      '<h3>档案与原始依据</h3>' +
      Object.entries(inventory)
        .map(
          ([k, v]) =>
            '<details><summary>' +
            k +
            '　' +
            v.name +
            '</summary><p>' +
            v.origin +
            ' · ' +
            v.basis +
            '</p><pre>' +
            JSON.stringify(v.spec, null, 2) +
            '</pre>' +
            (v.url ? '<a href="' + v.url + '" target="_blank" rel="noopener">厂商资料</a>' : '') +
            '</details>',
        )
        .join(''),
  );
$('history').onclick = () => {
  const rows = route.steps
    .filter((e) => e.t + e.dt <= clock.time)
    .map((e) => ({
      seconds: +(e.t + e.dt).toFixed(3),
      action: e.name,
      owner: e.end.owner,
      source: e.end.source,
      tool: e.end.tool,
      received: e.end.dest,
      spill: e.end.spill,
    }));
  show(
    '<h2>截至当前帧的动作</h2><p>仅含本次时间轴已完成的动作。回拖会截短此表。</p><button id="save">导出 JSON</button><div id="log">' +
      rows.map((r) => r.seconds + ' s　' + r.action + '　/　' + r.owner).join('<br>') +
      '</div>',
  );
  $('save').onclick = () => {
    const a = document.createElement('a');
    const data = {
      snapshot: {
        time: state.time,
        owner: state.owner,
        x: state.x,
        y: state.y,
        z: state.z,
        source: state.source,
        spill: state.spill,
        tool: state.tool,
        received: state.dest,
      },
      version: 'grid-v1',
      config: cfg,
      units: 'mm, s, µL',
      time: clock.time,
      interlock: clock.fault,
      cleared: clock.cleared,
      rows,
    };
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    a.download = 'grid-v1-' + cfg.id + '-' + cfg.fault + '.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
};
new ResizeObserver(() => {
  view.resize();
  paint(true);
}).observe(canvas);
reset();
requestAnimationFrame(tick);

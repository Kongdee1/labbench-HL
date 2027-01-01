'use strict';
const el = (id) => document.getElementById(id);
const $all = (q) => [...document.querySelectorAll(q)];
const sections = $all('article > details');
const narrow = matchMedia('(max-width:960px)');
function menu(open) {
  document.body.classList.toggle('hide', !open);
  el('menu').setAttribute('aria-expanded', String(open));
}
menu(!narrow.matches);
el('menu').onclick = () => menu(document.body.classList.contains('hide'));
narrow.onchange = () => menu(!narrow.matches);
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') menu(false);
});
function jump(id) {
  el(id).open = true;
  if (narrow.matches) menu(false);
  el(id).scrollIntoView();
}
$all('nav a').forEach((a) => (a.onclick = () => jump(a.hash.slice(1))));
function mark() {
  const id = (
    sections.filter((t) => t.getBoundingClientRect().top < innerHeight * 0.37).at(-1) || sections[0]
  ).id;
  $all('nav a').forEach((a) =>
    a.hash === '#' + id ? a.setAttribute('aria-current', 'location') : a.removeAttribute('aria-current'),
  );
  el('expand').textContent = sections.some((s) => s.open) ? '收起全部' : '展开全部';
}
sections.forEach((d) => (d.ontoggle = mark));
window.onscroll = mark;
el('expand').onclick = () => {
  const open = !sections.some((s) => s.open);
  sections.forEach((s) => (s.open = open));
  if (narrow.matches) menu(false);
};
mark();
import { makeView } from './scene.mjs';
async function unpack(key) {
  const bytes = Uint8Array.from(atob(ROOM[key]), (c) => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
}
function add(parent, tag, text) {
  const child = document.createElement(tag);
  child.textContent = text;
  parent.appendChild(child);
  return child;
}
function line(id, values) {
  const row = add(el(id), 'tr', '');
  return values.map((x) => add(row, 'td', x));
}
function choose(id, values) {
  el(id).replaceChildren();
  for (const [k, label] of Object.entries(values)) el(id).add(new Option(label, k));
}
const put = (id, text) => (el(id).textContent = text);
const fmt = (x, n = 2) => x.toFixed(n);
const cases = {
  normal: '常规往返',
  wait: '延迟完成',
  restart: '读数进程重启',
  shift: '到站前移位',
  displaced: '重启后移位',
  identity: '错件',
  occluded: '遮挡',
  timeout: '未获放行',
  missing_tip: '枪头缺货',
  full: '废弃位已满',
};
const reasons = {
  localization: '定位失效，保留原件',
  identity: '实物码不符',
  unreadable: '连续六次未能解码',
  timeout: '未获取件许可',
  out_of_stock: '缺少新枪头',
  waste_full: '无可用废弃位',
};
const labels = {
  NAV01: '跨站行驶',
  NAV02: '视觉对准与停靠',
  NAV03: '收臂检查',
  NAV04: '解除停靠',
  ID01: '核对站码',
  ID02: '解码空件',
  ID03: '检查目标座',
  PICK01: '双侧夹持',
  PICK02: '抬升确认',
  PICK03: '带件横移',
  PICK04: '减速落座',
  PICK05: '张爪撤回',
  PICK06: '复核支撑',
  DEV01: '设备接收',
  DEV02: '查询完成',
  DEV03: '核对取件许可',
  LOG01: '归还原位',
  LOG02: '保存读数',
  LOG03: '核对记录',
  LOG04: '工单完成',
  ERR01: '保护停机',
  PLAN01: '接单',
  PLAN02: '预留',
};
const tags = { station: '站码', sample: '物件码', empty: '空位' };
const views = {
  all: '全室 · 拖动旋转',
  arm: '夹爪近景',
  eye: '腕部向下',
  front: '车载视角',
  follow: '移动台跟随',
};
let viewer,
  current,
  t = 0,
  stopAt = Infinity,
  playing = false,
  dirty = true,
  loading = 0,
  previous,
  worldView = 'all';
function setView(key) {
  worldView = key;
  viewer.setView(key);
  put('view', views[key]);
  dirty = true;
  for (const b of $all('#views button')) b.setAttribute('aria-pressed', String(b.dataset.view === key));
}
function play(on) {
  playing = on;
  put('play', on ? '暂停' : '播放');
}
function seek(at, view) {
  play(false);
  t = at;
  stopAt = Infinity;
  if (view) setView(view);
  dirty = true;
}
function camera() {
  const i = +el('capture').value,
    obs = current.images[i];
  el('rgb').src = 'data:image/png;base64,' + obs.png;
  put('value', obs.read?.[0] ?? (obs.kind === 'empty' ? '空位检查' : '未能解码'));
  put(
    'pose',
    fmt(obs.t) +
      ' 秒　·　' +
      (obs.read
        ? '相对镜头中心偏移 X ' + fmt(obs.read[1] * 1000) + ' mm，Y ' + fmt(obs.read[2] * 1000) + ' mm。'
        : obs.kind === 'empty'
          ? '检查中心区域的座位颜色。'
          : '没有足够的可读像素。'),
  );
}
function tools() {
  const tr = current.trace;
  el('toolRows').replaceChildren();
  for (let i = 0; i < 2; i++) {
    const v = current.volumes[i];
    let cells = line('toolRows', [
      i ? '02　直接置换头' : '01　空气置换头',
      '—',
      v ? v.target + ' µL' : '—',
      v ? fmt(v.error_ul, 3) + ' µL' : '—',
      '—',
      '—',
    ]);
    for (let [key, n] of [
      ['mount', 1],
      ['eject', 4],
      ['park', 5],
    ]) {
      const e = tr.filter((x) => x.event === key)[i];
      if (e) {
        cells[n].textContent = '';
        add(cells[n], 'button', fmt(e.t) + ' 秒').onclick = () => {
          seek(e.t, 'arm');
          jump('room');
        };
      }
    }
  }
  const states = { fresh: '新', spent: '已用', absent: '缺货', mounted: '已安装' };
  put(
    'inventory',
    '终态　·　孔 1 ' +
      states[current.holes[0]] +
      '，孔 2 ' +
      states[current.holes[1]] +
      '　 /　 废弃位占用 ' +
      current.bin.length +
      ' / 2',
  );
}
async function change(key) {
  const id = ++loading;
  play(false);
  const data = await unpack(key);
  if (id !== loading) return;
  current = data.record;
  viewer.load(data);
  el('seek').max = current.seconds;
  const marks = el('marks');
  marks.replaceChildren();
  const next = add(marks, 'button', '运行至下一站');
  next.id = 'nextDock';
  next.onclick = () => {
    const dest = current.trace.find((e) => e.event === 'dock' && e.t > t + 0.001);
    if (dest) {
      stopAt = dest.t;
      setView('follow');
      play(true);
    }
  };

  const btn = (name, at, v) => (add(marks, 'button', name).onclick = () => seek(at, v));
  let j = 0;
  for (const e of current.trace) {
    if (e.event === 'dock') btn(['库存', '工作台', '读数台', '返库'][j++], e.t, 'follow');
    if (e.event === 'mount') btn('装头 ' + (e.head + 1), e.t, 'arm');
    if (e.event === 'eject') btn('退头 ' + (Number(e.tip.slice(-1)) + 1), e.t, 'arm');
    if (e.event === 'restart') btn('重启', e.t, 'arm');
  }
  btn(current.closed ? '结单' : '停机', current.seconds, 'follow');
  choose(
    'capture',
    Object.fromEntries(current.images.map((x, i) => [i, fmt(x.t) + ' s　' + tags[x.kind]])),
  );
  el('capture').value = String(
    Math.max(
      0,
      current.images.findIndex((x) => x.kind === 'sample'),
    ),
  );
  camera();
  tools();
  put(
    'out',
    '终态　·　' +
      (current.closed ? '已归还并结单' : reasons[current.reason]) +
      '　 /　 完成 ' +
      current.moves.length +
      ' 次抓放　 /　 ' +
      current.item +
      '　·　' +
      current.holder,
  );
  seek(current.images.find((x) => x.kind === 'sample')?.t ?? 0, 'all');
}
function paint() {
  viewer.render(t);
  el('nextDock').disabled = !current.trace.some((e) => e.event === 'dock' && e.t > t + 0.001);
  el('seek').value = t;
  put('time', fmt(t, 1) + ' / ' + fmt(current.seconds, 1) + ' s');
  const e = current.trace.findLast((e) => e.t <= t && e.event !== 'reply');
  let note = e
    ? labels[e.code] ||
      {
        restart: '设备重启，重新识别',
        reconcile: '查原动作，未重复启动',
        mount: '枪头接触锁定',
        volume: '数字体积交付',
        eject: '退头，确认落位',
        park: '工具归架',
        grip: '确认夹持',
        dock: '对准站口',
        hold: reasons[current.reason],
      }[e.event]
    : '初始化';
  if (e?.event === 'volume') note += ' · ' + e.ul + ' µL';
  put('caption', note || '动作复核');
  const last = current.images.findLast((x) => x.t <= t);
  el('live').hidden = !last || worldView === 'eye';
  if (last && el('scan').dataset.sha !== last.sha) {
    el('scan').src = 'data:image/png;base64,' + last.png;
    el('scan').dataset.sha = last.sha;
  }
  if (last) put('read', fmt(last.t, 1) + 's · ' + (last.read?.[0] || tags[last.kind]));
}
function animate(now) {
  if (current && playing) {
    t = Math.min(
      stopAt,
      current.seconds,
      t + Math.min(0.1, (now - previous) * 0.001) * Number(el('rate').value),
    );
    if (t >= current.seconds || t >= stopAt) {
      stopAt = Infinity;
      play(false);
    }
    dirty = true;
  }
  previous = now;
  if (current && dirty) {
    dirty = false;
    paint();
  }
  requestAnimationFrame(animate);
}
const groups = {
  regular2: '原常规 · 两路',
  regular3: '原常规 · 三路',
  regular4: '原常规 · 四路',
  mixed4: '原挑战混排',
  clean: '新样本 · 常规',
  after_seat: '落座后断联',
  after_start: '启动后断联',
  after_complete: '读数返回时断联',
  before_permit: '放行前断联',
  post_lost: '后单先入账',
  stale: '旧持有者重放',
  blackout: '启动后持续失联',
  wrong_seat: '座位错件',
  wrong_run: '完成回执串单',
  wrong_file: '原始文件串单',
  wrong_values: '八区数值串单',
  wrong_permit: '取件许可串单',
  wrong_ack: '入账回执串单',
};
async function queue() {
  const all = await unpack('queue');
  choose('load', groups);
  el('load').value = 'wrong_values';
  const update = () => {
    const b = all[Number(el('batch').value) - 1];
    const end = Math.max(
      ...b.rows.map((r) => r.until || r.local_ticks),
      ...b.rows.map((r) => r.ready || 0),
    );
    el('gantt').replaceChildren();
    el('lineRows').replaceChildren();
    const outcomes = (r) =>
      r.closed ? '已结单' : r.stop === 'blocked' ? '排队受阻' : r.returned ? '待核账' : '停机';
    for (const r of b.rows) {
      const lineEl = add(el('gantt'), 'div', '');
      lineEl.className = 'lane';
      add(lineEl, 'span', r.item);
      const track = add(lineEl, 'b', '');
      function bar(type, a, c) {
        if (c <= a) return;
        const node = add(track, 'i', '');
        node.className = type;
        node.style.left = (100 * a) / end + '%';
        node.style.width = (100 * (c - a)) / end + '%';
        node.title = a + ' – ' + c;
      }
      bar('prep', 0, r.ready ?? r.local_ticks);
      if (r.ready !== null) {
        bar('wait', r.ready, r.grant ?? r.until);
        if (r.grant !== null) bar(r.returned ? 'use' : 'hold', r.grant, r.until);
      }
      add(lineEl, 'em', outcomes(r));
      line('lineRows', [r.item, r.order, r.ready ?? '—', r.grant ?? '—', r.starts, r.stop || '已结单']);
    }
    const done = b.rows.filter((r) => r.closed).length;
    const stats =
      done === b.width
        ? '顺序 ' + b.serial + ' 拍，并发 ' + b.makespan + ' 拍。'
        : '本批有未结单工单，不能按完整吞吐量比较。';
    put('verdict', groups[el('load').value] + '　 /　 结单 ' + done + ' / ' + b.width + '　 /　 ' + stats);
    put(
      'explain',
      b.rows.some((r) => r.stop === 'blocked')
        ? '设备仍被前单占用。没有得到明确交接证据，后单禁止启动。'
        : b.scene === 'wrong_ack'
          ? '第二单已归还，接收端的确认属于另一单，保留待发记录。'
          : b.scene === 'post_lost'
            ? '后单先结单。第二单按原键查回入账凭证，没有再次测量。'
            : '时间线以实际仿真检查时钟为准。设备独占期从进入读数区前持续至归还核对。',
    );
  };
  el('load').onchange = () => {
    const matches = all.filter(
      (b) => (b.group === 'fresh' ? b.scene : b.group + b.width) === el('load').value,
    );
    choose('batch', Object.fromEntries(matches.map((b) => [b.batch, '# ' + b.batch])));
    update();
  };
  el('batch').onchange = update;
  el('load').onchange();
}
async function main() {
  const scores = ROOM.report.volume;
  put(
    'learn',
    '从 28 组参数中按开发结果选出一组。新样本上有 ' + scores.worse + ' 单误差变大，保留原 C3 基线。',
  );
  for (const [name, v] of [
    ['C3 原参数', scores.c3],
    ['MO2 候选', scores.selected],
  ])
    line('error', [
      name,
      v.total - v.failed + ' / ' + v.total,
      fmt(v.mae, 3),
      fmt(v.p95, 3),
      fmt(v.maximum, 3),
    ]);
  await queue();
  viewer = makeView(el('screen'));
  viewer.control.addEventListener('change', () => {
    dirty = true;
  });
  new ResizeObserver(() => {
    dirty = true;
  }).observe(el('screen'));
  choose('scenario', cases);
  el('scenario').onchange = (e) => change(e.target.value);
  el('play').onclick = () => {
    if (t >= current.seconds) t = 0;
    stopAt = Infinity;
    play(!playing);
  };
  el('seek').oninput = (e) => seek(+e.target.value);
  el('reset').onclick = () => seek(0, 'all');
  el('capture').onchange = camera;
  el('locate').onclick = () => {
    seek(current.images[+el('capture').value].t, 'arm');
    jump('room');
  };
  for (const b of $all('#views button')) b.onclick = () => setView(b.dataset.view);
  await change('normal');
  requestAnimationFrame(animate);
  if (sections.some((d) => '#' + d.id === location.hash)) jump(location.hash.slice(1));
}
main().catch((e) => {
  put('time', '无法启动三维视图，请检查 WebGL 2 与本地资源。');
  console.error(e);
});

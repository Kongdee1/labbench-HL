import { room } from './scene.mjs';
const el = (id) => document.getElementById(id),
  all = (q) => [...document.querySelectorAll(q)];
const set = (id, text) => (el(id).textContent = text);
function option(id, entries) {
  const select = el(id);
  select.replaceChildren();
  for (const [v, label] of entries) select.add(new Option(label, v));
}
function add(parent, tag, txt = '') {
  const e = document.createElement(tag);
  e.textContent = txt;
  parent.append(e);
  return e;
}
function row(id, values) {
  const tr = add(el(id), 'tr');
  for (const v of values) add(tr, 'td', v);
}
async function unpack(blob) {
  const bytes = Uint8Array.from(atob(blob), (c) => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
}
const sections = all('article>details'),
  narrow = matchMedia('(max-width:960px)');
function menu(open) {
  document.body.classList.toggle('hide', !open);
  el('menu').setAttribute('aria-expanded', String(open));
}
menu(!narrow.matches);
narrow.onchange = () => menu(!narrow.matches);
el('menu').onclick = () => menu(document.body.classList.contains('hide'));
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') menu(false);
});
function mark() {
  const active =
    sections.filter((s) => s.getBoundingClientRect().top < innerHeight * 0.33).at(-1) || sections[0];
  for (const a of all('nav a'))
    a.hash === '#' + active.id
      ? a.setAttribute('aria-current', 'location')
      : a.removeAttribute('aria-current');
  set('expand', sections.some((s) => s.open) ? '收起全部' : '展开全部');
}
function jump(hash) {
  const section = sections.find((d) => '#' + d.id === hash);
  if (!section) return;
  section.open = true;
  if (narrow.matches) menu(false);
  section.scrollIntoView();
}
for (const a of all('nav a')) a.onclick = () => jump(a.hash);
el('expand').onclick = () => {
  const show = !sections.some((s) => s.open);
  for (const d of sections) d.open = show;
  if (narrow.matches) menu(false);
};
for (const d of sections) d.ontoggle = mark;
addEventListener('scroll', mark);
addEventListener('hashchange', () => jump(location.hash));
mark();
const { dt, samples, survey, report, outcomes } = window.MO4;
const names = {
  normal: '常规整盒交接',
  restart: '启动后重启',
  evac: '故障车撤离',
  combined: '撤离与主位失联',
  no_reset: '缺少复位许可',
  no_clear: '撤离后未确认清场',
  wrong_box: '盒号与清单不符',
  lost_ack: '接收确认丢失',
  opposing: '对向交会',
  shared: '同站排队',
  rounds: '交错往返',
  pause: '途中停车',
  blocked: '持续阻塞',
  clean: '四单共用主位',
  blackout_b: '主备均失联',
  wrong_ack: '错单回执',
  restart_b: '备用位重启',
};
const verbs = {
  reach: '开始抓放',
  grip: '双指夹持',
  lift: '提起',
  land: '落座接触',
  stow: '收臂',
  settled: '放置稳定',
  depart: '出发',
  dock: '停靠',
  park: '回到停车位',
  withdraw: '限速撤离',
  grant: '占用读数位',
  seated: '确认上机',
  fixture: '载入空件',
  start: '请求启动',
  permit: '查询放行',
  complete: '等待读数',
  released: '获准取回',
  returned: '归还并释放占用',
  closed: '工单结单',
  blocked: '未入场',
  isolate: '在位隔离',
  lookup: '查询原运行号',
  blackout: '持续失联',
  restart: '重连服务',
  rejected: '拒绝入账',
  deferred: '等待补收回执',
  scan: '腕部读码',
  offered: '新盒落座待交',
  fault: '故障制动',
  reset: '获准复位',
  retired: '回库停用',
  clear: '清场确认',
  takeover: '后车出发接管',
  accepted: '确认同一盒',
  received: '新盒已收妥',
  inhibit: '交接拦截',
  waiting: '等待清场',
  hold: '持续阻塞停车',
  resume: '恢复行驶',
  pause: '停线等待',
  trip: '触发联锁',
};
const alerts = new Set(['blocked', 'fault', 'isolate', 'blackout', 'rejected', 'inhibit', 'trip', 'hold']);
const station = ['S101', 'W202', '主位 A', '备用 B'];
const car = (i) => (i == null ? '系统' : 'M0' + (i + 1));
const loc = (s) =>
  ({ pad0: '库存口', pad1: '交接口', pad2: '主位 A', pad3: '备用 B', spent: '旧盒口' })[s] ||
  (s?.startsWith('side') ? '副座' : '主座');
const two = (n) => n.toFixed(2);
const time = (t) => two(dt * t) + ' s';
const local = location.protocol === 'http:' && location.hostname === '127.0.0.1';
const textFor = (e) => {
  if (['depart', 'dock'].includes(e.event)) return e.slot === -1 ? '返回车位' : station[e.slot];
  if (e.event === 'reach') return loc(e.src) + ' → ' + loc(e.to);
  if (e.event === 'grip') return two(e.force) + ' N';
  if (e.event === 'settled') return loc(e.to) + ' · ' + e.mm.toFixed(4) + ' mm';
  if (e.event === 'inhibit') return names[e.reason];
  if (e.event === 'scan') return e.code || '不可读';
  if (e.code) return e.code;
  if (e.slot) return '读数位 ' + e.slot + (e.reason ? ' · ' + e.reason : '');
  return e.reason || '';
};
const state = {
  depart: '行驶',
  dock: '已停靠',
  park: '在库',
  withdraw: '撤离中',
  reach: '伸臂',
  grip: '夹持',
  lift: '搬运',
  land: '落座',
  settled: '抬腕',
  stow: '已收臂',
  fault: '故障制动',
  retired: '回库停用',
  isolate: '隔离',
  waiting: '待交接',
  inhibit: '交接锁定',
  pause: '暂停',
  hold: '停车',
  resume: '行驶',
  seated: '等待读数',
  takeover: '接管',
  scan: '读码',
};
const device = {
  grant: '预约',
  seated: '已落座',
  start: '启动',
  blackout: '失联',
  restart: '重启',
  lookup: '查询',
  complete: '读数中',
  released: '取回中',
  returned: '空闲',
  isolate: '隔离',
};
let clock = 0,
  playing = false,
  speed = 6,
  current = null,
  index = 0,
  mode = 'all',
  latest = 0,
  viewer,
  frame,
  readers,
  logEntries = [],
  tickIndex = -1,
  uid = 0;
const firstTriple = (frames) => frames.find(([t, q]) => [3, 10, 17].every((k) => q[k] > 0.32));
function stop() {
  playing = false;
  set('play', '播放');
}
function seek(t, chosen) {
  stop();
  clock = Math.max(0, Math.min(t, current.trial.steps));
  update(true, chosen);
}
function changeView(key) {
  mode = key;
  for (const b of all('#views button')) b.setAttribute('aria-pressed', String(b.dataset.eye === mode));
  viewer.switchView(key, index);
}
function gotoEvent(e) {
  if (e.cart != null) {
    index = e.cart;
    el('cart').value = String(index);
  }
  seek(e.t, e);
  if (narrow.matches) menu(false);
  el('room').open = true;
  el('room').scrollIntoView({ block: 'start' });
  changeView(mode);
}
function eventList() {
  const scope = el('scope').value;
  const div = el('log');
  div.replaceChildren();
  logEntries = [];
  for (const e of current.trial.events) {
    if (scope === 'box' && (!(e.load <= 1) || e.load == null || current.trial.kind !== 'room')) continue;
    if (scope === 'device' && typeof e.slot !== 'string') continue;
    if (scope.length === 1 && Number(scope) !== e.cart) continue;
    const b = add(div, 'button');
    for (const s of [time(e.t), car(e.cart), verbs[e.event] || e.event, textFor(e)]) add(b, 'span', s);
    b.onclick = () => gotoEvent(e);
    b.classList.toggle('bad', alerts.has(e.event));
    logEntries.push([e.t, b, e]);
  }
  if (!logEntries.length) add(div, 'small', '这组没有对应类型的事件。');
  tickIndex = -1;
}
function refreshLog(t, chosen) {
  let active = chosen ? logEntries.findIndex(([, , e]) => e === chosen) : -1;
  if (active < 0) active = logEntries.findLastIndex(([s]) => s <= t);
  if (active === tickIndex) return;
  logEntries[tickIndex]?.[1].classList.remove('current');
  tickIndex = active;
  if (active < 0) return;
  const b = logEntries[active][1],
    box = el('log');
  b.classList.add('current');
  if (!box.matches(':hover')) box.scrollTop = b.offsetTop - box.offsetTop - box.clientHeight / 2;
}
function jobs(r) {
  el('jobs').replaceChildren();
  for (const j of r.rows || []) {
    const values = [
      j.order.slice(0, 8) + ' / ' + j.item,
      j.cart == null ? '未派车' : car(j.cart),
      j.slot || '—',
      j.prior_closed ? '结单' : j.prior_stop,
      j.closed
        ? '结单'
        : { blocked: '未入场', acceptance: '启动未确认', ack_key: '回执错单' }[j.stop] || j.stop,
      j.starts,
      j.run?.slice(0, 11) || '—',
      j.receipt?.slice(8, 18) || '—',
    ];
    row('jobs', values);
    const cells = el('jobs').lastChild.children;
    cells[0].title = j.order;
    cells[6].title = j.run || '';
    cells[7].title = j.receipt || '无回执';
    if (!j.closed) cells[4].classList.add('bad');
  }
  el('jobs').closest('.scroll').hidden = !r.rows;
  set(
    'summary',
    r.rows
      ? '本次结单 ' +
          r.closed +
          ' / ' +
          r.rows.length +
          '。表中列出终态，完整工单号、运行号和回执可在逐单记录中核对。'
      : '本组复用 MO3 运输路线，使用空件测试读数位，不产生 H3 结单。',
  );
}
function photos(r, imgs) {
  const scans = r.events.filter((e) => e.event === 'scan');
  const div = el('photos');
  div.replaceChildren();
  set(
    'scandesc',
    scans.length
      ? '下方是本次实际送入读码程序的腕部 RGB 原帧。点图回到扫码时刻。黄色区域是仿真编码，编号 01 为新盒，02 为旧盒。'
      : '这组没有整盒交接。选择整室联调场景可查看交接时的原始图像。',
  );
  scans.forEach((e, n) => {
    const b = add(div, 'button'),
      img = add(b, 'img');
    img.alt = car(e.cart) + ' 腕部相机读取 ' + e.code;
    img.src = 'data:image/png;base64,' + imgs[n][1];
    add(b, 'span', time(e.t) + '　' + car(e.cart) + '  /  ' + e.code);
    b.onclick = () => {
      gotoEvent(e);
      changeView('tool');
    };
  });
  const held = r.events.find((e) => e.event === 'inhibit');
  set(
    'kit',
    scans.length
      ? held
        ? '拦截原因是' + names[held.reason] + '。新盒仍在 W202，后续工单没有启动。'
        : '新盒经 M01 送到 W202，M02 复核同一盒号后取回。旧盒单独留在回收口。'
      : '',
  );
}
function bookmarks(r) {
  const bar = el('jumpbar');
  bar.replaceChildren();
  function go(label, t, e) {
    const b = add(bar, 'button', label);
    b.onclick = () => seek(t, e);
  }
  go('从头看', 0);
  const triple = firstTriple(current.frames);
  if (triple) go('三臂展开', triple[0]);
  const milestones =
    r.kind === 'fleet'
      ? ['pause', 'hold', 'resume', 'lift', 'released']
      : ['restart', 'blackout', 'fault', 'withdraw', 'clear', 'takeover', 'received', 'inhibit', 'rejected'];
  for (const k of milestones) {
    const e = r.events.find((e) => e.event === k);
    if (e) go(verbs[k], e.t, e);
  }
  const spare = r.events.find((e) => e.slot === 'B' && e.event === 'start');
  if (spare) go('备用位启动', spare.t, spare);
  go('看终态', r.steps);
}
async function install(blob, version) {
  const c = await unpack(blob);
  if (version !== uid) return;
  const r = c.trial;
  let a = new Array(c.frames[0].length).fill(0);
  c.frames = c.frames.map((d) => {
    for (let j = 0; j < d.length; j++) a[j] += d[j];
    return [a[0], a.slice(1).map((x) => x / 1e6)];
  });
  current = c;
  viewer ??= room(el('stage'));
  viewer.load(c.geometry, r.layout);
  set('failure', r.issues.length ? '发现异常　' + r.issues.join(' / ') : '');
  set(
    'record',
    r.live
      ? '本机试跑 · ' + r.seed
      : r.kind === 'fleet'
        ? 'MO3 · ' + r.seed
        : r.kind === 'orders'
          ? 'H3 · 第 ' + r.batch + ' 批'
          : '公开验证 · ' + r.seed,
  );
  set(
    'description',
    '本组共 ' +
      r.moves.length +
      ' 次抓放，车间包络最小间距 ' +
      two(r.min_mm) +
      ' mm。' +
      (r.triple_s ? '三台车同时伸臂 ' + r.triple_s.toFixed(3) + ' 秒。' : '') +
      '拖动旋转，滚轮缩放。选择车号可跟随，左右箭头跳转事件。',
  );
  set('digest', '本组轨迹 SHA-256　' + c.sha);
  el('scope').value = 'all';
  el('seek').max = r.steps;
  jobs(r);
  photos(r, c.photos);
  bookmarks(r);
  eventList();
  el('lab').hidden = r.kind !== 'room';
  el('run').disabled = !local;
  el('restore').hidden = !r.live;
  set(
    'live',
    local ? '本机重算使用开发双单，计入本次到达扰动。' : '本地文件支持回放。按“试验记录”中的命令启动重算。',
  );
  const first = firstTriple(c.frames);
  seek(r.kind === 'room' && first && !r.live ? first[0] + 300 : 0);
  changeView(mode);
}
function fail(e) {
  set('failure', '加载仿真失败。' + e.message);
  console.error(e);
}
function selection() {
  stop();
  const id = ++uid;
  install(samples[el('scene').value], id).catch(fail);
}
function update(force, chosen) {
  const frames = current.frames,
    r = current.trial;
  let left = 0,
    right = frames.length;
  while (left + 1 < right) {
    const mid = (left + right) >> 1;
    if (frames[mid][0] > clock) right = mid;
    else left = mid;
  }
  const q = frames[left][1];
  if (!force && frame === q) return;
  frame = q;
  el('seek').value = clock;
  set('clock', time(clock) + ' / ' + time(r.steps));
  const active = [3, 10, 17].filter((k) => q[k] > 0.32).length;
  let gap = Infinity;
  for (let i = 0; i < 3; i++)
    for (let j = i + 1; j < 3; j++) {
      const a = 7 * i,
        b = 7 * j;
      const dx = Math.max(0, Math.abs(q[a] - q[b]) - 1.234);
      const dy = Math.max(
        0,
        q[a + 1] - 0.77 - q[b + 1] - Math.max(0.32, q[b + 3] + 0.1),
        q[b + 1] - 0.77 - q[a + 1] - Math.max(0.32, q[a + 3] + 0.1),
      );
      gap = Math.min(gap, Math.hypot(dx, dy) * 1000);
    }
  set('clear', active + ' 臂展开 · ' + Math.round(gap) + ' mm');
  const cars = ['在库', '在库', '在库'];
  readers = ['空闲', '空闲'];
  let last;
  for (const e of r.events) {
    if (e.t > clock) break;
    if (state[e.event] && e.cart != null) cars[e.cart] = state[e.event];
    if (device[e.event] && (e.slot === 'A' || e.slot === 'B'))
      readers[e.slot === 'A' ? 0 : 1] = device[e.event];
    last = e;
  }
  if (chosen) last = chosen;
  for (let i = 0; i < 3; i++) set('m' + i, cars[i] + ' · ' + Math.round(q[7 * i + 3] * 1000) + ' mm');
  set('a', readers[0]);
  set('b', readers[1]);
  set(
    'event',
    last
      ? [car(last.cart), verbs[last.event] || last.event, textFor(last)].filter(Boolean).join('　')
      : '等待首车出发',
  );
  el('event').classList.toggle('bad', alerts.has(last?.event));
  refreshLog(clock, chosen);
  viewer.draw(frame, el('bounds').checked, readers);
}
function animate(now) {
  if (current && el('room').open) {
    if (playing) {
      clock = Math.min(clock + (Math.min(now - latest, 150) * speed) / (dt * 1000), current.trial.steps);
      if (clock === current.trial.steps) stop();
      update();
    }
    viewer.draw(frame, el('bounds').checked, readers);
  }
  latest = now;
  requestAnimationFrame(animate);
}
function step(dir) {
  if (!current) return;
  const events = current.trial.events;
  const e = dir > 0 ? events.find((x) => x.t > clock) : events.findLast((x) => x.t < clock);
  seek(e?.t ?? (dir > 0 ? current.trial.steps : 0));
}
function controls() {
  const labels = { room: '整室联调', fleet: 'MO3 运输', orders: 'H3 争用' };
  for (const k in labels) {
    const group = add(el('scene'), 'optgroup');
    group.label = labels[k];
    for (const id in samples)
      if (id.startsWith(k + '-')) group.append(new Option(names[id.split('-')[1]], id));
  }
  el('scene').value = 'room-combined';
  el('scene').onchange = selection;
  el('scope').onchange = () => {
    eventList();
    refreshLog(clock);
  };
  el('play').onclick = () => {
    if (!current) return;
    if (playing) {
      stop();
      return;
    }
    if (clock >= current.trial.steps) seek(0);
    playing = true;
    set('play', '暂停');
  };
  el('prev').onclick = () => step(-1);
  el('next').onclick = () => step(1);
  el('seek').oninput = (e) => seek(Number(e.target.value));
  el('speed').onchange = (e) => (speed = Number(e.target.value));
  el('cart').onchange = (e) => {
    index = Number(e.target.value);
    changeView(['all', 'top'].includes(mode) ? 'follow' : mode);
  };
  for (const b of all('#views button')) b.onclick = () => changeView(b.dataset.eye);
  document.addEventListener('keydown', (e) => {
    if (e.target.closest('button,input,select,a,summary') || !el('room').open) return;
    if (['ArrowLeft', 'ArrowRight'].includes(e.key)) {
      e.preventDefault();
      step(e.key === 'ArrowLeft' ? -1 : 1);
    }
  });
  el('run').onclick = async () => {
    const seed = el('seed');
    if (!seed.reportValidity() || !seed.value) return;
    const version = ++uid;
    stop();
    el('run').disabled = true;
    set('live', '正在计算三车接触与设备事件…');
    try {
      const job = JSON.stringify({ seed: Number(seed.value), scene: current.trial.scene });
      const res = await fetch('simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: job,
      });
      if (!res.ok) throw new Error();
      await install(await res.text(), version);
    } catch {
      if (version === uid) set('live', '重算未完成，请检查本机 MO4 服务。已保留当前记录。');
    } finally {
      if (version === uid) el('run').disabled = false;
    }
  };
  el('restore').onclick = selection;
  selection();
  requestAnimationFrame(animate);
}
function section() {
  const p = survey.poses.find((x) => x.pitch_mm === Number(el('pitch').value));
  const verdict = p.admissible ? '满足路权预留' : p.arms_mm < 0 ? '极限姿态相交' : '低于路权预留';
  set('verdict', verdict);
  el('verdict').classList.toggle('bad', !p.admissible);
  set(
    'gap',
    '车体外包络 ' +
      p.envelope_mm +
      ' mm　/　横梁 ' +
      p.rail_mm +
      ' mm　/　两臂最近部件 ' +
      p.arms_mm +
      ' mm。放行预留 80 mm，实测包络判据 50 mm。',
  );
  const svg = el('section');
  svg.replaceChildren();
  function shape(tag, attrs, txt = '') {
    const o = document.createElementNS(svg.namespaceURI, tag);
    for (const k in attrs) o.setAttribute(k, attrs[k]);
    o.textContent = txt;
    svg.appendChild(o);
  }
  const x0 = 360 - p.pitch_mm * 0.105 + 48;
  for (let i = 0; i < 2; i++) {
    const x = x0 + 0.21 * i * p.pitch_mm,
      arm = x + (i ? -0.805 : 0.23) * 210,
      fill = i ? '#a6473b' : '#565e72';
    shape('rect', { x: x - 78.54, y: 81, width: 157.08, height: 69, rx: 3, fill: '#bdc1cd' });
    shape('rect', { x: x - 180.6, y: 127, width: 247.8, height: 14, fill });
    shape('rect', { x: arm - 6.93, y: 44, width: 13.86, height: 88, fill });
    shape('rect', { x: arm - 13.65, y: 31, width: 27.3, height: 19, fill, stroke: '#f5f6f9' });
    shape('text', { x, y: 110, 'text-anchor': 'middle', fill: '#242633', 'font-size': 17 }, car(i));
  }
  shape(
    'text',
    { x: 360, y: 173, 'text-anchor': 'middle', 'font-size': 15, fill: '#565e72' },
    '中心距 ' + p.pitch_mm + ' mm · 横向等比例',
  );
}
function comparisons() {
  const a = report.fleet,
    b = report.orders,
    c = report.room;
  set(
    'baseline',
    '本轮共 ' +
      report.runs +
      ' 组，完成 ' +
      report.transfers.toLocaleString('zh-CN') +
      ' 次抓放，最小车间包络间距 ' +
      two(report.min_mm) +
      ' mm。' +
      (report.failed ? report.failed + ' 组需复查。' : '未记录非预期接触或错误放行。'),
  );
  row('results', ['运输累计时长', two(a.mo3_s) + ' s', two(a.mo4_s) + ' s', a.matched + ' 组可完成路线']);
  row('results', ['持续阻塞', a.held + ' 组', a.held + ' 组', '原停线位置与时限']);
  row('results', ['结单', b.h3_closed + ' 张', b.closed + ' 张', b.batches + ' 批 / ' + b.orders + ' 张']);
  row('results', ['工单与凭证核对', '单备用位', b.paired + ' 批一致', b.at_b + ' 张进入 B']);
  set(
    'roomStats',
    '共 ' +
      c.cases +
      ' 组，其中 ' +
      c.triple +
      ' 组出现三臂同时展开，' +
      c.delivered +
      ' 组完成新盒交接，' +
      c.held +
      ' 组按条件拦截后续任务。',
  );
  for (const name of new Set(outcomes.map((r) => r.scene))) {
    const rows = outcomes.filter((r) => r.scene === name);
    const mean = (k) =>
      rows.some((r) => r[k] == null) ? '—' : two(rows.reduce((s, r) => s + r[k], 0) / rows.length);
    row('cohorts', [
      names[name],
      rows.reduce((s, r) => s + r.closed, 0) + ' / ' + 2 * rows.length,
      ...['triple_s', 'evac_s', 'resume_s', 'seconds'].map(mean),
    ]);
  }
  option(
    'pitch',
    survey.poses.map((p) => [p.pitch_mm, p.pitch_mm + ' mm']),
  );
  el('pitch').onchange = section;
  section();
}
comparisons();
controls();
jump(location.hash);

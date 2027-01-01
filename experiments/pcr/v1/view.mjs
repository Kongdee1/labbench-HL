import { room } from '../../mobile_order/v4/scene.mjs';
import { fixtures } from './fixtures.mjs';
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
const { dt, kit, samples, report, guide } = window.PCR01;
const names = {
  normal: '正常 · 四管工单',
  restart: '恢复 · 热循环启动后断联',
  cold: '拦截 · 冷链记录缺失',
  wrong_stock: '拦截 · 取错模板',
  missing_tip: '拦截 · 枪头缺失',
  wrong_tube: '拦截 · 反应管错位',
  lid: '拦截 · 反应管未锁盖',
  no_permit: '拦截 · 热循环仪未放行',
  swap_lane: '拦截 · 泳道调换',
  weak_control: '拦截 · 长对照缺带',
  wrong_ack: '拦截 · 归档回执错单',
};
const stops = {
  cold_unverified: '冷链记录缺失，库存未放行',
  vial_identity: '库存读码不符，停止领料',
  tip_absent: '枪头缺失，停止移液',
  tube_identity: '反应管身份不符，拒绝加样',
  seal: 'P3 未锁盖，无法移交',
  no_release: '未获放行许可，管架留在热循环仪',
  lane_identity: '样品与泳道不符，停止上样',
  gel_control: '长对照缺带，判读无效',
  receipt: '回执属于其他工单，拒绝归档',
};
const verbs = {
  check_stock: '核查冷链与批次',
  drawer_open: '开启库存仓',
  drawer_closed: '关闭库存仓',
  vial_scan: '核验库存',
  tube: '领取空管',
  condition: '检查试剂状态',
  collect: '集液',
  uncap: '开盖',
  recap: '复盖',
  tip_pick: '取枪头',
  aspirate: '吸取',
  dispense: '分配',
  eject: '退枪头',
  stock_return: '原装库存归位',
  pack: '封装空管架',
  depart: '出发',
  dock: '停靠',
  scan: '腕部核验载盒',
  reach: '伸臂',
  grip: '夹持',
  lift: '提起',
  land: '落座',
  settled: '放置稳定',
  stow: '收臂',
  park: '回到停车位',
  setup: '核对配液台',
  well_scan: '检查反应管',
  seal: '确认锁盖',
  mix: '混匀',
  sealed_rack: '确认整架封闭',
  residual_hold: '分装余量隔离',
  lock: '热循环仪上锁',
  start: '登记唯一运行号',
  cycle: '循环计数',
  disconnected: '连接中断',
  recover: '恢复原运行号',
  complete: '仪器运行结束',
  permit: '允许取回管架',
  gel_pack: '领取预制胶套件',
  lane_scan: '核验泳道',
  gel_run: '模拟电泳',
  image: '采集模拟胶图',
  classify: '核对条带与对照',
  post_store: '封存剩余反应管',
  ack: '核对结果回执',
  closed: '工单已归档',
  hold: '拦截',
  tip_absent: '枪头缺位',
};
const unit = (t) => (t * dt).toFixed(2) + ' s';
const car = (i) => 'M0' + (i + 1);
const stations = Object.fromEntries(kit.stations.map((s) => [s.slice(0, 4), s]));
const inventory = Object.fromEntries(kit.stocks.map((s) => [s.id, s.box_ul]));
const portion = Object.fromEntries(kit.stocks.map((s) => [s.id, s.portion_ul]));
const locationName = (s) =>
  s
    ?.replace(/^stock-/, '原管 ')
    .replace(/^pad(\d)$/, (_, i) => kit.stations[+i].slice(0, 4))
    .replace(/^(nest|side)(\d)$/, (_, a, i) => car(+i) + (a === 'nest' ? ' 主座' : ' 侧座'));
const where = (e) => e.station ?? (e.cart != null ? car(e.cart) : '工单');
function info(e) {
  if (e.reason) return stops[e.reason] || e.reason;
  if (e.tip) {
    const source = current.roles[e.src];
    const from = locationName(e.src) + (source ? ' (' + source + ')' : '');
    return [e.tip.slice(-3), from, '→', e.dst, e.ul + ' µL'].join(' ');
  }
  if (e.observed) return '应取 ' + e.expected + ' · 读到 ' + e.observed;
  if (e.cycle) return e.cycle + ' / ' + kit.display_cycles;
  if (e.run) return e.run;
  if (e.code) return e.code;
  if (e.vessel)
    return [
      locationName(e.vessel),
      e.role,
      e.lane ? '→ G' + e.lane : '',
      e.expected ? '应为 ' + e.expected : '',
      e.locked === false ? '未锁' : '',
    ]
      .filter(Boolean)
      .join('  ');
  if (e.event === 'tip_absent') return 'T' + e.slot;
  if (e.slot != null) return e.slot < 0 ? '停车位' : kit.stations[e.slot];
  if (e.load != null)
    return [
      ['分装盒', '反应管架', '标记盒'][e.load],
      locationName(e.src),
      e.src ? '→' : '',
      locationName(e.to),
    ]
      .filter(Boolean)
      .join(' ');
  return e.order || '';
}
function reference() {
  const ctx = el('reference').getContext('2d');
  ctx.fillStyle = '#e6eaf1';
  ctx.fillRect(0, 0, 1200, 512);
  for (let i = 0; i < 5; i++) {
    const s = guide.profiles[i],
      min = Math.min(...s),
      max = Math.max(...s);
    const x = (v) => i * 240 + 38 + ((v - min) / (max - min)) * 164,
      y = (j) => 18 + (476 * j) / (s.length - 1);
    ctx.strokeStyle = '#bdc1cd';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(x(min), 10);
    ctx.lineTo(x(min), 500);
    ctx.stroke();
    ctx.beginPath();
    s.forEach((v, j) => ctx.lineTo(x(v), y(j)));
    ctx.strokeStyle = '#28384e';
    ctx.lineWidth = 4;
    ctx.stroke();
    for (const j of guide.peaks[kit.lanes[i]]) {
      ctx.fillStyle = '#a6473b';
      ctx.beginPath();
      ctx.arc(x(s[j]), y(j), 8, 0, 2 * Math.PI);
      ctx.fill();
    }
  }
}
reference();
set(
  'evidence',
  '冻结后共 ' +
    report.trials +
    ' 次，完成 ' +
    report.closed +
    ' 次，按预登记拦截 ' +
    report.held +
    ' 次，核验失败 ' +
    report.failed +
    ' 次。每个情形可回放第一个起点。另行重算不计入验证。',
);
let viewer,
  current,
  clock = 0,
  playing = false,
  mode = 'guide',
  eye = null,
  uid = 0,
  lastFrame = null,
  activeRow = null,
  busy = false;
const local = location.origin === 'http://127.0.0.1:' + location.port;
function plate(r, image) {
  const got = !!image;
  el('gel').hidden = !got;
  el('absent').hidden = got;
  if (got) el('gel').src = 'data:image/png;base64,' + image;
  else el('gel').removeAttribute('src');
  set('absent', '流程中止 · 未采图');
  set(
    'result',
    r.gel
      ? (r.receipt ? '回执匹配。' : '回执异常，结果未归档。') +
          '模拟图中 A 对应 ' +
          r.gel.calls.A +
          '，B 对应 ' +
          r.gel.calls.B +
          '。'
      : stops[r.status] + '。',
  );
  el('sizes').replaceChildren();
  for (const [name, x] of [
    ['模拟图 · bp', r.gel],
    ['手册照片 · bp', guide],
  ])
    row('sizes', [name, ...kit.lanes.slice(1).map((k) => (x ? x.bp[k].toFixed(1) : '—'))]);
}
function list(r, c) {
  el('stocks').replaceChildren();
  el('rack').replaceChildren();
  const { ep, tubes } = r.tally;
  for (const s of kit.stocks) {
    const tr = add(el('stocks'), 'tr');
    for (const t of [
      ['MM', 'PM', 'L'].includes(s.id) ? s.id + ' · ' + s.name : s.name,
      s.area,
      ep[s.id],
      s.portion_ul + ' µL',
      '',
      s.id === 'L' ? 'G1' : (tubes[s.id] ?? 'P1–P4'),
    ])
      add(tr, 'td', t);
  }
  const headings = [...el('kit').querySelectorAll('th')];
  for (const tr of el('stocks').rows) {
    [...tr.cells].forEach((cell, i) => (cell.dataset.head = headings[i].textContent));
  }
  for (const k of kit.lanes.slice(1)) {
    const node = add(el('rack'), 'div', tubes[k] + ' · ' + k);
    add(node, 'span');
    add(node, 'i');
  }
  el('log').replaceChildren();
  el('photos').replaceChildren();
  const scans = r.events.filter((e) => e.event === 'scan');
  for (const e of r.events) {
    const b = add(el('log'), 'button');
    for (const t of [unit(e.t), where(e), verbs[e.event] || e.event, info(e)]) add(b, 'span', t);
    b.onclick = () => jumpClock(e);
    if (e.event === 'hold') b.className = 'bad';
  }
  c.photos.forEach(([, b64], i) => {
    const e = scans[i],
      btn = add(el('photos'), 'button');
    const img = add(btn, 'img');
    img.src = 'data:image/png;base64,' + b64;
    img.alt = car(e.cart) + ' 腕部相机中的' + info(e);
    add(btn, 'span', [unit(e.t), car(e.cart), info(e)].join(' · '));
    btn.onclick = () => jumpClock(e);
  });
  set('digest', '轨迹 SHA-256　' + c.sha + (r.receipt ? '　归档回执　' + r.receipt : '　无归档回执'));
}
function jumpClock(e) {
  el('room').open = true;
  if (e.cart != null) {
    el('cart').value = e.cart;
    view(['depart', 'park', 'dock'].includes(e.event) ? 'follow' : 'tool');
  } else view('guide');
  seek(e.t, e);
  el('room').scrollIntoView();
}
function bookmarks(r) {
  const bar = el('jumpbar');
  bar.replaceChildren();
  const find = (key, site) => r.events.find((e) => e.event === key && (!site || e.station === site));
  const last = r.events.at(-1);
  const times = [
    ['从头', r.events[0]],
    ['冷冻柜', find('vial_scan')],
    ['分装', find('dispense', 'F101')],
    ['三车取盒', find('grip')],
    ['配液', find('dispense', 'W202') ?? find('setup')],
    ['锁盖', find('seal')],
    ['热循环', find('disconnected') ?? find('cycle')],
    ['电泳', find('gel_run') ?? find('gel_pack')],
    ['读胶', find('image')],
    ['终态', last],
  ];
  for (const [name, e] of times) {
    const b = add(bar, 'button', name);
    b.disabled = !e;
    if (e)
      b.onclick = () => {
        view('guide');
        seek(e.t + (e.event === 'dispense' ? Math.round(e.duration * 0.75) : 0));
      };
  }
}
function state(r, t, chosen) {
  const vol = Object.fromEntries(kit.stocks.map((s) => ['stock-' + s.id, s.box_ul]));
  const c = {
    role: {},
    vol,
    stock: inventory,
    portion,
    sealed: new Set(Object.keys(vol)),
    open: {},
    photo: current.photo,
    ep: 0,
    pcr: 0,
    tips: 0,
    cycle: 0,
  };
  for (const [i, e] of r.events.entries()) {
    if (e.t > t) break;
    c.index = i;
    c.e = e;
    const k = e.event,
      site = e.station;
    c.progress = Math.min(1, (t - e.t) / (e.duration || 1));
    if (site) c.site = site;
    if (k === 'depart') c.site = null;
    switch (k) {
      case 'drawer_open':
        c.open[site] = c.progress;
        break;
      case 'drawer_closed':
        c.open[site] = 1 - c.progress;
        break;
      case 'vial_scan':
        c[site === 'F101' ? 'fActive' : 'lActive'] = true;
        break;
      case 'stock_return':
        c[site === 'F101' ? 'fActive' : 'lActive'] = false;
        break;
      case 'tube':
        c.role[e.vessel] = e.role;
        vol[e.vessel] = 0;
        c[e.kind === 'ep15' ? 'ep' : 'pcr']++;
        break;
      case 'uncap':
        c.sealed.delete(e.vessel);
        break;
      case 'recap':
      case 'seal':
        if (e.locked !== false) c.sealed.add(e.vessel);
        if (e.stock) c.sealed.add(e.stock);
        break;
      case 'dispense':
        vol[e.src] -= e.ul;
        vol[e.dst] = (vol[e.dst] || 0) + e.ul;
        break;
      case 'eject':
        c.tips++;
        break;
      case 'pack':
        c.packed = true;
        Object.values(r.tally.tubes).forEach((p) => c.sealed.add(p));
        break;
      case 'reach':
        if (e.load === 2) c.carried = true;
        if (e.src === 'pad3' && e.load === 1) c.gel = false;
        break;
      case 'setup':
        c.setting = true;
        Object.values(r.tally.tubes).forEach((p) => c.sealed.delete(p));
        break;
      case 'sealed_rack':
        c.setting = false;
        break;
      case 'residual_hold':
        c.returned = true;
        break;
      case 'lock':
        c.locked = true;
        break;
      case 'cycle':
        c.cycle = e.cycle;
        break;
      case 'permit':
        c.locked = false;
        break;
      case 'gel_pack':
        c.gel = true;
        break;
      case 'image':
        c.captured = true;
        break;
      case 'hold':
        c.rejected = true;
        break;
    }
    if (e === chosen) break;
  }
  c.camera = c.captured && c.gel ? 'image' : (c.site ?? 'all');
  if (
    c.site === 'F101' &&
    ['check_stock', 'drawer_open', 'drawer_closed', 'vial_scan', 'tube', 'hold'].includes(c.e.event)
  )
    c.camera = 'cold';
  if (
    c.e.cart != null ||
    ['post_store', 'closed', 'ack', 'residual_hold'].includes(c.e.event) ||
    c.e.reason === 'receipt'
  )
    c.camera = 'all';
  return c;
}
function updateTables(c) {
  const { tally } = current.trial;
  kit.stocks.forEach((s, i) => {
    const name = tally.ep[s.id];
    el('stocks').children[i].children[4].textContent = Object.hasOwn(c.vol, name)
      ? c.vol[name] + ' µL'
      : '未领管';
  });
  for (const [i, elem] of [...el('rack').children].entries()) {
    const name = 'P' + (i + 1),
      n = c.vol[name];
    elem.firstElementChild.textContent =
      n === undefined ? '未领管' : n + ' µL · ' + (c.sealed.has(name) ? '已盖' : '开口');
    elem.lastElementChild.style.width = ((n ?? 0) / 30) * 100 + '%';
  }
}
function view(key) {
  mode = key;
  eye = null;
  for (const b of all('[data-eye]')) b.setAttribute('aria-pressed', b.dataset.eye === key);
  if (current) refresh();
}
function refresh(chosen) {
  if (!current) return;
  const { frames, trial: r } = current;
  let lo = 0,
    hi = frames.length;
  while (lo + 1 < hi) {
    const m = (lo + hi) >> 1;
    if (frames[m][0] > clock) hi = m;
    else lo = m;
  }
  const c = state(r, clock, chosen),
    { e } = c;
  const frame = frames[lo],
    other = frames[hi] ?? frame;
  const a = hi === frames.length ? 0 : (clock - frame[0]) / (other[0] - frame[0]);
  const q = frame[1].map((x, i) => x + (other[1][i] - x) * a);
  const v = mode === 'guide' ? c.camera : mode;
  if (eye !== v) {
    eye = v;
    viewer.switchView(v, +el('cart').value);
  }
  el('seek').value = clock;
  set('clock', unit(clock) + ' / ' + unit(r.steps));
  set('area', c.camera === 'all' ? '三车交接' : stations[c.site]);
  set('event', [where(e), verbs[e.event] || e.event, info(e)].filter(Boolean).join('　'));
  el('event').classList.toggle('bad', Boolean(c.rejected));
  set('tips', c.tips + ' / 24');
  set('cycles', c.cycle + ' / ' + kit.display_cycles);
  set('eps', c.ep + ' / 7');
  set('pcr', c.pcr + ' / 4');
  set(
    'status',
    c.rejected ? '已拦截' : e.event === 'closed' ? '已归档' : e.event === 'disconnected' ? '断联' : '执行中',
  );
  const b = el('log').children[c.index];
  if (b !== activeRow) {
    activeRow?.classList.remove('current');
    activeRow = b;
    b.classList.add('current');
    el('log').scrollTop = b.offsetTop - el('log').firstElementChild.offsetTop - 110;
    updateTables(c);
  }
  const lights = [c.locked ? '运行' : '空闲', c.gel ? '运行' : '空闲'];
  if (c.rejected && ['G304', 'T303'].includes(c.site)) lights[c.site === 'G304' ? 1 : 0] = '隔离';
  lastFrame = [q, false, lights, c];
  viewer.draw(...lastFrame);
}
function stop() {
  playing = false;
  set('play', '播放');
}
function seek(t, chosen) {
  stop();
  clock = Math.max(0, Math.min(current.trial.steps, t));
  refresh(chosen);
}
function step(n) {
  if (!current) return;
  const events = current.trial.events;
  const e = n > 0 ? events.find((e) => e.t > clock) : events.findLast((e) => e.t < clock);
  seek(e?.t ?? (n > 0 ? current.trial.steps : 0));
}
let last = 0;
function animate(now) {
  if (playing) {
    clock = Math.min(
      current.trial.steps,
      clock + (Math.min(160, now - last) * parseFloat(el('rate').value)) / (1000 * dt),
    );
    refresh();
    if (clock >= current.trial.steps) stop();
  } else if (lastFrame) viewer.draw(...lastFrame);
  last = now;
  requestAnimationFrame(animate);
}
async function install(data, version, live = false) {
  const c = await unpack(data.blob);
  if (version !== uid) return;
  if (data.image) {
    c.photo = new Image();
    c.photo.src = 'data:image/png;base64,' + data.image;
    await c.photo.decode();
    if (version !== uid) return;
  }
  const r = c.trial;
  const a = new Array(c.frames[0].length).fill(0);
  c.frames = c.frames.map((d) => {
    for (let j = 0; j < d.length; j++) a[j] += d[j];
    return [a[0], a.slice(1).map((x) => x / 1e6)];
  });
  viewer ??= room(el('stage'), fixtures);
  viewer.load(c.geometry, r.layout);
  c.roles = Object.fromEntries(r.events.filter((e) => e.event === 'tube').map((e) => [e.vessel, e.role]));
  current = c;
  lastFrame = null;
  set('record', (live ? '本机重算' : '验证回放') + ' · ' + r.seed);
  el('seek').max = r.steps;
  set('failure', '');
  set('live', live ? '已重新仿真，未写入验证集。' : '可更换起点，扰动车辆出发时间、试管排列和图像。');
  set(
    'verdict',
    '本单终态　' +
      (r.receipt ? '已归档' : stops[r.status]) +
      '　·　' +
      r.moves.length +
      ' 次载盒抓放　·　' +
      c.photos.length +
      ' 次腕部核验　·　' +
      r.tally.entries.length +
      ' 次移液',
  );
  el('verdict').classList.toggle('bad', !r.receipt);
  list(r, c);
  plate(r, data.image);
  bookmarks(r);
  clock = 0;
  view('guide');
  const demo = r.events.filter((e) => e.event === 'dispense' && e.station === 'W202').at(5);
  const recovery = r.events.find((e) => e.event === 'disconnected');
  seek(r.scene === 'normal' ? demo.t + Math.round(0.75 * demo.duration) : (recovery?.t ?? r.steps));
}
function fail(err) {
  set('failure', '加载失败。' + err.message);
  console.error(err);
}
function select() {
  stop();
  install(samples[el('scene').value], ++uid).catch(fail);
}
option('scene', Object.entries(names));
el('scene').onchange = select;
el('reset').onclick = select;
el('lab').hidden = !local;
el('lab').onsubmit = async (event) => {
  event.preventDefault();
  if (busy) return;
  const id = ++uid;
  stop();
  busy = true;
  el('run').disabled = true;
  set('live', '正在本机重算并检查事件…');
  try {
    const response = await fetch('simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scene: el('scene').value, seed: +el('seed').value }),
    });
    if (!response.ok) throw Error('本机仿真服务返回 ' + response.status);
    await install(await response.json(), id, true);
  } catch (err) {
    if (id === uid) set('live', err.message + '。保留当前回放。');
  } finally {
    busy = false;
    el('run').disabled = false;
  }
};
for (const b of all('[data-eye]')) b.onclick = () => view(b.dataset.eye);
el('cart').onchange = () => view(['tool', 'wrist'].includes(mode) ? mode : 'follow');
el('prev').onclick = () => step(-1);
el('next').onclick = () => step(1);
el('seek').oninput = () => {
  if (current) seek(+el('seek').value);
};
el('play').onclick = () => {
  if (!current) return;
  if (playing) return stop();
  if (clock >= current.trial.steps) seek(0);
  last = performance.now();
  playing = true;
  set('play', '暂停');
};
requestAnimationFrame(animate);
select();
if (location.hash) jump(location.hash);

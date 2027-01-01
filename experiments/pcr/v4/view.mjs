import { room } from '../../mobile_order/v4/scene.mjs';
import { rig } from './rig.mjs';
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
const sets = { v3: window.PCR03, ...window.PCR04 };
let data = sets.back,
  { rooms, probes, tools } = data;
const dt = data.dt;
const modern = () => data !== sets.v3;
const kinds = { ep15: 'EP 管', pcr200: 'PCR 管' };
const labels = {
  top: '上方夹取',
  under: '下方夹取',
  toe: '侧入下托',
  twist: '协同旋盖',
  ring: '提拉环',
  button: '按键',
  panel: '面板滑动',
  cover: '掀机盖',
};
const notes = {
  top: '夹指从上方接近导向试件。提起后放回，撤去两指复核回位。',
  under: '同一夹爪预先倒装，从下方抓取。此试验没有模拟翻腕过程。',
  toe: '指尖伸入台肩下方，靠支撑面承重，再侧向退出。',
  twist: '夹爪止住方盖，工位带动瓶身旋转。螺纹用转角与升程约束等效。',
  ring: '固定凸起从拉环下托起。这里只测铰接环，无罐盖撕裂过程。',
  cover: '固定凸起托起带把手的模拟机盖。未接入真实设备。',
  button: '只按中间的弹簧键，监测两侧邻键与撤力复位。',
  panel: '在指定面板上按压并滑动。这里只测机械接触，未测触屏电气响应。',
};
const ops = { place: '装套取管', open: '撬盖', close: '压盖', return: '还管退套', ...labels };
const faults = {
  normal: '正常',
  gap: '失抓',
  miss: '撬空',
  shim: '挡销',
  jam: '管套卡滞',
  tight: '行列过密',
  narrow: '列距过窄',
  offset: '管套偏位',
  short: '撬程不足',
  load: '载荷',
  unlocked: '缺扣边',
};
const reasons = {
  ok: '通过',
  unlocked: '台肩未锁止',
  blocked_exit: '未退离扣边',
  unloaded_lock: '扣边未承力',
  grip: '夹持不足',
  interference: '机械干涉',
  no_contact: '未托住盖耳',
  obstruction: '压盖受阻',
  rebound: '管盖回弹',
  retention: '夹座反力超限',
  unseated: '未扣实',
};
const zones = { middle: '中部', edge: '边缘', corner: '角位' };
const phases = {
  clear_lip: '托起台肩',
  unlock: '侧向退出扣边',
  keyway: '对准扣槽',
  capture: '侧滑进入扣边',
  obstruct: '挡销升起',
  handle_align: '对准管套手柄',
  handle_down: '下降到手柄两侧',
  handle_grip: '夹紧手柄',
  insert_sleeve: '推入管套',
  extract_sleeve: '抽出管套',
  handle_release: '松开手柄',
  handle_up: '退出手柄',
  sleeve_rest: '检查管套停稳',
  clear: '抬高避让',
  approach: '接近目标',
  descend: '两指下探',
  grasp: '夹紧',
  lift: '抬升',
  carry: '横移',
  lower: '下降',
  seat: '落座',
  release: '松开',
  withdraw: '撤离',
  free: '独立支撑',
  home: '夹爪归位',
  align: '对准',
  engage: '伸入凸起',
  touch: '接触盖耳',
  pry: '托起盖耳',
  unload: '卸力',
  exit: '退出',
  retreat: '返回待机位',
  held: '检查开角保持',
  press: '下压',
  sealed: '检查盖沿',
  confirm: '保持',
  remove: '提离',
  rest: '检查终态',
  under: '侧向插入',
  twist: '转座旋转',
  swipe: '接触滑动',
  pull: '拉动',
  block: '升起挡销',
};
const time = (t) => (t * dt).toFixed(3) + ' s',
  n = (v, p = 3) => Number(v).toFixed(p),
  deg = (v) => (v * 180) / Math.PI;
const stopLabel = (r) => (r.status === 'closed' ? '已归档' : stops[r.status] || r.status);
const over = (o) => o.t + o.steps;
const phase = (o, k) => o.phases.find((a) => a[1] === k)?.[0];
const probeName = (p) =>
  kinds[p.kind] +
  ' · ' +
  (p.fault === 'normal' ? zones[p.zone] : faults[p.fault]) +
  ' · ' +
  p.loads.join('/') +
  ' N';
function group(title, items) {
  const g = add(el('scene'), 'optgroup');
  g.label = title;
  for (const [key, title] of items) g.append(new Option(title, key));
}
function scenes() {
  el('scene').replaceChildren();
  group('整室工单 · 三版配对', Object.entries(names));
  group('通用操作 · 同一夹爪', Object.entries(labels));
  group(
    '满架、偏差与载荷',
    probes.map((p, i) => [String(i), probeName(p)]),
  );
  for (const b of all('[data-go]'))
    b.disabled = !modern() && ['capture', 'unlock', 'lock', 'flex', 'unlocked'].includes(b.dataset.go);
}
scenes();
add(el('kit'), 'span', '通用');
for (const [key, name] of Object.entries(labels)) add(el('kit'), 'button', name).dataset.go = key;
function reportTables() {
  const { round, back } = sets;
  const a = round.summary,
    b = back.summary;
  const differences = a.failed + b.failed;
  set(
    'result',
    a.jobs +
      ' 张工单逐一配对。' +
      (differences
        ? '存在 ' + differences + ' 个差异，见逐单记录。'
        : '三个版本均归档 ' +
          a.closed +
          ' 张，拦截 ' +
          a.held +
          ' 张。归档均时从 ' +
          n(a.seconds.v3_s) +
          ' 秒变为原圆头 ' +
          n(a.seconds.v4_s) +
          ' 秒、背筋 ' +
          n(b.seconds.v4_s) +
          ' 秒。'),
  );
  for (const [key, name] of Object.entries(names)) {
    const rows = (v) => v.pairs.filter((p) => p.scene === key);
    const avg = (v, k) => n(rows(v).reduce((sum, p) => sum + Number(p[k]), 0) / rows(v).length);
    const p = rows(back)[0];
    row('paired', [
      name,
      [...rows(back), ...rows(round)].some((x) => x.v4 !== x.v3)
        ? '有差异'
        : p.v3 === 'closed'
          ? '归档'
          : '拦截',
      avg(round, 'v3_s'),
      avg(round, 'v4_s'),
      avg(back, 'v4_s'),
      p.actions + ' / ' + p.returns,
    ]);
  }
  for (const [open, close] of back.spec.loads.pairs) {
    const same = (p) => p.zone === 'middle' && ['load', 'normal'].includes(p.fault);
    const group = (v) =>
      v.sweep.filter((p) => p.group === 'paired' && +p.open_N === open && +p.close_N === close && same(p));
    const score = (v, key) => group(v).filter((p) => p[key] === 'ok').length + ' / ' + group(v).length;
    const tr = add(el('sweep'), 'tr');
    for (const text of [
      open + ' / ' + close,
      score(back, 'v3'),
      score(round, 'v4'),
      score(back, 'v4'),
      [
        ...new Set(
          group(back)
            .filter((p) => p.v3 !== 'ok')
            .map((p) => reasons[p.v3]),
        ),
      ].join('、') || '—',
    ])
      add(tr, 'td', text);
    const cell = add(tr, 'td');
    for (const [kind, name] of Object.entries(kinds)) {
      const btn = add(cell, 'button', name);
      btn.className = 'link';
      btn.dataset.go = String(
        back.probes.findIndex((p) => same(p) && p.kind === kind && p.loads[0] === open),
      );
      btn.setAttribute('aria-label', name + ' ' + open + ' / ' + close + ' N 回放');
    }
  }
  for (const force of [...new Set(back.static.map((r) => r.force_N))]) {
    const mm = (v, key = 'tip_mm') =>
      Math.max(...v.static.filter((r) => r.force_N === force).map((r) => r[key]));
    row('stiff', [
      force,
      n(1000 * mm(round), 2),
      n(1000 * mm(back), 2),
      n(100 * (1 - mm(back) / mm(round)), 1) + '%',
      n(1000 * Math.max(mm(round, 'residual_mm'), mm(back, 'residual_mm')), 3),
    ]);
  }
}
function pullChart() {
  const v = sets[el('pullVariant').value];
  const test = v.pull.find(
    (p) => p.kind === el('pullKind').value && p.missing === (el('pullState').value === 'missing'),
  );
  const points = test.samples,
    last = points.at(-1)[0];
  const x = (t) => 58 + (522 * t) / last;
  const path = (col, scale) =>
    points.map((p, i) => (i ? 'L' : 'M') + n(x(p[0]), 2) + ' ' + n(144 - p[col] * scale, 2)).join('');
  el('traction').setAttribute('d', path(1, 13));
  el('travel').setAttribute('d', path(2, 520));
  set('duration', n(last * 1000, 2));
  const slider = el('sample');
  slider.max = points.length - 1;
  slider.value = test.missing ? points.length - 1 : points.findIndex(([t]) => t >= 0.075);
  set(
    'pullPeak',
    '全程最大位移 ' +
      n(test.travel_mm, 4) +
      ' mm　最高拉力 ' +
      n(test.peak_N, 2) +
      ' N　' +
      (test.missing ? '缺件，越限停止' : '完整，卸力后复位'),
  );
  slider.oninput = () => {
    const [t, force, z, l, r] = points[+slider.value];
    el('tick').setAttribute('d', 'M' + x(t) + ' 14v130');
    set(
      'forces',
      n(t * 1000, 2) +
        ' ms　上拉 ' +
        n(force, 2) +
        ' N　位移 ' +
        n(z, 4) +
        ' mm　两侧扣边 ' +
        n(l, 2) +
        ' / ' +
        n(r, 2) +
        ' N' +
        (z > 0.15 ? '　越限停止' : ''),
    );
  };
  slider.oninput();
}
reportTables();
for (const e of all('#pullControls select')) e.onchange = pullChart;
pullChart();
function timeline(c) {
  const a = new Array(c.frames[0].length).fill(0);
  c.frames = c.frames.map((delta) => {
    for (let i = 0; i < a.length; i++) a[i] += delta[i];
    return [a[0], a.slice(1).map((x) => x / 1e6)];
  });
  return c;
}
function interpolate(frames, t) {
  let lo = 0,
    hi = frames.length;
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1;
    if (frames[mid][0] <= t) lo = mid;
    else hi = mid;
  }
  const [start, q] = frames[lo];
  if (hi === frames.length) return q;
  const [end, next] = frames[hi];
  return q.map((v, i) => v + ((next[i] - v) * (t - start)) / (end - start));
}
async function decode(bank) {
  const result = {};
  await Promise.all(
    Object.entries(bank).map(async ([key, blob]) => {
      const bytes = Uint8Array.from(atob(blob), (c) => c.charCodeAt(0));
      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
      result[key] = new Float32Array(await new Response(stream).arrayBuffer());
    }),
  );
  return result;
}
let stage,
  insert,
  trial,
  clip,
  bank,
  mode = 'auto',
  at = 0,
  playing = false,
  target = null,
  pin = null,
  selected = null,
  previous,
  redraw,
  id = 0;
const canRun = location.protocol === 'http:' && location.hostname === '127.0.0.1';
const readouts = Array.from({ length: 6 }, () => {
  const box = add(el('instant'), 'div');
  const label = add(box, 'span'),
    value = add(box, 'b');
  return (a, b) => {
    box.hidden = !a;
    label.textContent = a;
    value.textContent = b;
  };
});
const eyes = all('[data-eye]');
function camera(key) {
  mode = key;
  for (const b of eyes) b.setAttribute('aria-pressed', String(b.dataset.eye === key));
  if (trial && !selected && !['auto', 'all'].includes(key)) {
    const ops = trial.operations;
    const o = ops.find((v) => v.t >= at) ?? ops.at(-1);
    if (o) return goto(o, o.t + Math.floor(o.steps * 0.5));
  }
  if (trial) update();
}
function pause() {
  playing = false;
  target = null;
  set('play', trial && at >= trial.steps ? '重播' : '播放');
}
function seek(t, op = null) {
  at = Math.max(0, Math.min(trial.steps, Math.round(t)));
  pin = op;
  pause();
  update();
}
function goto(o, t = o.t) {
  if (mode === 'all') camera('auto');
  seek(t, o);
}
function play(o) {
  if (o) {
    goto(o);
    target = o;
  } else if (at >= trial.steps) seek(0);
  playing = true;
  previous = performance.now();
  set('play', '暂停');
}
function animate(now) {
  if (playing) {
    at += (Math.min(100, Math.max(0, now - previous)) * Number(el('speed').value)) / (1000 * dt);
    const end = target ? over(target) : trial.steps;
    if (at >= end) {
      at = end;
      pin = target;
      pause();
    } else pin = null;
    update();
  }
  previous = now;
  redraw?.();
  requestAnimationFrame(animate);
}
const stride = (o) => bank[o.track].length / (o.steps + 1);
const frame = (o, k) => bank[o.track].subarray(k * stride(o), (k + 1) * stride(o));
const cap = (o) => ['open', 'close'].includes(o.op);
function graph(o) {
  const extra = cap(o) && modern();
  el('field').hidden = !extra;
  const channel = extra ? el('field').value : 'force';
  const label =
    channel === 'bend'
      ? '凸起挠度'
      : channel === 'lock'
        ? '单侧扣边'
        : o.task
          ? '接触力'
          : cap(o)
            ? '凸起受力'
            : '弱侧夹力';
  const unit = channel === 'bend' ? ' μm' : ' N';
  set('peak', channel === 'bend' ? '挠度峰值' : channel === 'lock' ? '扣边峰值' : '受力峰值');
  el('field').onchange = () => {
    graph(o);
    update();
  };

  const values = Array.from({ length: o.steps + 1 }, (_, i) => {
    const f = frame(o, i);
    if (channel === 'bend') return f[30] * 1000;
    if (channel === 'lock') return Math.max(f[27], f[28]);
    return o.task ? Math.max(...f.slice(-3)) : cap(o) ? f[21] : Math.max(f[16], f[17]);
  });
  const max = Math.max(...values);
  el('peak').disabled = max === 0;
  el('peak').onclick = () => goto(o, o.t + values.indexOf(max));
  el('curve').setAttribute(
    'd',
    values
      .map((v, i) => (i ? 'L' : 'M') + n((i * 200) / o.steps, 2) + ' ' + n(52 - (48 * v) / (max || 1), 2))
      .join(''),
  );
  set('curveName', label + ' · 峰值 ' + n(max, 2) + unit);
}
function list(r) {
  const A = r.operations;
  set(
    'counts',
    A.length
      ? '共 ' + A.length + ' 次动作，' + A.filter((o) => o.reason === 'ok').length + ' 次通过。'
      : '工单在取管之前停止。',
  );
  el('events').replaceChildren();
  el('list').hidden = !A.length;
  option('action', [
    ['', '转到动作'],
    ...A.map((o) => [String(o.index), o.index + 1 + '　' + o.vessel + ' · ' + ops[o.op] + '　' + time(o.t)]),
  ]);
  for (const o of A) {
    const tr = add(el('events'), 'tr'),
      b = add(add(tr, 'td'), 'button', n(o.t * dt));
    b.className = 'link';
    b.onclick = () => {
      jumpRoom();
      goto(o);
    };
    const v = o.task ? n(o.value) + (o.unit === 'deg' ? '°' : ' mm') : n(cap(o) ? o.tool_N : o.jaw_N) + ' N';
    for (const s of [
      o.vessel,
      r.fault ? '试验台' : o.station,
      ops[o.op],
      n(o.steps * dt),
      v,
      o.deflection_mm === undefined ? '—' : n(o.deflection_mm * 1000, 2),
      reasons[o.reason],
    ])
      add(tr, 'td', s);
    if (o.reason !== 'ok') tr.classList.add('bad');
  }
}
function utilityRead(o, f) {
  const turn = o.task === 'twist',
    hinge = o.unit === 'deg',
    pad = ['button', 'panel'].includes(o.task);
  const k = turn ? 3 : pad ? 2 : o.task === 'under' ? (modern() ? 8 : 6) : 1;
  readouts[0](
    turn ? '升程' : hinge ? '开角' : pad ? '按下' : '行程',
    hinge ? n(deg(f[k]), 1) + '°' : n(f[k] * 1000, 2) + ' mm',
  );
  if (turn) readouts[1]('转座角', n(deg(f[1]), 1) + '°');
  else if (pad) readouts[1]('邻键最大位移', n(Math.max(Math.abs(f[1]), Math.abs(f[3])) * 1000) + ' mm');
  else readouts[1]('左指', n(f.at(-3)) + ' N');
  if (pad) readouts[2]('触点 X', n(1000 * f[4] + data.spec.head.nose_x, 2) + ' mm');
  else readouts[2](turn ? '盖偏转' : '右指', turn ? n(deg(f[1] + f[2]), 2) + '°' : n(f.at(-2)) + ' N');
  readouts[3]('凸起', n(f.at(-1)) + ' N');
}
function autoEye(o, section, f) {
  if (o.task || cap(o)) return 'head';
  if (modern() && ['keyway', 'capture', 'seat', 'clear_lip', 'unlock'].includes(section) && f[3] > 0.05)
    return 'rail';
  if (section.startsWith('handle') || section.includes('sleeve')) return 'slide';
  if (['approach', 'carry', 'clear', 'home'].includes(section) || f[4] > 0.019) return 'bench';
  return f[3] < 0.045 ? 'grasp' : 'slide';
}
function choose(o) {
  if (o === selected) return;
  if (selected) el('events').children[selected.index]?.classList.remove('active');
  selected = o;
  el('action').value = o ? o.index : '';
  if (o) {
    el('events').children[o.index].classList.add('active');
    el('fine').max = o.steps;
    graph(o);
  }
}
function update() {
  const r = trial,
    A = r.operations,
    t = Math.round(at);
  const o = pin ?? A.findLast((o) => o.t <= t && t <= over(o));
  const first = A[0],
    last = A.at(-1);
  choose(o);
  const local = !!o && mode !== 'all',
    end = t >= r.steps;
  el('fixture').hidden = !local;
  el('stage').hidden = local;
  el('graph').hidden = !o;
  el('peak').hidden = !o;
  el('plainLabel').hidden = !local;
  el('gainLabel').hidden = !local || !modern();
  readouts[4]('', '');
  readouts[5]('', '');
  el('seek').value = t;
  el('micro').hidden = !first;
  el('prev').disabled = !first || t <= first.t;
  el('next').disabled = !last || t >= last.t;
  for (const k of ['fine', 'back', 'forth', 'watch']) el(k).disabled = !o;
  set('clock', time(t) + ' / ' + time(r.steps));
  el('event').classList.remove('bad');
  const e = r.events?.findLast((v) => v.t <= t) || {};
  if (o) {
    const tick = t - o.t,
      f = frame(o, tick),
      section = o.phases.findLast((v) => v[0] < tick)?.[1] ?? o.phases[0][1];
    const finished = tick === o.steps,
      bad = finished && o.reason !== 'ok';
    el('fine').value = tick;
    el('back').disabled = tick === 0;
    el('forth').disabled = finished;
    set('part', o.task ? '同一夹爪' : kinds[o.kind] + (r.fault ? ' · ' + zones[r.zone] : ' / ' + o.vessel));
    set('area', o.task ? '通用操作' : r.fault ? '独立工位' : o.station + ' · ' + o.vessel);
    set('verb', ops[o.op] + '　' + time(tick));
    set(
      'event',
      finished ? reasons[o.reason] + (o.unexpected ? ' · ' + o.unexpected : '') : phases[section] || section,
    );
    el('event').classList.toggle('bad', bad);
    if (o.task) utilityRead(o, f);
    else if (cap(o)) {
      readouts[0]('管盖角', n(deg(f[9]), 2) + '°');
      readouts[1]('凸起受力', n(f[21]) + ' N');
      readouts[2](f[22] > 0 ? '挡销' : '盖沿弱侧', n(f[22] > 0 ? f[22] : f[20]) + ' N');
      readouts[3]('扣合状态', f[23] ? '已扣' : '已解扣');
    } else {
      readouts[0]('管套位置', n(f[1] * 1000, 2) + ' mm');
      readouts[1]('手柄夹力', n(f[17]) + ' N');
      readouts[2]('管体夹力', n(f[16]) + ' N');
      readouts[3]('管口高度', n(f[4] * 1000, 2) + ' mm');
    }
    if (modern() && !o.task) {
      if (cap(o)) {
        readouts[4]('扣边两侧', n(f[27], 2) + ' / ' + n(f[28], 2) + ' N');
        readouts[5]('凸起挠度', n(f[30] * 1000, 1) + ' μm');
      } else {
        readouts[4]('台肩', f[31] ? '已入扣' : '未入扣');
        readouts[5]('座合力', n(f[29], 2) + ' N');
      }
    } else if (modern() && o.task) {
      const j = models[o.model].bodies.find((b) => b.name === 'flex').joints;
      readouts[4](
        '凸起挠度',
        n(1000 * data.lever * Math.hypot(...j.map(([, i]) => Math.sin(f[i]))), 1) + ' μm',
      );
    }
    if (modern() && local && el('gain').checked) set('area', el('area').textContent + ' · 变形 ×20');
    el('cursor').setAttribute('d', 'M' + n((tick * 200) / o.steps, 2) + ' 0v54');
    let view = mode === 'auto' ? autoEye(o, section, f) : mode;
    if (view === 'rail' && cap(o)) view = 'bearing';
    if (!o.task && !cap(o) && mode === 'tip' && f[3] < 0.045) view = 'grasp';
    if (!o.task && mode === 'head' && !cap(o)) view = f[3] < 0.045 ? 'grasp' : 'slide';
    if (local)
      redraw = () =>
        insert(f, view, o, bad ? o.unexpected : null, el('plain').checked, el('gain').checked ? 20 : 1);
  } else {
    set('area', e.station || 'MO4　·　三车');
    set('part', '整室　/　' + (e.cart != null ? 'M0' + (e.cart + 1) : '工位'));
    set('verb', end ? (r.status === 'closed' ? '工单已归档' : '异常拦截') : verbs[e.event] || '工单准备');
    set(
      'event',
      end
        ? stopLabel(r)
        : [verbs[e.event], e.vessel || e.code || ''].filter(Boolean).join(' · ') || '工单开始',
    );
    el('event').classList.toggle('bad', end && r.status !== 'closed');
    for (const [i, key] of Object.keys(ops).slice(0, 3).entries())
      readouts[i](
        ops[key],
        A.filter((v) => v.op === key && v.reason === 'ok' && over(v) <= t).length + ' 次',
      );
    readouts[3]('回执', end && r.receipt ? '已核验' : '未归档');
  }
  if (!local) {
    const q = interpolate(clip.frames, t);
    const has = (k) => r.events.some((e) => e.event === k && e.t <= t);
    const lights = [
      has('lock') && !has('permit') ? '运行' : '空闲',
      has('gel_run') && !has('image') ? '运行' : '空闲',
    ];
    redraw = () => stage.draw(q, false, lights);
  }
  redraw();
}
function jumpRoom() {
  el('room').open = true;
  el('room').scrollIntoView();
}
function peak(o, ...fields) {
  const value = (i) => Math.max(...fields.map((field) => frame(o, i)[field]));
  let k = 0;
  for (let i = 1; i <= o.steps; i++) if (value(i) > value(k)) k = i;
  goto(o, o.t + k);
}
function focus(go) {
  const r = trial,
    A = r.operations;
  if (!A.length) return seek(r.steps);
  const a = A[0],
    b = A.at(-1);
  if (r.task) {
    const tick = phase(a, 'confirm') ?? phase(a, 'remove') ?? Math.round(phase(a, 'unload') * 0.64);
    return goto(a, tick);
  }
  if (go === 'drive') return seek((r.events.find((e) => e.event === 'depart')?.t || 0) + 500);
  if (go === 'lid' || (r.fault && b.reason !== 'ok')) return goto(b, over(b));
  if (go === 'capture' || go === 'unlock') {
    const o = go === 'capture' ? a : b;
    const k = phase(o, go),
      j = phase(o, go === 'capture' ? 'seat' : 'lift');
    if (k !== undefined && j !== undefined) {
      goto(o, o.t + Math.round((k + j) / 2));
      return camera('rail');
    }
  }
  if (go === 'lock') {
    const o = A.find((v) => v.op === 'open');
    peak(o, 27, 28);
    return camera('rail');
  }
  if (go === 'flex' || go === 'hard' || go === 'retention' || r.fault === 'load') {
    const o =
      go === 'flex'
        ? A.reduce((b, c) => (c.deflection_mm > b.deflection_mm ? c : b))
        : A.find((v) => v.op === (go === 'retention' ? 'open' : 'close'));
    if (o) {
      peak(o, go === 'flex' ? 30 : 21);
      return camera('tip');
    }
  }
  if (go === 'sleeve') return goto(a, a.t + phase(a, 'insert_sleeve') + 74);
  if (go === 'rack' || go === 'grasp') {
    goto(a, a.t + phase(a, 'lift') + 19);
    if (go === 'rack') camera('rack');
    return;
  }
  if (go === 'return') return goto(b, b.t + phase(b, 'extract_sleeve') + 72);
  if (go === 'seal') {
    const o = A.find((v) => v.kind === 'pcr200' && v.op === 'close');
    return goto(o, o.t + o.snap);
  }
  if (go === 'open' || go === 'pcr' || r.fault) {
    const o = A.find((v) => v.op === 'open' && v.kind === (r.kind || (go === 'pcr' ? 'pcr200' : 'ep15')));
    let k = 0;
    while (k < o.steps && frame(o, k)[9] < 0.7) k++;
    return goto(o, o.t + k);
  }
  seek(0);
}
function fail(e) {
  pause();
  set('failure', '无法加载接触记录。' + e.message);
  console.error(e);
}
const models = {};
const archives = new Map();
function readTracks(source) {
  if (!archives.has(source)) archives.set(source, decode(source.tracks));
  return archives.get(source);
}
let lastGo = '';
async function switchVariant() {
  const key = el('scene').value;
  const variant = el('variant').value;
  pause();
  data = sets[variant];
  ({ rooms, probes, tools } = data);
  scenes();
  const valid = Object.hasOwn(rooms, key) || Object.hasOwn(labels, key) || Object.hasOwn(probes, key);
  const go =
    !modern() && ['capture', 'lock', 'unlock', 'flex'].includes(lastGo)
      ? lastGo === 'flex'
        ? 'hard'
        : 'open'
      : lastGo;
  const seekTo =
    !lastGo && selected
      ? { index: selected.index, position: (at - selected.t) / selected.steps, eye: mode }
      : null;
  await load(valid ? key : 'normal', valid ? go : 'open');
  if (valid && seekTo && variant === el('variant').value) {
    const o = trial.operations[seekTo.index];
    if (o) {
      goto(o, o.t + Math.round(o.steps * seekTo.position));
      if (!el('views').querySelector('[data-eye="' + seekTo.eye + '"]').disabled) camera(seekTo.eye);
    }
  }
}
async function load(key, go = '', live = null) {
  const version = ++id;
  pause();
  set('failure', '');
  el('scene').value = key;
  el('scene').dataset.loaded = '';
  const source = data;
  const c = Object.hasOwn(rooms, key) ? timeline(await unpack(live?.room || rooms[key])) : null;
  if (version !== id) return;
  const tool = tools.find((t) => t.task === key);
  const r = c
    ? c.trial
    : tool
      ? {
          task: key,
          steps: tool.steps,
          operations: [{ ...tool, index: 0, op: key, t: 0, station: '工装', vessel: '试件' }],
        }
      : probes[+key];
  const frames = live ? await decode(live.tracks) : await readTracks(source);
  const nextModels = {};
  await Promise.all(
    [...new Set(r.operations.map((o) => o.model))].map(async (k) => {
      if (live || !models[k]) nextModels[k] = await unpack((live || source).models[k]);
    }),
  );
  if (version !== id) return;
  Object.assign(models, nextModels);
  for (const o of r.operations) {
    const size = frames[o.track]?.length / (o.steps + 1);
    if (!Number.isInteger(size) || (!tool && size !== (modern() ? 32 : 25))) throw Error('轨迹长度不符');
  }
  clip = c;
  trial = r;
  bank = frames;
  selected = null;
  pin = null;
  if (c) {
    stage ??= room(el('stage'), { stations: data.stations, devices: ['T303  热循环', 'G304  成像'] });
    stage.load(c.geometry, r.layout);
    stage.switchView('all');
  }
  el('variant').disabled = !!live;
  el('revert').hidden = !live;
  el('lab').hidden = !canRun || !c || !modern();
  set('running', live ? '本机试跑完成 · 未计入配对统计' : '');
  el('seek').max = r.steps;
  set(
    'record',
    tool ? labels[key] + ' · 0 mm' : (live ? '本机试跑' : c ? '公开工单' : '工位试验') + '　' + r.seed,
  );
  set(
    'note',
    tool
      ? notes[key]
      : c
        ? '整单 ' + time(r.steps) + '　·　' + stopLabel(r) + '　·　' + r.operations.length + ' 次动作'
        : probeName(r) + '　·　' + reasons[r.operations.at(-1).reason] + '　·　开盖耳 / 压盖心等效载荷',
  );
  list(r);
  el('field').value = go === 'lock' ? 'lock' : go === 'flex' ? 'bend' : 'force';
  mode = 'auto';
  for (const b of eyes) {
    b.disabled =
      b.dataset.eye === 'all'
        ? !c
        : b.dataset.eye !== 'auto' &&
          (!r.operations.length ||
            (!!tool && ['rack', 'rail'].includes(b.dataset.eye)) ||
            (b.dataset.eye === 'rail' && !modern()));
    b.setAttribute('aria-pressed', String(b.dataset.eye === 'auto'));
  }
  focus(go || (key === 'lid' ? 'lid' : key === 'normal' ? 'open' : ''));
  el('scene').dataset.loaded = key;
  el('scene').dataset.variant = el('variant').value;
  lastGo = go;
}
function shift(delta) {
  const a = trial.operations,
    o = delta < 0 ? a.findLast((o) => o.t < at) : a.find((o) => o.t > at);
  if (o) goto(o);
}
function shortcut(key) {
  if (key === 'flex') {
    const m = (p) => Math.max(...p.operations.map((o) => o.deflection_mm || 0));
    const candidates = probes.filter((p) => p.fault === 'load');
    const r = candidates.reduce((a, b) => (m(a) >= m(b) ? a : b));
    return load(String(probes.indexOf(r)), key);
  }
  if (Object.hasOwn(labels, key) || /^\d+$/.test(key)) return load(key);
  const which = probes.findIndex(
    (p) =>
      p.fault === key || (key === 'hard' && p.loads[1] === 67) || (key === 'retention' && p.loads[0] === 20),
  );
  if (which !== -1) return load(String(which), key);
  return load(key === 'lid' ? 'lid' : 'normal', key);
}
async function main() {
  insert = rig(el('fixture'), models);
  for (const e of all('#seek,#fine,#action,#back,#forth,#play,#watch,#prev,#next,#end,#peak,#events')) {
    for (const type of ['input', 'click', 'change'])
      e.addEventListener(type, () => {
        lastGo = '';
      });
  }
  for (const b of eyes) b.onclick = () => camera(b.dataset.eye);
  for (const b of all('[data-go]'))
    b.onclick = () => {
      jumpRoom();
      shortcut(b.dataset.go).catch(fail);
    };
  el('scene').onchange = () => load(el('scene').value).catch(fail);
  el('action').onchange = () => {
    const v = el('action').value;
    if (v !== '') goto(trial.operations[Number(v)]);
  };
  el('seek').oninput = () => seek(+el('seek').value);
  el('fine').oninput = () => goto(selected, selected.t + Number(el('fine').value));
  el('plain').onchange = update;
  el('variant').onchange = () => switchVariant().catch(fail);
  el('gain').onchange = update;
  el('play').onclick = () => (playing ? pause() : play());
  el('prev').onclick = () => shift(-1);
  el('next').onclick = () => shift(1);
  el('back').onclick = () => goto(selected, Math.round(at) - 1);
  el('forth').onclick = () => goto(selected, Math.round(at) + 1);
  el('end').onclick = () => seek(trial.steps);
  el('watch').onclick = () => play(selected);
  el('revert').onclick = () => load(el('scene').value).catch(fail);
  el('lab').onsubmit = async (e) => {
    e.preventDefault();
    pause();
    const scene = el('scene').value,
      version = ++id;
    el('run').disabled = true;
    set('running', '正在求解本机工单…');
    try {
      const res = await fetch('simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scene: el('variant').value + '/' + scene, seed: +el('seed').value }),
      });
      if (!res.ok) throw Error('仿真服务未完成本次计算');
      const live = await res.json();
      if (version === id) await load(scene, '', live);
    } catch (e) {
      if (version === id) set('running', e.message);
    } finally {
      el('run').disabled = false;
    }
  };
  const initial = new URLSearchParams(location.search).get('variant');
  if (Object.hasOwn(sets, initial)) {
    data = sets[initial];
    ({ rooms, probes, tools } = data);
    el('variant').value = initial;
    scenes();
  }
  const jumpKey = new URLSearchParams(location.search).get('view');
  if (all('[data-go]').some((b) => b.dataset.go === jumpKey && !b.disabled)) await shortcut(jumpKey);
  else await load('normal', 'open');
  requestAnimationFrame(animate);
  if (location.hash) jump(location.hash);
}
main().catch(fail);

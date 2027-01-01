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
const data = window.PCR02;
const { dt, report, monitor, rooms, pairs, probes } = data;
const kinds = { ep15: 'EP 管', pcr200: 'PCR 管' };
const ops = { place: '抓放定位', open: '开盖', close: '封盖' };
const faults = { normal: '正常', gap: '失抓', offset: '偏位', short: '行程不足', shim: '卡盖' };
const reasons = {
  ok: '通过',
  grip: '失抓停止',
  interference: '孔壁干涉',
  rebound: '回弹停止',
  obstruction: '压盖受阻',
};
const phases = {
  approach: '靠近管壁',
  grasp: '夹指合拢',
  lift: '竖直抬升',
  carry: '带管横移',
  lower: '对孔下降',
  seat: '定位肩落座',
  release: '张开夹指',
  retract: '垂直退爪',
  home: '夹具归位',
  free: '独立支撑',
  secure: '两侧压持',
  located: '定位复核',
  align: '对准盖耳',
  insert: '伸入工具',
  pry: '撬起盖耳',
  press: '压下盖耳',
  block: '升起阻挡销',
  unload: '卸力',
  withdraw: '退出工具',
  park: '工具归位',
  held: '检查开口保持',
  sealed: '检查盖沿接触',
};
const time = (t) => (t * dt).toFixed(3) + ' s';
const stopLabel = (r) => (r.status === 'closed' ? '已归档' : stops[r.status] || r.status);
const over = (o) => o.t + o.steps;
const n = (v, p = 3) => v.toFixed(p);
const phase = (o, k) => o.phases.find((a) => a[1] === k)?.[0];
function group(title, items) {
  const g = add(el('scene'), 'optgroup');
  g.label = title;
  for (const [key, title] of items) g.append(new Option(title, key));
}
group('整室工单 · 与 v1 配对', Object.entries(names));
group(
  '空管机构 · 新样本',
  probes.flatMap((r, i) =>
    r.group === 'fresh' ? [[String(i), kinds[r.kind] + ' · ' + faults[r.fault]]] : [],
  ),
);
group(
  '同一偏位 · 两次记录',
  probes.flatMap((r, i) =>
    r.group === 'fresh' ? [] : [[String(i), r.group === 'original' ? '偏位 · 原始漏判' : '偏位 · 子步复测']],
  ),
);
function reportTables() {
  const means = report.mean_completed_s;
  set(
    'result',
    report.trials +
      ' 张同工单中，两版均有 ' +
      report.closed +
      ' 张归档，' +
      report.held +
      ' 张按预期拦截。归档工单平均从 ' +
      n(means.v1_s) +
      ' 秒增加到 ' +
      n(means.v2_s) +
      ' 秒。',
  );
  for (const [key, name] of Object.entries(names)) {
    const a = pairs.filter((p) => p.scene === key),
      r = a[0],
      avg = (k) => n(a.reduce((s, p) => s + Number(p[k]), 0) / a.length);
    row('paired', [
      name,
      r.v2 === 'closed' ? '归档' : '拦截',
      ...['v1_s', 'v2_s', 'delta_s'].map(avg),
      ['placed', 'opened', 'closed']
        .map((k) => {
          const v = a.map((p) => +p[k]);
          return Math.min(...v) === Math.max(...v) ? v[0] : Math.min(...v) + '–' + Math.max(...v);
        })
        .join(' / '),
    ]);
  }
  set(
    'finding',
    '原 ' +
      report.probes +
      ' 组机构试验中有 ' +
      report.probe_failed +
      ' 组漏判。EP 管在第 819 个周期的第 2 个子步碰壁，第 3 个子步失去一侧接触。增加子步监测后，原样本通过 ' +
      (monitor.repeat.count - monitor.repeat.failed) +
      ' / ' +
      monitor.repeat.count +
      ' 组，新样本通过 ' +
      (monitor.fresh.count - monitor.fresh.failed) +
      ' / ' +
      monitor.fresh.count +
      ' 组。每组都核对了停止原因或完整动作。',
  );
}
reportTables();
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
  archive,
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
const readouts = Array.from({ length: 4 }, () => {
  const box = add(el('instant'), 'div');
  const label = add(box, 'span'),
    value = add(box, 'b');
  return (a, b) => {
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
function graph(o) {
  const values = bank[o.track],
    place = o.op === 'place';
  const count = o.steps;
  let d = '',
    max = place ? o.peak_jaw : 115;
  for (let i = 0; i <= count; i++) {
    let v = place ? values[i * 26 + 20] : (values[i * 26 + 8] * 180) / Math.PI;
    d += (i ? 'L' : 'M') + n((i * 200) / count, 2) + ' ' + n(52 - (48 * v) / (max || 1), 2);
  }
  el('curve').setAttribute('d', d);
  set('curveName', place ? '弱侧夹力 / N' : '管盖角度 / °');
}
function list(r) {
  const A = r.operations,
    counts = Object.keys(ops).map((key) => A.filter((o) => o.op === key && o.reason === 'ok').length);
  set(
    'counts',
    A.length
      ? '共记录 ' +
          A.length +
          ' 次动作。通过 ' +
          counts[0] +
          ' 次抓放、' +
          counts[1] +
          ' 次开盖和 ' +
          counts[2] +
          ' 次封盖。'
      : '工单在取管之前停止，没有单管记录。',
  );
  el('events').replaceChildren();
  el('list').hidden = !A.length;
  option('action', [
    ['', '转到单管动作'],
    ...A.map((o, i) => [
      String(i),
      i + 1 + '　' + (r.fault ? kinds[o.kind] : o.vessel) + ' · ' + ops[o.op] + '　' + time(o.t),
    ]),
  ]);
  for (const o of A) {
    const tr = add(el('events'), 'tr');
    const jump = add(add(tr, 'td'), 'button', n(o.t * dt));
    jump.className = 'link';
    jump.onclick = () => {
      goto(o);
      jumpRoom();
    };
    const ok = o.reason === 'ok';
    const measured = !ok
      ? o.op === 'place'
        ? n(o.xy) + ' mm'
        : n(o.angle) + '°'
      : o.op === 'place'
        ? n(o.free_xy) + ' mm'
        : n(o.held_min ?? o.sealed_max) + '°';
    for (const value of [
      r.fault ? kinds[o.kind] : o.vessel,
      r.fault ? '机构' : o.station,
      ops[o.op],
      n(o.steps * dt),
      measured,
      reasons[o.reason] || o.reason,
    ])
      add(tr, 'td', value);
    if (!ok) tr.classList.add('bad');
  }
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
  el('plainLabel').hidden = !local;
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
      source = bank[o.track],
      f = source.subarray(tick * 26, tick * 26 + 26);
    const section = o.phases.findLast((v) => v[0] < tick)?.[1] ?? o.phases[0][1],
      finished = tick === o.steps,
      bad = finished && o.reason !== 'ok';
    const place = o.op === 'place';
    el('fine').value = tick;
    el('back').disabled = tick === 0;
    el('forth').disabled = finished;
    set('part', kinds[o.kind] + (r.fault ? '　·　机构测试' : '　/　' + o.vessel));
    set('area', r.fault ? '独立工位' : o.station + '　·　' + o.vessel);
    set('verb', ops[o.op] + '　' + time(tick));
    set(
      'event',
      bad
        ? reasons[o.reason] +
            (o.first_contact
              ? ' · 第 ' + o.first_contact.substep + ' 子步触壁'
              : o.reason === 'obstruction'
                ? ' · 禁止移交'
                : '')
        : finished
          ? '已通过 · ' + ops[o.op]
          : phases[section],
    );
    el('event').classList.toggle('bad', bad);
    const angle = (f[8] * 180) / Math.PI;
    const [x, y] = data.spec.travel.to;
    const xy = Math.hypot(f[1] * 1000 - x, f[2] * 1000 - y);
    readouts[0](place ? '弱侧夹力' : '盖角', place ? n(f[20]) + ' N' : n(angle, 2) + '°');
    readouts[1](place ? '距目标中心' : '工具接触力', place ? n(xy) + ' mm' : n(f[24]) + ' N');
    readouts[2](place ? '支撑力' : '盖沿弱侧', n(f[place ? 23 : 22]) + ' N');
    readouts[3](
      place ? '管口基准 Z' : f[25] > 0 ? '挡销受力' : '压持弱侧',
      place ? n(f[3] * 1000, 2) + ' mm' : n(f[f[25] > 0 ? 25 : 21]) + ' N',
    );
    el('cursor').setAttribute('d', 'M' + n((tick * 200) / o.steps, 2) + ' 0v54');
    if (local) {
      let view = mode;
      if (mode === 'auto') {
        view = place ? 'bench' : 'cover';
        if (section === 'grasp' || (section === 'lift' && f[3] < 0.006)) view = 'grasp';
        if (['free', 'secure', 'located'].includes(section)) view = 'socket';
      }
      redraw = () => insert(f, view, o.kind, bad ? o.unexpected : null, el('plain').checked);
    }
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
    for (const [i, key] of Object.keys(ops).entries())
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
function focus(go) {
  const r = trial,
    A = r.operations;
  if (!A.length) {
    seek(0);
    return;
  }
  if (go === 'drive') {
    seek(r.events.find((e) => e.event === 'depart')?.t + 500 || 0);
    return;
  }
  if (go === 'grasp' || go === 'release') {
    const o = A[0];
    goto(o, o.t + phase(o, go === 'release' ? 'free' : 'lift') + (go === 'release' ? 15 : 10));

    return;
  }
  if (go === 'seal') {
    const o = A.find((v) => v.kind === 'pcr200' && v.op === 'close');
    goto(o, o.t + phase(o, 'sealed') + 20);
    return;
  }
  if (go === 'start' || go === 'open') {
    const o = A.find((v) => v.op === 'open' && v.kind === (go === 'open' ? 'pcr200' : 'ep15'));
    const f = bank[o.track];
    let k = 0;
    while (k < o.steps && f[k * 26 + 8] < 0.75) k++;
    goto(o, o.t + k);
    return;
  }
  if (go === 'lid' || (r.fault && r.fault !== 'normal')) {
    goto(A.at(-1), r.steps);
    return;
  }
  seek(0);
}
function fail(e) {
  pause();
  set('failure', '无法加载接触记录。' + e.message);
  console.error(e);
}
async function load(key, go = '', live = null) {
  const version = ++id;
  pause();
  set('failure', '');
  el('scene').value = key;
  const roomRun = Object.hasOwn(rooms, key);
  const c = roomRun ? timeline(await unpack(live?.room || rooms[key])) : null;
  const r = c ? c.trial : probes[+key];
  const frames = live ? await decode(live.tracks) : archive;
  if (version !== id) return;
  for (const o of r.operations)
    if (frames[o.track]?.length !== (o.steps + 1) * 26) throw Error('轨迹长度不符');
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
  el('lab').hidden = !canRun || !c;
  el('running').textContent = live ? '新工单已完成 · 不计入配对统计' : '';
  el('seek').max = r.steps;
  el('scene').dataset.loaded = key;
  set('record', (live ? '本机试跑' : c ? '公开工单' : '空管测试') + '　' + r.seed);
  set(
    'note',
    c
      ? r.scene === 'lid'
        ? 'P3 压盖时受阻。P4 保持打开，未启动仪器。'
        : r.scene === 'cold'
          ? '冷链核验未通过，取管前已停机。'
          : '整单 ' + time(r.steps) + '　·　' + stopLabel(r) + '　·　' + r.operations.length + ' 次单管动作'
      : r.group === 'original'
        ? '最初漏判 · 第 819 个周期结束时弱侧夹力消失，2 ms 读数漏掉了碰壁。'
        : r.group === 'repeat'
          ? '同一偏位 · 第 819 个周期第 2 个子步看到右侧孔壁接触，周期末立即停止。'
          : '新偏差样本 · ' +
            kinds[r.kind] +
            ' · ' +
            faults[r.fault] +
            '　/　' +
            reasons[r.operations.at(-1).reason],
  );
  list(r);
  mode = 'auto';
  for (const b of eyes) {
    b.disabled = b.dataset.eye === 'all' ? !c : b.dataset.eye !== 'auto' && !r.operations.length;
    b.setAttribute('aria-pressed', String(b.dataset.eye === 'auto'));
  }
  focus(go || (key === 'lid' ? 'lid' : key === 'normal' ? 'start' : ''));
}
function shift(delta) {
  const a = trial.operations;
  const o = delta < 0 ? a.findLast((o) => o.t < at) : a.find((o) => o.t > at);
  if (o) goto(o);
}
function shortcut(key) {
  const target =
    key === 'original' || key === 'offset'
      ? String(probes.findIndex((p) => p.group === (key === 'original' ? 'original' : 'repeat')))
      : key === 'lid'
        ? 'lid'
        : 'normal';
  return load(target, key);
}
async function main() {
  insert = rig(el('fixture'), data);
  archive = await decode(data.tracks);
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
  el('play').onclick = () => (playing ? pause() : play());
  el('prev').onclick = () => shift(-1);
  el('next').onclick = () => shift(1);
  el('back').onclick = () => goto(selected, Math.round(at) - 1);
  el('forth').onclick = () => goto(selected, Math.round(at) + 1);
  el('end').onclick = () => seek(trial.steps);
  el('watch').onclick = () => play(selected);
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
        body: JSON.stringify({ scene, seed: +el('seed').value }),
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
  const jumpKey = new URLSearchParams(location.search).get('view');
  if (all('[data-go]').some((b) => b.dataset.go === jumpKey)) await shortcut(jumpKey);
  else await load('normal', 'start');
  requestAnimationFrame(animate);
  if (location.hash) jump(location.hash);
}
main().catch(fail);

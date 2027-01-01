import { room } from '../../mobile_order/v4/scene.mjs';
import { rig } from '../v5/rig.mjs';
const $ = (id) => document.getElementById(id),
  all = (q) => Array.from(document.querySelectorAll(q)),
  text = (id, s) => ($(id).textContent = s);
const data = window.PCR06,
  online =
    location.protocol === 'http:' &&
    location.hostname === '127.0.0.1' &&
    location.pathname.endsWith('/v6/index.html');
const listing = data.items.filter((x) => online || x.offline);
const names = {
  public: 'v6 同单',
  independent: 'v6 独立',
  development: '开发试跑',
  v5: 'v5 基线',
  live: '本机试跑',
  back: '背筋',
  round: '圆头',
  ep15: 'EP',
  pcr200: '薄壁',
  probes: '工位核验',
  trials: '整室工单',
  shift: '工装与轴',
  drive: '驱动响应',
  wear: '预磨损',
  repeat: '连续开合',
  aging: '累积磨损',
  corners: '公差角点',
  utility: '通用工装',
  normal: '正常',
  restart: '重启',
  cold: '未核验',
  wrong_stock: '库存错件',
  missing_tip: '缺件',
  wrong_tube: '身份不符',
  lid: '合盖受阻',
  no_permit: '缺许可',
  swap_lane: '位置错配',
  weak_control: '对照异常',
  wrong_ack: '回执不符',
  load: '加载',
  jam: '卡轨',
  miss: '撬空',
  gap: '宽夹距',
  tight: '紧排',
  narrow: '窄排',
  short: '开度不足',
  offset: '错位',
  unlocked: '缺扣',
  shim: '阻挡',
  loss: '信号丢失',
  lag: '超时',
  middle: '中间',
  corner: '角位',
  edge: '边位',
  nominal: '名义',
  loose: '松配',
  mixed: '混合',
  fresh: '历史扩展',
  limits: '公差极值',
  blind: '基准缺失',
  late: '基准过期',
  axis_loss: '轴信号缺失',
  place: '装套与入槽',
  open: '撬开',
  close: '压合',
  return: '归还与退套',
  panel: '滑动面板',
  under: '下夹',
  top: '上夹',
  toe: '侧托',
  ring: '提环',
  cover: '掀盖',
  twist: '旋盖',
  button: '按键',
  engage: '伸入',
  touch: '接触',
  pry: '撬开',
  press: '压合',
  unload: '卸力',
  held: '开盖保持',
  sealed: '合盖保持',
  align: '对准',
  approach: '靠近',
  exit: '退出',
  retreat: '回撤',
  insert_sleeve: '装套',
  extract_sleeve: '退套',
  release: '松夹',
  home: '回原位',
  sleeve_rest: '管套静置',
  seat: '座合',
  obstruct: '阻挡销',
  free: '松开静置',
  capture: '入扣',
  rest: '静置',
  lift: '提升',
  lower: '下降',
  carry: '搬运',
  handle_align: '手柄对准',
  handle_up: '提起',
  handle_grip: '夹住手柄',
  handle_down: '下降',
  handle_release: '释放手柄',
  grasp: '夹取',
  withdraw: '退出',
  clear: '避让',
  descend: '下降',
  keyway: '入槽',
  clear_lip: '让位',
  unlock: '退出扣边',
  ok: '完成',
  encoder: '轴位置拦截',
  datum: '基准拦截',
  no_contact: '无接触',
  interference: '机械干涉',
  overload: '过载',
  obstruction: '阻挡停机',
  rebound: '回弹',
  stale: '读数过期',
  retention: '保持失效',
  grip: '失抓',
  closed: '归档',
};
const label = (k) => names[k] || k;
const fmt = (v, n = 2) => (Number.isFinite(v) ? v.toFixed(n) : '—');
const choices = (id, a, selected) => {
  const e = $(id);
  e.replaceChildren(...a.map(([k, v]) => new Option(v, k)));
  if (selected != null && a.some(([k]) => k == selected)) e.value = selected;
};
const unique = (a, k) => [...new Set(a.map((x) => x[k]))].map((x) => [x, label(x)]);
const details = all('main>details'),
  small = matchMedia('(max-width:960px)');
function menu(show) {
  document.body.classList.toggle('hide', !show);
  $('menu').setAttribute('aria-expanded', show);
}
$('menu').onclick = () => menu(document.body.classList.contains('hide'));
menu(!small.matches);
small.onchange = () => menu(!small.matches);
function fold() {
  text('toggle', details.some((d) => d.open) ? '收起全部' : '展开全部');
}
$('toggle').onclick = () => {
  const open = !details.some((d) => d.open);
  details.forEach((d) => (d.open = open));
  fold();
};
for (const d of details) d.ontoggle = fold;
for (const link of all('nav a'))
  link.onclick = () => {
    $(link.hash.slice(1)).open = true;
    if (small.matches) menu(false);
  };
function jump(id) {
  $(id).open = true;
  $(id).scrollIntoView({ block: 'start' });
}
function mark() {
  const d = details.filter((e) => e.getBoundingClientRect().top < 120).at(-1) || details[0];
  for (const a of all('nav a')) a.classList.toggle('active', a.hash === '#' + d.id);
}
addEventListener('scroll', mark, { passive: true });
mark();
if (details.includes($(location.hash.slice(1)))) jump(location.hash.slice(1));
function describe(x) {
  const k = label(x.kind),
    pair = x.loads?.join(' / ') + ' N',
    warn = x.error ? ' · 未通过' : '';
  if (x.task) return label(x.task) + ' · ' + x.shift_mm + ' mm';
  if (x.scene) return label(x.scene) + ' · ' + x.seed;
  if (x.label === 'shift')
    return (
      k +
      ' · ' +
      (x.slip
        ? '途中 X ' + x.slip[0] + ' mm'
        : x.pose
          ? '安装 ' + x.pose.slice(0, 3).join(', ') + ' mm  ' + x.pose[3] + '°'
          : label(x.channel)) +
      warn
    );
  if (x.label === 'drive') return k + ' · ' + x.hz + ' Hz · ' + pair + warn;
  if (x.label === 'wear') return k + ' · ' + x.wear * 1000 + ' μm · ' + pair + warn;
  if (x.label === 'corners')
    return (
      k +
      ' · ' +
      Object.values(x.raw)
        .map((y) => (y > 0 ? '＋' : '−'))
        .join('') +
      ' · ' +
      x.delay_ms +
      ' ms' +
      warn
    );
  if (['repeat', 'aging'].includes(x.label)) return k + ' · ' + pair + warn;
  const condition = x.group === 'paired' ? label(x.zone) : label(x.fit_name) + ' ' + x.delay_ms + ' ms';
  return k + ' · ' + label(x.fault) + ' · ' + pair + ' · ' + condition + ' · ' + x.seed + warn;
}
function fail(e) {
  $('playback').setAttribute('aria-busy', 'false');
  $('error').hidden = false;
  text('error', '加载失败 · ' + e.message);
  text('source', '请重新选择工况');
  console.error(e);
}
let offlineQueue = Promise.resolve();
let selection,
  trial,
  world,
  tracks,
  view = 'auto',
  t = 0,
  playing = false,
  token = 0,
  lastTime = 0,
  op,
  draw,
  stage,
  models = {},
  localVariant;
const render = rig($('fixture'), models);
const groupOf = (x) => (x.label !== 'probes' ? x.label : x.group === 'paired' ? 'probes' : x.group);
Object.assign(names, { negative: '缺扣反例', outage: '测力中断', mixed: '混合公差', limits: '公差与延迟' });
choices('phase', unique(listing, 'version'));
function choose(want) {
  let xs = listing.filter((x) => x.version === $('phase').value && x.v === $('variant').value);
  const wanted = want ? groupOf(want) : $('group').value;
  choices(
    'group',
    [...new Set(xs.map(groupOf))].map((k) => [k, label(k)]),
    wanted,
  );
  xs = xs.filter((x) => groupOf(x) === $('group').value);
  const best =
    want || xs.find((x) => x.loads?.[0] === 13 && x.kind === 'ep15' && x.fault === 'load') || xs[0];
  choices(
    'case',
    xs.map((x) => [x.id, describe(x)]),
    best.id,
  );
  load(listing.find((x) => x.id === $('case').value)).catch(fail);
}
function go(x) {
  if (!x) return;
  $('variant').value = x.v;
  $('phase').value = x.version;
  choose(x);
  jump('playback');
}
for (const key of ['phase', 'variant', 'group', 'case'])
  $(key).onchange = () => {
    const xs = listing.filter((x) => x.version === $('phase').value && x.v === $('variant').value);
    const prev = selection?.id?.split('/').slice(2).join('/');
    const x =
      key === 'case'
        ? xs.find((x) => x.id === $('case').value)
        : key === 'group'
          ? null
          : xs.find((x) => x.id.split('/').slice(2).join('/') === prev);
    choose(x);
  };
const buttons = all('[data-jump]');
function findJump(k) {
  return listing.find(
    (x) =>
      x.v === $('variant').value &&
      ((x.slip && k === 'slip') || (x.fault === k && k !== 'normal') || x.label === k || x.scene === k),
  );
}
for (const b of buttons) {
  b.hidden = !findJump(b.dataset.jump);
  b.onclick = () => go(findJump(b.dataset.jump));
}
async function bytes(encoded) {
  const a = Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0));
  return new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('gzip')));
}
async function request(x) {
  if (online) {
    const res = await fetch('trace/' + x.id);
    if (res.ok) return res.json();
    if (!x.offline) throw Error('归档不可用');
  }
  const acquire = offlineQueue.then(async () => {
    if (localVariant !== x.v) {
      await new Promise((resolve, reject) => {
        const s = document.createElement('script');
        s.src = x.v + '.js';
        s.onload = resolve;
        s.onerror = () => reject(Error('找不到离线样本'));
        document.head.append(s);
      });
      localVariant = x.v;
    }
    const archive = window.localRuns;
    return { ...archive, ...archive.cases[x.id] };
  });
  offlineQueue = acquire.then(
    () => {},
    () => {},
  );
  return acquire;
}
function pause() {
  playing = false;
  t = Math.floor(t);
  text('play', '播放');
}
function seek(n) {
  pause();
  t = Math.max(0, Math.min(Math.round(n), trial.steps));
  paint();
}
function peak(o) {
  const a = tracks[o.track],
    col = o.task ? o.columns - 1 : o.op === 'place' || o.op === 'return' ? 16 : 21;
  let best = 0;
  for (let i = 1; i <= o.steps; i++) if (a[i * o.columns + col] > a[best * o.columns + col]) best = i;
  return o.t + (best || Math.floor(0.5 * o.steps));
}
function eye(v) {
  view = v;
  t = Math.floor(t);
  for (const b of all('[data-view]')) b.classList.toggle('active', b.dataset.view === v);
  if (trial) paint();
}
for (const b of all('[data-view]')) b.onclick = () => eye(b.dataset.view);
async function load(x, provided) {
  const current = ++token;
  pause();
  $('error').hidden = true;
  text('source', '读取轨迹…');
  $('playback').setAttribute('aria-busy', 'true');
  const pkg = provided || (await request(x));
  const c = pkg.room ? await (await bytes(pkg.room)).json() : null;
  const r = c ? c.trial : pkg.trial;
  const bank = {};
  await Promise.all(
    [...new Set(r.operations.map((o) => o.track))].map(async (key) => {
      bank[key] = new Float32Array(await (await bytes(pkg.tracks[key])).arrayBuffer());
    }),
  );
  if (current !== token) return;

  Object.assign(models, pkg.models);
  if (c) {
    const sum = c.frames[0].map(() => 0);
    c.frames = c.frames.map((row) => {
      row.forEach((v, i) => (sum[i] += v));
      return [sum[0], sum.slice(1).map((q) => q / 1e6)];
    });
    stage ??= room($('room'), { stations: data.stations, devices: ['T303  热循环', 'G304  成像'] });
    stage.load(c.geometry, r.layout);
    stage.switchView('all');
  }
  selection = x;
  trial = r;
  world = c;
  tracks = bank;
  op = null;
  const ops = r.operations,
    last = ops.at(-1),
    guard = ops.find((o) => o.guard?.verdict && o.guard.verdict !== 'ok');
  const stop = r.stop?.reason || guard?.guard.verdict || last?.reason;
  const target =
    guard ||
    (last?.reason !== 'ok' ? last : null) ||
    (x.label === 'aging' ? ops.findLast((o) => o.op === 'close') : ops.find((o) => o.op === 'close')) ||
    ops[0];
  const material = ops.every((o) => o.strength_ok && o.fatigue_ok);
  const msg = r.status
    ? r.status === 'closed'
      ? '已归档'
      : '工单拦截 · ' + r.status
    : r.stop
      ? '动作前拒绝 · ' + (stop === 'wear' ? '达到磨损更换线' : label(stop))
      : label(stop) +
        (last?.unexpected ? ' · ' + last.unexpected : '') +
        (r.checks.length ? ' · 未通过 ' + r.checks.join(' / ') : stop !== 'ok' ? ' · 符合预期' : '');
  text(
    'verdict',
    msg +
      '　' +
      (r.raw
        ? '半径、顶面、肩宽、侧壁、导轨偏差 ' +
          Object.values(r.raw)
            .map((a) => a * 1000)
            .join(' / ') +
          ' μm　'
        : '') +
      (ops.some((o) => o.stress_MPa)
        ? '截面峰值 ' +
          fmt(Math.max(...ops.map((o) => o.stress_MPa))) +
          ' MPa · ' +
          (material ? '材料筛查通过' : '材料筛查未通过')
        : '') +
      (r.count
        ? '　已完成 ' +
          ops.filter((o) => o.op === 'close' && o.reason === 'ok').length +
          ' / ' +
          r.count +
          ' 轮'
        : ''),
  );
  $('verdict').classList.toggle('bad', !!r.checks.length || !material);
  text('source', label(x.version) + ' · ' + label(x.v) + ' · ' + (r.seed ?? '固定工装'));
  $('seek').max = r.steps;
  $('revert').hidden = !provided;
  $('action').disabled = !ops.length;
  choices('action', [
    ['', '选择动作'],
    ...ops.map((o, i) => [
      i,
      i + 1 + '　' + (o.vessel || '') + ' ' + label(o.op) + ' · ' + fmt(o.t * 0.002, 3) + ' s',
    ]),
  ]);
  for (const id of ['play', 'stepBack', 'stepNext', 'end', 'seek', 'speed']) $(id).disabled = !r.steps;
  for (const b of all('[data-view]')) b.disabled = b.dataset.view === 'all' ? !c : !ops.length && !r.stop;
  $('gain').disabled = !!r.stop;
  $('plain').disabled = !!r.stop;
  t = guard
    ? guard.t + guard.steps
    : last?.reason !== 'ok' && last
      ? last.t + last.steps
      : target
        ? peak(target)
        : 0;
  eye(!ops.length && c ? 'all' : 'auto');
  $('playback').setAttribute('aria-busy', 'false');
}
function pose(f) {
  if (f.length !== 54) return f;
  const a = Array.from(f.subarray(0, 53));
  a.push(Math.sqrt(1 - f[53] ** 2), 0, 0, f[53]);
  return a;
}
function signals(entries) {
  const host = $('signals');
  if (host.childElementCount !== entries.length) {
    host.replaceChildren(
      ...entries.map(() => {
        const d = document.createElement('div');
        d.append(document.createElement('span'), document.createElement('strong'));
        return d;
      }),
    );
  }
  entries.forEach(([k, v], i) => {
    const row = host.children[i];
    row.firstChild.textContent = k;
    row.lastChild.textContent = v;
  });
}
function chart() {
  if (!op) return;
  const [a, b, mul] = String($('field').value).split(',').map(Number),
    arr = tracks[op.track],
    idx = (i) => i * op.columns;
  const vals = (col) => Array.from({ length: op.steps + 1 }, (_, i) => arr[idx(i) + col] * mul);
  const p = vals(a),
    q = b >= 0 ? vals(b) : [];
  let lo = Math.min(...p, ...q),
    hi = Math.max(...p, ...q);
  const path = (vs) =>
    vs
      .map(
        (v, i) =>
          (i ? 'L' : 'M') +
          fmt((i * 282) / op.steps + 1, 2) +
          ' ' +
          fmt(85 - (74 * (v - lo)) / Math.max(hi - lo, 0.00001), 2),
      )
      .join('');
  $('line1').setAttribute('d', path(p));
  $('line2').setAttribute('d', path(q));
  text(
    'range',
    fmt(lo, 3) +
      ' – ' +
      fmt(hi, 3) +
      '　·　' +
      fmt(op.steps * 2, 0) +
      ' ms' +
      (b >= 0 ? '　·　红线为后者' : ''),
  );
}
$('field').onchange = chart;
$('plot').onclick = (e) => {
  if (op) {
    const b = $('plot').getBoundingClientRect();
    seek(op.t + op.steps * Math.max(0, Math.min(1, (e.clientX - b.left) / b.width)));
  }
};
function selectOp(o) {
  if (o === op) return;
  op = o;
  $('action').value = o ? String(o.index) : '';
  $('curve').hidden = !o;
  $('contact').disabled = !o;
  $('axis').disabled = !o?.guard;
  if (!o) return;
  const fields = o.task
    ? [
        [[o.columns - 1, -1, 1], '端部力 / N'],
        [[o.columns - 3, o.columns - 2, 1], '夹持左右 / N'],
      ]
    : [
        [[21, 32, 1], '接触力与读数 / N'],
        [[36, -1, 1], '截面应力 / MPa'],
        [[30, -1, 1000], '凸起挠度 / μm'],
        [[16, 17, 1], '夹持与手柄 / N'],
        [[27, 28, 1], '两侧扣边 / N'],
        [[29, -1, 1], '座合力 / N'],
      ];
  if (o.columns === 54)
    fields.push(
      [[40, 44, 1000], 'Z 指令与滤波 / mm'],
      [[44, 13, 1000], 'Z 滤波与位置 / mm'],
      [[38, 11, 1000], 'X 指令与位置 / mm'],
      [[48, -1, 1], 'Z 轴输出 / N'],
      [[50, -1, 1000], '工装 X / mm'],
    );
  const k =
    o.task && ['top', 'toe', 'under', 'twist'].includes(o.task)
      ? 1
      : ['place', 'return'].includes(o.op)
        ? 3
        : 0;
  choices(
    'field',
    fields.map(([k, v]) => [k.join(','), v]),
    fields[k][0].join(','),
  );
  chart();
}
function interpolate(frames, t) {
  let l = 0,
    h = frames.length;
  while (l + 1 < h) {
    const m = (l + h) >> 1;
    if (frames[m][0] <= t) l = m;
    else h = m;
  }
  const [a, q] = frames[l];
  if (h === frames.length) return q;
  const [b, r] = frames[h];
  return q.map((x, i) => x + ((r[i] - x) * (t - a)) / (b - a));
}
function paint() {
  const r = trial,
    o = r.operations.findLast((a) => a.t <= t && t <= a.t + a.steps);
  const local = !world || (o && view !== 'all');
  $('room').hidden = !!local;
  $('fixture').hidden = !local;
  $('seek').value = t;
  text('clock', fmt(t * 0.002, 3) + ' / ' + fmt(r.steps * 0.002, 3) + ' s');
  selectOp(local ? o : null);
  $('curve').hidden = !op;
  $('axis').disabled = !op?.guard;
  $('contact').disabled = !op;
  let stageName = '';
  if (!local) {
    const q = interpolate(world.frames, t);
    const has = (k) => r.events.some((e) => e.event === k && e.t <= t);
    const lights = [
      has('lock') && !has('permit') ? '运行' : '空闲',
      has('gel_run') && !has('image') ? '运行' : '空闲',
    ];
    draw = () => stage.draw(q, false, lights);
    text('scope', '整室时钟');
    text('verb', label(r.scene));
    text('flag', '三车');
    stageName = r.events.findLast((e) => e.t <= t)?.event || '开始';
    signals([
      ['局部动作', r.operations.filter((a) => a.t + a.steps <= t).length + ' / ' + r.operations.length],
      ['交接次数', r.moves.filter((m) => m.t <= t).length],
      ['T303', lights[0]],
      ['G304', lights[1]],
      ['归档', r.receipt && t === r.steps ? '已核验' : '未确认'],
    ]);
  } else if (r.stop) {
    const f = pose(Float32Array.from(r.parked)),
      d = r.stop.reference;
    draw = () =>
      render(f, view === 'auto' ? 'slide' : view, { kind: r.kind, model: r.snapshot }, '', false, 1);
    text('scope', '静止快照');
    text('verb', '动作前拒绝');
    text('flag', '0 ms');
    stageName = '未下发运动指令';
    signals([
      ['原因', r.stop.reason === 'wear' ? '磨损超限' : '基准无效'],
      ['基准 X', fmt(d.pose?.[0], 3) + ' mm'],
      ['读数年龄', d.age_ms + ' ms'],
      ['磨损', fmt(r.stop.depth_mm * 1000, 1) + ' μm'],
      ['指令行程', '0 mm'],
    ]);
  } else if (o) {
    const i = t - o.t,
      z = i * o.columns,
      f = tracks[o.track].subarray(z, z + o.columns),
      g = o.guard;
    const phase = o.phases.findLast((p) => p[0] < i)?.[1] || o.phases[0]?.[1];
    stageName = label(phase);
    if (i === o.steps && o.reason !== 'ok') stageName = label(o.reason);
    let camera = 'head';
    if (o.op === 'place' || o.op === 'return')
      camera =
        phase?.includes('handle') || phase?.includes('sleeve')
          ? 'slide'
          : f[4] > 0.018
            ? 'bench'
            : f[3] < 0.05
              ? 'grasp'
              : 'rail';
    const pos = pose(f),
      which = view === 'auto' ? camera : view;
    const pair = i === o.steps ? o.unexpected : null,
      plain = $('plain').checked,
      gain = $('gain').checked ? 20 : 1;
    draw = () => render(pos, which, o, pair, plain, gain);
    text('scope', o.task ? '通用工装' : label(o.kind) + ' · ' + (o.index + 1) + ' / ' + r.operations.length);
    text('flag', o.pole_hz ? o.pole_hz + ' Hz' : selection.version === 'v5' ? 'v5' : '');
    text('verb', label(o.op) + (r.count ? '　' + Math.min(r.count, Math.ceil(o.index / 2)) + ' 轮' : ''));
    const ready = g && i * 32 >= g.at;
    if (ready && g.verdict !== 'ok') stageName = label(g.verdict);
    if (o.task)
      signals([
        ['峰值', fmt(o.peak_N) + ' N'],
        ['端部', fmt(f.at(-1)) + ' N'],
        ['左夹指', fmt(f.at(-3)) + ' N'],
        ['右夹指', fmt(f.at(-2)) + ' N'],
        ['终值', fmt(o.value) + ' ' + o.unit],
      ]);
    else
      signals([
        ['凸起接触', fmt(f[21]) + ' N'],
        ['截面应力', fmt(f[36], 1) + ' MPa'],
        [
          'X 轴核验',
          g
            ? ready
              ? g.x_mm == null
                ? '无读数'
                : fmt(g.x_mm, 2) + ' mm'
              : '待到达'
            : fmt(f[11] * 1000, 2) + ' mm',
        ],
        ['工装 X', f.length === 54 ? fmt(f[50] * 1000, 3) + ' mm' : '未采集'],
        ['Z 轴位置', fmt(f[13] * 1000, 3) + ' mm'],
        [
          f.length === 54 ? '磨损深度' : '凸起挠度',
          fmt(f.length === 54 ? o.wear_mm * 1000 : f[30] * 1000, 2) + ' μm',
        ],
      ]);
    const x = 1 + (282 * i) / o.steps;
    for (const k of ['x1', 'x2']) $('cursor').setAttribute(k, x);
  }
  text('stage', stageName);
  draw?.();
}
function tick(now) {
  if (playing) {
    t = Math.min(trial.steps, t + (Math.min(now - lastTime, 100) * parseFloat($('speed').value)) / 2);
    lastTime = now;
    const precise = t;
    t = Math.floor(t);
    paint();
    t = precise;
    if (t === trial.steps) pause();
  } else draw?.();
  requestAnimationFrame(tick);
}
$('play').onclick = () => {
  if (playing) return pause();
  if (t >= trial.steps) t = 0;
  lastTime = performance.now();
  playing = true;
  text('play', '暂停');
};
$('seek').oninput = () => seek(+$('seek').value);
$('stepBack').onclick = () => seek(t - 1);
$('stepNext').onclick = () => seek(t + 1);
$('end').onclick = () => seek(trial.steps);
$('action').onchange = () => {
  if ($('action').value !== '') {
    if (view === 'all') eye('auto');
    seek(trial.operations[+$('action').value].t);
  }
};
$('axis').onclick = () => seek(op.t + op.guard.at / 32);
$('contact').onclick = () => seek(peak(op));
$('plain').onchange = $('gain').onchange = () => {
  if (trial) seek(t);
};
function row(id, values) {
  const r = document.createElement('tr');
  for (const v of values) {
    const td = document.createElement('td');
    td.append(v);
    r.append(td);
  }
  $(id).append(r);
}
function tables() {
  const results = data.results;
  if (!results.public) return;
  for (const p of ['v5', 'public', 'independent'])
    for (const v of ['back', 'round']) {
      const m = results[p][v],
        q = m.trials;
      row('comparison', [
        label(p) + ' · ' + label(v),
        q.closed + ' / ' + q.held,
        fmt(q.mean_s, 3),
        m.all_checks + ' / ' + m.n,
        m.design.joint + ' / ' + m.design.n,
        m.corners.joint + ' / ' + m.corners.n,
        fmt(m.design.max_MPa),
      ]);
    }
  for (const v of ['back', 'round'])
    for (const k of ['ep15', 'pcr200']) {
      row('repeat', [
        label(v),
        label(k),
        ...['v5', 'public', 'independent'].map((p) => results[p][v].repeat[k]),
        results.independent[v].aging[k],
      ]);
    }
  const stats = results.independent.back;
  text(
    'shiftNote',
    '背筋的 30 组工装与轴试验中，' +
      (stats.shift.ok || 0) +
      ' 组小偏移完成取还，' +
      (stats.shift.datum || 0) +
      ' 组由工装基准拦截，' +
      (stats.shift.encoder || 0) +
      ' 组由轴信号拦截。',
  );
  stats.drive.forEach((r, i) => {
    const b = document.createElement('button');
    b.textContent = r.pole_hz + ' Hz';
    b.onclick = () =>
      go(listing.find((x) => x.label === 'drive' && x.v === $('variant').value && x.hz === r.pole_hz));
    row('sweep', [
      b,
      ...stats.response.filter((x) => x.pole_hz === r.pole_hz).map((x) => fmt(x.bandwidth_hz, 1)),
      r.joint + ' / ' + r.n,
      results.independent.round.drive[i].joint + ' / ' + r.n,
    ]);
  });
}
choices(
  'load',
  [
    [13, 67],
    [7, 14],
    [20, 60],
    [17, 45],
    [9, 27],
  ].map((p, i) => [i, p.join(' / ')]),
);
choices(
  'pole',
  data.config.drive.sweep_hz.map((v) => [v, v]),
  120,
);
choices(
  'depth',
  [0, ...data.config.aging.depths_mm].map((v) => [v * 1000, v * 1000]),
);
if (!online) {
  $('live').hidden = true;
  text('runHint', '当前为离线回放，已提供代表性工单和工位。使用仓库的本机服务可重算工况并查看全部轨迹。');
}
$('live').onsubmit = async (e) => {
  e.preventDefault();
  const scene = ['variant', 'kind', 'load', 'pole', 'depth', 'fault'].map((k) => $(k).value).join('/');
  $('run').disabled = true;
  text('run', '计算中…');
  const serial = token;
  try {
    const r = await fetch('simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scene, seed: Number($('seed').value) }),
    });
    if (!r.ok) throw Error('工况参数无效');
    const payload = await r.json();
    if (serial !== token) return;
    await load({ v: $('variant').value, version: 'live' }, payload);
    jump('playback');
  } catch (e) {
    fail(e);
  } finally {
    $('run').disabled = false;
    text('run', '运行仿真');
  }
};
$('revert').onclick = () => {
  choose(listing.find((x) => x.id === $('case').value));
  jump('playback');
};
tables();
choose();
requestAnimationFrame(tick);

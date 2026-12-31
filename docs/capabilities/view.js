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

const { actions, versions, results } = records;
const names = {
  routine: '常规往返',
  reroute: '站口临时不可用',
  alignment: '停靠偏移与漏读',
  restart: '丢回执与重启',
  combined: '组合扰动',
  station: '错站',
  identity: '错件',
  occupied: '接收位被占',
  mismatch: '回执串单',
  locked: '完成但未放行',
  displaced: '重启后失锁',
  offline: '入账无确认',
  unavailable: '无可用站口',
  novel: '新增服务组合',
};
const actionsById = Object.fromEntries(actions.map((a) => [a.id, a]));
function add(parent, tag, text) {
  const node = document.createElement(tag);
  parent.append(node);
  if (text !== undefined) node.textContent = text;
  return node;
}
function fill(id, items) {
  for (const [value, text] of items) add(el(id), 'option', text).value = value;
}
function field(id, value) {
  el(id).textContent = value;
}
fill('group', Object.entries(names));
const versionNames = ['固定规则', '只调重试', '改写程序'].map((name, i) => name + ' · ' + versions[i]);
fill(
  'version',
  versions.map((v, i) => [v, versionNames[i]]),
);
el('version').selectedIndex = 2;
el('group').value = 'combined';
for (const [name, title] of [
  ['category', 'group'],
  ['status', 'status'],
]) {
  const uniq = new Set(actions.map((a) => a[title]));
  fill(name, [['', name === 'status' ? '原表全部证据' : '全部类别'], ...[...uniq].map((x) => [x, x])]);
}
const { trials } = records,
  selected = trials.selected;
for (const b of document.querySelectorAll('[data-row]')) b.onclick = () => toRow(b.dataset.row);
const methods = [...new Set(Object.values(trials.rows).map((r) => r.evidence))];
fill('method', [['', 'C1 试验类型'], ...methods.map((k) => [k, k])]);
const toRow = (id) => {
  search(id);
  jump('library');
};
const labelFor = (v) => (v === 'c0' ? '基线' : '入选');
const fmt = (value) => value.toLocaleString('zh-CN', { maximumFractionDigits: 4 });
for (const [k, title] of [
  ['normal', '正常通过'],
  ['fault', '指定异常拦截'],
  ['missing', '缺证拒绝'],
]) {
  const l = add(el('summary'), 'div');
  add(l, 'span', title);
  const count = trials.versions[selected].counts[k];
  add(l, 'strong', fmt(count) + ' / ' + fmt(actions.length * 64));
  add(l, 'span', '基线 ' + fmt(trials.versions.c0.counts[k]));
}
for (const row of Object.values(trials.rows).filter((r) => Number(r.wins) + Number(r.losses) > 0)) {
  const btn = add(
    el('gains'),
    'button',
    row.id + ' ' + row.action + '　' + row.baseline + ' → ' + row.normal,
  );
  btn.title = row.action + '，正常通过数，分母 ' + row.n;
  btn.onclick = () => toRow(row.id);
}
const kinds = { volume: '虚拟移液', order: '空件交接', mass: '虚拟称量' };
const conditions = {
  normal: '常规',
  drift: '校准漂移',
  expired: '校准过期',
  block: '响应过高',
  leak: '在途滴漏',
  'missing-tip': '回收未确认',
  misroute: '错投',
  retained: '额外挂液',
  shift: '滞留量翻倍',
  retry: '重复回执',
  jam: '抽屉卡住',
  slip: '抬离时滑落',
  locked: '完成未放行',
  offline: '入账未确认',
  slow: '第 6 帧放行',
  short: '给料预算不足',
  bias: '共同偏差',
};
fill('kind', Object.entries(kinds));
const showObject = (out, obj) => {
  out.textContent = JSON.stringify(obj, (_, v) => (typeof v === 'number' ? Number(v.toFixed(6)) : v), 2);
};
function changeKind() {
  el('condition').replaceChildren();
  const groups = Object.keys(trials.jobs[selected])
    .map((x) => x.split('/'))
    .filter(([k]) => k === el('kind').value);
  fill(
    'condition',
    groups.map(([, id]) => [id, conditions[id]]),
  );
  showFlow();
}
function showFlow() {
  const key = el('kind').value + '/' + el('condition').value;
  const which = el('controller').value;
  const sample = Number(el('example').value);
  const data = trials.jobs[which][key],
    job = data.examples[sample];
  el('pair').replaceChildren();
  for (const name of ['c0', selected]) {
    const entry = trials.jobs[name][key],
      node = add(el('pair'), 'div');
    const target = entry.expected;
    const count = target ? entry.matched : entry.completed;
    const description = target ? '停在 ' + target : '完成';
    add(node, 'b', labelFor(name) + ' ' + name + '　' + description + ' ' + count + ' / ' + entry.count);
    let text = entry.all ? '绝对误差 P95 为 ' + fmt(entry.all.p95_abs_ul) + ' µL　' : '';
    text +=
      Object.entries(entry.stops)
        .map(([k, n]) => k + ' 停止 ' + n + ' 单')
        .join('，') || '无停止';
    add(node, 'div', text).className = 'note';
  }
  field('jobSeed', '公开起点 ' + job.seed + '　·　' + job.trace.length + ' 条记录');
  field(
    'jobEnd',
    (job.error_ul !== undefined ? '体积偏差 ' + fmt(job.error_ul) + ' µL　' : '') +
      (job.stop ? job.stop + ' 停止' : '已完成'),
  );
  const seq = el('sequence');
  seq.replaceChildren();
  function focusStep(i) {
    const e = job.trace[i],
      a = actionsById[e.id];
    [...seq.children].forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
    field('serial', '第 ' + (i + 1) + ' 步　·　' + e.id + '　' + (e.out.stop ? '拦截' : '通过'));
    field('action', a.action);
    field('why', e.out.stop ? a.fault : a.success);
    field('side', (e.id === 'VOL07' ? '评估端记录' : '输入与返回') + '　·　显示至 6 位小数');
    showObject(el('event'), e);
    el('findAction').onclick = () => toRow(e.id);
    el('event').scrollTop = 0;
  }
  job.trace.forEach((e, i) => {
    const b = add(seq, 'button', e.id);
    b.title = i + 1 + '　' + actionsById[e.id].action;
    b.onclick = () => focusStep(i);
  });
  focusStep(job.trace.length - 1);
}
el('kind').onchange = changeKind;
for (const key of ['condition', 'controller', 'example']) el(key).onchange = showFlow;
changeKind();
function exam(parent, row) {
  const section = add(parent, 'div');
  section.className = 'sample';
  const header = add(section, 'div');
  header.className = 'row';
  const pre = add(section, 'pre');
  const show = (mode) => {
    [...header.querySelectorAll('button')].forEach((b) =>
      b.setAttribute('aria-pressed', String(b.value === mode)),
    );
    showObject(pre, {
      输入: row.inputs[mode],
      基线返回: row.c0[mode].out,
      入选返回: row[selected][mode].out,
    });
    pre.scrollTop = 0;
  };
  for (const [mode, desc] of [
    ['normal', '正常'],
    ['fault', '异常'],
    ['missing', '缺证'],
  ]) {
    const b = add(header, 'button', desc);
    b.value = mode;
    b.onclick = () => show(mode);
  }
  add(header, 'small', '公开起点 ' + trials.seed + '，显示至 6 位小数');
  show('normal');
}

const c2 = records.active;
for (const [k, title] of [
  ['normal', '常规完成'],
  ['fault', '故障停机'],
  ['missing', '缺证停机'],
]) {
  const count = c2.scores[k],
    l = add(el('c2scores'), 'div');
  add(l, 'span', title);
  add(l, 'strong', fmt(count.passed) + ' / ' + fmt(count.n));
  add(l, 'span', k === 'normal' ? '按整单计' : '按首次注入计');
}
fill('job2', Object.entries(c2.jobs));
let timeline, scenario;
const words2 = {
  item: '物件编号',
  grip: '夹持',
  slots: '物件位置',
  inventory: '柜内库存',
  elevator: '升降位置 mm',
  drawer: '抽屉位置 mm',
  arm: '机械臂位置 mm',
  cover: '载具封闭',
  level: '楼层',
  custody: '持有位置',
  owner: '持有位置',
  at: '当前位置',
  pos: '底盘位置 mm',
  braked: '制动',
  locked: '锁定',
  returned: '归还物件',
  registry: '设备登记',
  post: '入账',
  brake: '制动',
  held: '保持暂停',
  halted: '停止动作',
  reason: '原因',
  inhibited: '禁止动作',
  queries: '查询时刻',
  hole: '耗材孔',
  angle: '角度 °',
  target_ul: '目标 µL',
  error_ul: '体积偏差 µL',
  delivered_ul: '接收增量 µL',
  retained_ul: '滞留量 µL',
  receiver_ul: '接收器 µL',
  cup_mg: '接收质量 mg',
  field: '区域色标',
  brake_ready: '制动就绪',
  approach: '接近位置',
  gripped: '已夹持',
  door: '柜门位置 mm',
  queue: '待排动作',
  frozen: '已冻结',
  closed: '已完成',
  released: '获得取回许可',
  device_result: '设备结果',
  posted: '入账回执',
  valve: '阀门开启',
  commands: '设备执行次数',
  wrist: '腕部工具',
  tcp: '工具中心',
  gate: '开合位置',
  proportions: '配比',
  calibration: '校准版本',
  dose: '交付量',
};
const place2 = new Map(
  Object.entries({
    nest: '随车承托位',
    window: '出件窗口',
    reader: '读数位',
    empty: '空位',
    shelf: '原柜位',
  }),
);
function short2(value) {
  if (typeof value === 'boolean') return value ? '是' : '否';
  if (typeof value === 'string') return place2.get(value) || value;
  return JSON.stringify(value, (_, v) => (typeof v === 'number' ? Number(v.toFixed(4)) : v));
}
function state2() {
  const normal = el('mode2').value === 'normal';
  const i = +el('seek2').value - 1;
  const key = timeline.trace[i].id,
    a = actionsById[key],
    row = c2.coverage[key];
  const e = normal ? timeline.trace[i] : c2.controls[el('mode2').value][key];
  const stopped = Boolean(e.out.stop);
  field('pos2', e.index + 1 + ' / ' + (normal ? timeline.trace.length : e.index + 1));
  field('status2', key + '　·　' + (stopped ? '已停止　' + e.out.stop : '单步通过'));
  field('title2', a.action);
  field(
    'meaning2',
    stopped
      ? normal || el('mode2').value === 'fault'
        ? a.fault
        : '删除字段 ' + row.missing_field + ' 后缺少必要证据，保持暂停。'
      : a.success,
  );
  field('what2', stopped ? '已冻结的现场' : '本站观测与动作返回');
  const box = el('changes2');
  box.replaceChildren();
  const prev = timeline.trace[e.index - 1]?.plant || {};
  const changes = Object.entries(e.plant).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify(prev[k]));
  const entries = stopped
    ? [
        ['halted', key],
        ['inhibited', e.plant.inhibited],
        ...changes.filter(([k]) => !['held', 'halted', 'inhibited', 'reason'].includes(k)),
      ]
    : [...Object.entries(e.out.change || {}), ...changes];
  for (const [key, value] of entries.slice(0, 4)) {
    const pair = add(box, 'div');
    add(pair, 'small', words2[key] || key);
    const text = short2(value);
    add(pair, 'span', text.length > 76 ? text.slice(0, 73) + '…' : text);
  }
  showObject(el('raw2'), e);
  el('raw2').scrollTop = 0;
  el('action2').value = String(i);
  el('back2').disabled = !normal || i === 0;
  el('next2').disabled = !normal || i === timeline.trace.length - 1;
  el('seek2').disabled = !normal;
  const notes = {
    late: '第 6 帧放行，入选版仍只查询 4 次。32 单均获许可后才取回。',
    timeout: '最迟查询到第 6 帧。第 7 帧才放行时不再取回，原件保留在设备。',
    double: '150 µL 数值工单。合计四档 128 单，固定版通过 78 单，入选版通过 128 单。',
  };
  field(
    'comment2',
    '公开起点 ' +
      c2.seed +
      '　·　' +
      (normal
        ? notes[scenario] || '本页回放首个样本。快照记录核验时的状态，后续动作使用本步返回。'
        : '异常与缺证均在该编号首次出现时注入。原件和已发生的变化保留在快照中。'),
  );
  el('details2').onclick = () => toRow(key);
}
function setJob2(job, id, mode = 'normal', example = job) {
  scenario = example;
  timeline = c2.records[example];
  el('job2').value = job;
  el('mode2').value = mode;
  const list = el('action2');
  list.replaceChildren();
  let used = new Set();
  timeline.trace.forEach((e, i) => {
    if (mode !== 'normal' && used.has(e.id)) return;
    used.add(e.id);
    add(list, 'option', String(i + 1).padStart(2, '0') + '　' + e.id + ' ' + actionsById[e.id].action).value =
      i;
  });
  el('seek2').max = timeline.trace.length;
  el('seek2').value = Math.max(1, timeline.trace.findIndex((e) => e.id === id) + 1);
  state2();
}
el('action2').onchange = () => {
  el('seek2').value = +el('action2').value + 1;
  state2();
};
el('job2').onchange = () => setJob2(el('job2').value, null, el('mode2').value);
el('seek2').oninput = state2;
el('mode2').onchange = () =>
  setJob2(el('job2').value, timeline.trace[+el('seek2').value - 1].id, el('mode2').value);
el('back2').onclick = () => {
  el('seek2').stepDown();
  state2();
};
el('next2').onclick = () => {
  el('seek2').stepUp();
  state2();
};
$all('#boundary2 button').forEach(
  (b) =>
    (b.onclick = () => {
      const m = b.dataset.case;
      setJob2(m === 'double' ? 'volume' : 'room', m === 'double' ? 'VOL07' : 'DEV03', 'normal', m);
    }),
);
setJob2('room', 'PICK06');

const comparison = records.comparison;
const { C2: older, C3: updated } = comparison.scores;
for (const [title, a, b, unit] of [
  ['工具切换总数', older.planning.switches, updated.planning.switches, '次'],
  ['计划总时长', older.planning.seconds, updated.planning.seconds, '秒'],
  ['平均停靠偏差', older.motion.mean_dock_mm, updated.motion.mean_dock_mm, 'mm'],
]) {
  const cell = add(el('scores3'), 'div');
  add(cell, 'span', title);
  const value = (x) => (unit === 'mm' ? x.toFixed(3) : fmt(x));
  add(cell, 'strong', value(a) + ' → ' + value(b));
  add(cell, 'span', unit + '　−' + (100 * (1 - b / a)).toFixed(1) + '%');
}
field(
  'context3',
  '左为 C2，右为 C3。比较各 512 组工具和排程清单、96 段模拟停靠。两版常规工单均完成 256 / 256。常规移液绝对误差的第 95 百分位从 ' +
    older.orders.normal.p95_abs_ul.toFixed(3) +
    ' 降至 ' +
    updated.orders.normal.p95_abs_ul.toFixed(3) +
    ' µL。9 段停靠和部分体积档的误差上升。',
);
const total3 = updated.actions.n + updated.receipts.n;
field(
  'samples3',
  '每个编号新增一种已知矛盾，逐次回放原观测和改动后的观测。' +
    fmt(total3) +
    ' 次调用含 ' +
    fmt(comparison.unique) +
    ' 种不同的编号与输入组合。VOL07 和 MIX06 仅附加核查评估记录。单步拦截数与整单停机分开统计。',
);
fill(
  'case3',
  actions.map((a) => [a.id, a.id + '　' + a.action]),
);
function sample3() {
  const id = el('case3').value,
    n = el('occurrence3').selectedIndex;
  const row = comparison.rows[id],
    e = comparison.examples[id][n];
  field(
    'scope3',
    id +
      '　·　' +
      (row.scope === 'receipt' ? '评估记录复核' : '动作返回核查') +
      '　·　' +
      actionsById[id].group,
  );
  field('challenge3', row.challenge);
  field('position3', c2.jobs[row.job] + '　·　第 ' + (e.index + 1) + ' 步　·　起点 ' + comparison.seed);
  const v = el('verdict3');
  v.replaceChildren();
  const words = { accept: '放行', stop: '拦截', error: '程序异常' };
  for (const [label, value] of [
    ['原观测通过', row.C3_control + ' / ' + row.occurrences + ' 次（C3）'],
    ['C2 加入矛盾', words[e.C2.changed] + '　·　共拦截 ' + row.C2_stop + ' 次'],
    ['C3 加入矛盾', words[e.C3.changed] + '　·　共拦截 ' + row.C3_stop + ' 次'],
    ['返回原因', e.C3.reason],
  ]) {
    const entry = add(v, 'div');
    add(entry, 'small', label);
    add(entry, 'span', value);
  }
  const output = (r) => ({ 原观测: words[r.control], 改动后: words[r.changed], 原因: r.reason || '无' });
  showObject(el('raw3'), {
    编号: id,
    步骤: e.index + 1,
    字段: e.fields,
    原观测: e.before,
    改动后: e.after,
    C2: output(e.C2),
    C3: output(e.C3),
  });
  el('raw3').scrollTop = 0;
  el('details3').onclick = () => toRow(id);
}
function select3(id) {
  const chooser = el('case3');
  chooser.value = id;
  const list = comparison.examples[id];
  el('occurrence3').replaceChildren();
  fill(
    'occurrence3',
    list.map((e, i) => [i, '第 ' + (i + 1) + ' / ' + list.length + ' 次调用']),
  );
  el('occurrence3').disabled = list.length === 1;
  el('prev3').disabled = chooser.selectedIndex === 0;
  el('next3').disabled = chooser.selectedIndex === actions.length - 1;
  sample3();
}
el('case3').onchange = () => select3(el('case3').value);
el('occurrence3').onchange = sample3;
el('prev3').onclick = () => select3(actions[el('case3').selectedIndex - 1].id);
el('next3').onclick = () => select3(actions[el('case3').selectedIndex + 1].id);
select3('DEV03');

function filter() {
  const words = el('search').value.trim().toLowerCase().split(/\s+/);
  const rows = actions.filter(
    (a) =>
      (!el('method').value || trials.rows[a.id].evidence === el('method').value) &&
      (!el('status').value || a.status === el('status').value) &&
      (!el('category').value || a.group === el('category').value) &&
      words.every((w) =>
        [
          ...Object.values(a).slice(0, -1),
          comparison.rows[a.id].challenge,
          comparison.rows[a.id].reason,
          ...Object.values(trials.rows[a.id].cross || {}),
          ...['setting', 'injection', 'metric', 'evidence', 'control'].map((k) => trials.rows[a.id][k]),
        ]
          .join(' ')
          .toLowerCase()
          .includes(w),
      ),
  );
  const stats = methods
    .filter((s) => rows.some((a) => trials.rows[a.id].evidence === s))
    .map((s) => s + ' ' + rows.filter((a) => trials.rows[a.id].evidence === s).length);
  field(
    'count',
    rows.length
      ? '显示 ' + rows.length + ' / ' + actions.length + ' 项　·　' + stats.join('　')
      : '没有匹配的动作，请更换关键词或清空筛选。',
  );
  el('rows').replaceChildren();
  for (const a of rows) {
    const d = add(el('rows'), 'details'),
      s = add(d, 'summary');
    add(s, 'span', a.id);
    add(s, 'b', a.action);
    add(s, 'span', a.group);
    const r = trials.rows[a.id];
    add(s, 'span', r.evidence);
    const dl = add(d, 'dl');
    const live = c2.coverage[a.id];
    const metric = c2.measures[a.id];
    const rounded = (key) => Number(Number(metric[key]).toPrecision(5));
    add(dl, 'dt', 'C2 工单');
    const btn = add(add(dl, 'dd'), 'button', c2.jobs[live.job] + '　·　回放这一步 ↗');
    btn.className = 'link';
    btn.onclick = () => {
      setJob2(live.job, a.id);
      jump('execution');
    };
    add(dl, 'dt', 'C3 对照');
    const check3 = add(add(dl, 'dd'), 'button', comparison.rows[a.id].challenge + '　·　比较两版 ↗');
    check3.className = 'link compare3';
    check3.onclick = () => {
      select3(a.id);
      jump('improve');
    };
    add(dl, 'dt', 'C2 验证');
    add(
      dl,
      'dd',
      '常规整单 ' +
        live.normal_pass +
        ' / ' +
        live.normal_n +
        '　·　故障停机 ' +
        live.fault_stop +
        ' / ' +
        live.injections_per_kind +
        '　·　缺证停机 ' +
        live.missing_stop +
        ' / ' +
        live.injections_per_kind,
    );

    for (const [key, value] of [
      [
        'C2 首次观测',
        metric.metric +
          '　·　中位数 ' +
          rounded('median') +
          '　·　P95 ' +
          rounded('p95') +
          '　·　' +
          metric.n +
          ' 单，共 ' +
          metric.seeds +
          ' 个起点',
      ],
      [
        'C1 结果',
        '正常 ' +
          r.baseline +
          ' → ' +
          r.normal +
          ' / ' +
          r.n +
          '　·　入选版异常拦截 ' +
          r.fault +
          ' / ' +
          r.n +
          '　·　缺证拒绝 ' +
          r.missing +
          ' / ' +
          r.n,
      ],
      ...(r.cross ? [[r.cross.status, r.cross.origin + '　·　' + r.cross.detail + r.cross.decision]] : []),
      ['C1 试验条件', r.setting],
      ['C1 控制参数', r.control === '固定' ? '固定规则，未参加参数搜索' : r.control + '　（仅 C1 仿真）'],
      [
        'C1 观测值',
        r.metric + '　·　中位数 ' + r.median + '　·　P95 ' + r.p95 + '　·　有值 ' + r.observed + ' 次',
      ],
      ['C1 注入异常', r.injection + '　·　返回 ' + r[selected].fault.out.stop],
      ['C1 删除字段', r.omitted + '　·　返回 ' + r[selected].missing.out.stop],
      ['执行前', a.requires],
      ['完成证据', a.success],
      ['异常处理', a.fault],
      ['待优化', a.improve],
      ['原表证据', a.status + '　·　' + a.scope],
    ]) {
      add(dl, 'dt', key);
      add(dl, 'dd', value);
    }
    add(dl, 'dt', '依据');
    add(add(dl, 'dd'), 'a', a.task + '　原始记录与设计 ↗').href = a.source;
    if (r.cross) {
      add(dl, 'dt', '复跑记录');
      add(add(dl, 'dd'), 'a', r.cross.origin + ' 原始数据 ↗').href =
        '../../experiments/capabilities/v1/' + r.cross.source;
    }
    d.ontoggle = () => {
      if (d.open && !d.querySelector('.sample')) exam(d, r);
    };
    d.open = rows.length === 1;
  }
}
function search(id = '') {
  el('method').value = el('status').value = el('category').value = '';
  el('search').value = id;
  filter();
}
['search', 'category', 'status', 'method'].forEach((id) => (el(id).oninput = filter));
el('clear').onclick = () => search();
filter();
const atypical = ([cmd, res]) =>
  res === null ||
  res === false ||
  res === 'busy' ||
  res === 'other' ||
  (cmd[0] === 'DEV02' && cmd[1] !== res) ||
  res?.locked === false ||
  cmd[0] === 'ERR01';
const current = () => results[el('version').value].cases[el('group').value];
function step() {
  const r = current(),
    i = +el('seek').value - 1,
    [[id, arg], res] = r.trace[i],
    a = actionsById[id];
  field('step', '动作 ' + (i + 1) + ' / ' + r.actions + '　·　' + id);
  field('title', a.action);
  const desc =
    res === true
      ? '已确认'
      : res === false
        ? '未确认'
        : res === null
          ? '未读到有效信号'
          : res === 'busy'
            ? '站口忙，未移动'
            : typeof res === 'object'
              ? '偏差 ' +
                res.dx +
                ' mm' +
                (res.locked === undefined ? '' : res.locked ? '，已锁定' : '，尚未锁定')
              : res;
  field('message', (arg === undefined ? '' : String(arg) + (id === 'NAV02' ? ' mm' : '') + '　→　') + desc);
  field('guard', a.fault);
  el('jump').textContent = '查 ' + id + ' 的前提与证据 ↗';
  el('jump').onclick = () => {
    search(id);
    jump('library');
  };
  const n = r.trace.slice(0, i + 1).filter(([c, d]) => c[0] === 'NAV01' && d !== 'busy').length;
  $all('#route span').forEach((s, k) => s.classList.toggle('now', k + 1 === n));
  el('prev').disabled = !i;
  el('next').disabled = i === r.actions - 1;
}
function replay() {
  const r = current();
  field(
    'outcome',
    r.completed
      ? '整单结局　归还并入账'
      : r.stopped
        ? '整单结局　按要求停机'
        : r.violation
          ? '整单结局　违规已拦截'
          : '整单结局　未完成',
  );
  const labels = { inspect: '核对', read: '读数', image: '拍照', size: '测尺寸' };
  field(
    'orderInfo',
    '空件 ' +
      r.job.item +
      '　 /　目标服务　' +
      Object.keys(r.job.needs)
        .map((k) => labels[k])
        .join('、') +
      '　 /　全程 ' +
      r.metres.toFixed(1) +
      ' m',
  );
  el('route').replaceChildren();
  r.route.forEach((s, i) => {
    if (i) add(el('route'), 'b', '→');
    add(el('route'), 'span', s);
  });
  field(
    'caption',
    '本组首单 ' +
      r.seed +
      '。站点为整单实际行程，深色为当前站。左右键或拖动滑块查看逐步回复。只回放仿真事件。',
  );
  el('seek').max = r.actions;
  el('seek').value = r.completed ? 1 : r.actions;
  const index = r.trace.findIndex(atypical);
  el('key').disabled = index === -1;
  if (r.completed && index >= 0) el('seek').value = index + 1;
  step();
}
el('group').onchange = el('version').onchange = replay;
el('seek').oninput = step;
el('prev').onclick = () => {
  el('seek').stepDown();
  step();
};
el('next').onclick = () => {
  el('seek').stepUp();
  step();
};
el('key').onclick = () => {
  const seq = current().trace,
    i = seq.findIndex((x, k) => k >= +el('seek').value && atypical(x));
  el('seek').value = (i < 0 ? seq.findIndex(atypical) : i) + 1;
  step();
};
replay();
const header = add(el('cols'), 'tr');
['验证条件', ...versionNames].forEach((n) => add(header, 'th', n));
for (const [i, [group, label]] of Object.entries(names).entries()) {
  const tr = add(el('scores'), 'tr'),
    b = add(add(tr, 'td'), 'button', (i < 5 ? '完成' : group === 'novel' ? '外推' : '停机') + ' · ' + label);
  b.className = 'link';
  b.onclick = () => {
    el('group').value = group;
    replay();
    jump('order');
  };
  versions.forEach((v) => {
    const q = results[v].metrics[group];
    add(tr, 'td', q.pass + ' / ' + q.n);
  });
}

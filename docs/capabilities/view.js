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
fill('method', [['', '本轮全部试验'], ...methods.map((k) => [k, k])]);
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
    for (const [key, value] of [
      [
        '本轮结果',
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
      ['试验条件', r.setting],
      ['控制参数', r.control === '固定' ? '固定规则，未参加参数搜索' : r.control + '　（仅本次仿真）'],
      [
        '观测值',
        r.metric + '　·　中位数 ' + r.median + '　·　P95 ' + r.p95 + '　·　有值 ' + r.observed + ' 次',
      ],
      ['注入异常', r.injection + '　·　返回 ' + r[selected].fault.out.stop],
      ['删除字段', r.omitted + '　·　返回 ' + r[selected].missing.out.stop],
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

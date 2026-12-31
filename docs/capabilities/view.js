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
  fill(name, [['', name === 'status' ? '全部证据' : '全部类别'], ...[...uniq].map((x) => [x, x])]);
}
function filter() {
  const words = el('search').value.trim().toLowerCase().split(/\s+/);
  const rows = actions.filter(
    (a) =>
      (!el('status').value || a.status === el('status').value) &&
      (!el('category').value || a.group === el('category').value) &&
      words.every((w) => Object.values(a).slice(0, -1).join(' ').toLowerCase().includes(w)),
  );
  const stats = [...new Set(actions.map((a) => a.status))].map(
    (s) => s + ' ' + rows.filter((a) => a.status === s).length,
  );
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
    add(s, 'span', a.status);
    const dl = add(d, 'dl');
    for (const [key, value] of [
      ['执行前', a.requires],
      ['完成证据', a.success],
      ['异常处理', a.fault],
      ['待优化', a.improve],
      ['验证范围', a.scope],
    ]) {
      add(dl, 'dt', key);
      add(dl, 'dd', value);
    }
    add(dl, 'dt', '依据');
    add(add(dl, 'dd'), 'a', a.task + '　原始记录与设计 ↗').href = a.source;
    d.open = rows.length === 1;
  }
}
function search(id = '') {
  el('status').value = el('category').value = '';
  el('search').value = id;
  filter();
}
['search', 'category', 'status'].forEach((id) => (el(id).oninput = filter));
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
    b = add(
      add(tr, 'td'),
      'button',
      (i < 5 ? '完成' : group === 'novel' ? '外推' : '停机') + ' · ' + label,
    );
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

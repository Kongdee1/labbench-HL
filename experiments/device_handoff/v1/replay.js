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

const phases = {
  plan: '规划',
  collect: '取件',
  tooling: '换头',
  volume: '体积',
  granular: '称量与色标',
  seat: '落座',
  measure: '读数',
  release: '放行',
  return: '归还',
  archive: '入账',
  recovery: '隔离',
};
const incidents = {
  wrong_site: ['工位标记不符', '首站识别失败，原件留在柜中。'],
  unlocked: ['探头未锁紧', '物件留在移动台，未执行体积作业。'],
  wrong_well: ['收件位不符', '接收端核账失败，禁止向读数台交付。'],
  uneven: ['色块分布不均', '八区分布没有通过独立检查，停止送检。'],
  jam: ['工作台入口卡滞', '移动台制动，入口、通道和托盘被隔离。原件与批次等待人工复核。'],
  start_lost: ['启动确认丢失', '按处理动作查询运行号，只启动了一次。'],
  late: ['第 6 拍才放行', '在第 1、3、4、6 拍查询，最后一拍获得许可。'],
  offline: ['接收端离线', '先保存原始文件，归还物件后从本地待发记录补传。'],
  receipt_lost: ['入账确认丢失', '按原键查到已写入的记录，未重复提交。'],
  gap: ['温度记录缺帧', '温度序列不完整，原件留在设备内。'],
  spinning: ['转台尚未停止', '联锁检查未通过，禁止进入。'],
  wrong_run: ['运行号错配', '设备完成事件不属于本次运行，禁止取回。'],
  missing_zone: ['缺少区域读数', '原始记录缺少一个区域，不能用零补齐。'],
  reference: ['参考失效', '黑白参考无法区分，保留设备原件并停机。'],
  timeout: ['超时未获放行', '完成信号与取件许可分开。四次查询后仍未获准，原件留在读数台。'],
  conflict: ['同键内容冲突', '实物已归还，接收端已有另一份内容。两份记录均保留，工单未关闭。'],
};
const messages = {
  start: ['启动一次测量', '把工单、物件、探头和校准版本发给模拟读数台。'],
  query_start: ['查找原动作', '启动回执丢失。查询原动作，避免再次启动。'],
  accepted: ['设备已接收', '设备已返回运行号，此时不能取回。'],
  done: ['设备已完成', '先核对原始文件和联锁，取回还要等待明确许可。'],
  queued: ['本地已保存', '原始文件和待发内容已写入独立存储。'],
  offline: ['接收端离线', '待发记录仍在本地，可以按许可归还物件。'],
  returned: ['物件已回到原格', '原格复读、托底和撤手检查已通过。'],
  posted: ['接收端已写入', '接下来核对回执中的键、内容摘要和记录号。'],
  lost: ['写入确认丢失', '尚未取得回执。下一步查询原键。'],
  lookup: ['查询原结果', '接收端返回了已有记录，核对摘要后决定是否入账。'],
  reopen: ['重开结果传送端', '从本地存储取回待发记录，没有重做测量。'],
  closed: ['两项凭证齐全，已结单', '实物已回原格，接收端已确认相同内容，工位和通道均已释放。'],
};
const { rows, sequences, actions } = H1;
const number = (v, n = 5) => Number(v).toFixed(n);
const put = (id, t) => (el(id).textContent = t);
function append(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
function addRow(id, values) {
  const tr = append(el(id), 'tr', '');
  for (const value of values) append(tr, 'td', value);
  return tr;
}
function choice(parent, text, callback) {
  const btn = append(parent, 'button', text);
  btn.onclick = callback;
  return btn;
}
const profile = (r) => r.fault || [r.target, r.multiplier].join('-');
const label = (r) => (r.fault ? incidents[r.fault][0] : r.target + ' µL　·　滞留 ' + r.multiplier + ' 档');
const titles = new Map(rows.map((r) => [profile(r), label(r)]));
for (const [value, name] of titles) el('profile').add(new Option(name, value));
for (const seed of new Set(rows.map((r) => r.seed))) el('seed').add(new Option(String(seed), seed));
let current,
  seq,
  objectURLs = [];
const indexFor = (name) => seq.findIndex((e) => e[0] === name);
function scene(i) {
  const [phase, code, ok, clock, granted, clear] = seq[i];
  let [title, body] = actions[code] || messages[code] || ['', ''];
  if (code === 'held') [title, body] = ['已停机　·　' + current.stop, incidents[current.fault][1]];
  if (code === 'permission') {
    title = '第 ' + clock + ' 拍　·　' + (granted && clear ? '已获取回许可' : '等待放行');
    body = '设备许可' + (granted ? '已发出' : '尚未发出') + '，取件区' + (clear ? '可进入。' : '未清空。');
  }
  if (actions[code]) {
    title = code + '　' + title;
    body = ok ? '检查通过　·　' + body : incidents[current.fault][1];
  }
  const selected =
    {
      plan: 'collect',
      volume: 'tooling',
      granular: 'tooling',
      recovery: 'tooling',
      seat: 'measure',
      release: 'measure',
    }[phase] || phase;
  for (const btn of $all('[data-goto]')) {
    const key = btn.dataset.goto;
    if (selected === key) btn.setAttribute('aria-current', 'step');
    else btn.removeAttribute('aria-current');
    const location = key === 'tooling' && indexFor(key) < 0 ? 'recovery' : key;
    btn.disabled = indexFor(location) < 0;
    btn.onclick = () => scene(indexFor(location));
  }
  for (const btn of $all('#phases button'))
    btn.setAttribute('aria-pressed', String(btn.dataset.phase === phase));
  const tick = current.ticks[i];
  put(
    'position',
    phases[phase] + '　 /　 事件 ' + (i + 1) + ' / ' + seq.length + (tick ? '　·　仿真时钟 ' + tick : ''),
  );
  put('action', title);
  put('meaning', body);
  el('step').value = i;
  el('back').disabled = i === 0;
  el('forward').disabled = el('end').disabled = i === seq.length - 1;
}
function optical() {
  const r = current;
  el('chart').hidden = !r.zones.length;
  if (!r.zones.length) {
    put('reading', incidents[r.fault][1] + ' 本单未结单，不计入读数误差。');
    return;
  }
  const ref = JSON.parse(r.raw).reference;
  const trend = r.corrected_mae > r.raw_mae ? '上升' : '下降';
  put(
    'reading',
    'R01 黑参考 ' +
      number(ref.black) +
      '，白参考 ' +
      number(ref.white) +
      '。八区平均绝对误差从 ' +
      number(r.raw_mae, 6) +
      ' ' +
      trend +
      '到 ' +
      number(r.corrected_mae, 6) +
      '。' +
      (r.fault ? '本单只用于挑战验收。' : ''),
  );
  el('tiles').replaceChildren();
  el('bars').replaceChildren();
  const max = Math.max(...r.zones.flatMap(([t, x, y]) => [Math.abs(t - x), Math.abs(t - y)]));
  r.zones.forEach(([truth, raw, corrected], i) => {
    const a = Math.abs(truth - raw),
      b = Math.abs(truth - corrected);
    const id = 'Z' + i;
    addRow('tiles', [id, number(truth, 6), number(raw, 6), number(corrected, 6)]);
    const plot = append(el('bars'), 'div', '');
    plot.className = 'plot';
    append(plot, 'span', id);
    const track = append(plot, 'div', '');
    track.className = 'track';
    append(track, 'i', '').style.width = (100 * a) / max + '%';
    append(track, 'em', '').style.left = (100 * b) / max + '%';
    append(plot, 'b', number(a) + ' / ' + number(b));
  });
}
function evidence() {
  const r = current,
    raw = r.raw ? JSON.parse(r.raw) : null;
  const fields = [
    ['工单号', r.order],
    ['原格与物件', r.home + '　/　' + r.item],
    ['运行号', r.run || '未启动'],
    ['仪器启动', r.starts + ' 次'],
    ['体积偏差', r.error_ul === null ? '无交付记录' : number(r.error_ul, 4) + ' µL　（接收增量减目标）'],
    ['探头与耗材', raw ? [raw.probe, raw.box, '孔 ' + raw.hole, raw.lot].join('　/　') : '未形成设备记录'],
    ['校准版本', raw?.calibration || '未形成设备记录'],
    ['原件归还', r.returned ? '已确认' : '未确认'],
    ['本地摘要', r.sha || '未进入待发队列'],
    ['入账凭证', r.receipt || '未确认'],
    ['终态', r.closed ? '已结单' : '停在 ' + r.stop + '，等待复核'],
    ['轨迹摘要', r.trace_sha],
  ];
  const dl = el('ledger');
  dl.replaceChildren();
  for (const [key, val] of fields) {
    append(dl, 'dt', key);
    append(dl, 'dd', val);
  }
  objectURLs.forEach((u) => URL.revokeObjectURL(u));
  objectURLs = [];
  el('files').replaceChildren();
  for (const [data, filename, title] of [
    [r.raw, 'D01', '下载设备原件'],
    [r.conflict, 'receiver', '下载冲突副本'],
  ]) {
    if (!data) continue;
    const a = append(el('files'), 'a', title + ' ↓');
    a.href = URL.createObjectURL(new Blob([data], { type: 'application/json' }));
    objectURLs.push(a.href);
    a.download = filename + '-' + r.order + '.json';
  }
}
function show(row) {
  current = row;
  seq = sequences[row.sequence];
  el('profile').value = profile(row);
  el('seed').value = row.seed;
  put('status', row.closed ? (row.fault ? '恢复后结单' : '已结单') : '已停机 · ' + row.stop);
  put('cabinet', '取件 · ' + row.home);
  el('homeMark').setAttribute('y', String(51 - (Number(row.home[1]) - 1) * 11));
  el('phases').replaceChildren();
  for (const phase of new Set(seq.map((e) => e[0]))) {
    choice(el('phases'), phases[phase], () => scene(indexFor(phase))).dataset.phase = phase;
  }
  el('step').max = seq.length - 1;
  put(
    'identity',
    row.item +
      '　 /　 ' +
      row.target +
      ' µL，滞留 ' +
      row.multiplier +
      ' 档　 /　 ' +
      row.abilities +
      ' 个能力编号　 /　 ' +
      (row.fault ? incidents[row.fault][1] : '原件与结果均已核对。'),
  );
  scene(row.fault ? seq.length - 1 : seq.findIndex((e) => e[1] === 'DEV07'));
  optical();
  evidence();
}
function select() {
  show(rows.find((r) => r.seed === +el('seed').value && profile(r) === el('profile').value));
}
el('profile').onchange = el('seed').onchange = select;
el('step').oninput = (e) => scene(+e.target.value);
el('back').onclick = () => scene(+el('step').value - 1);
el('forward').onclick = () => scene(+el('step').value + 1);
el('end').onclick = () => scene(seq.length - 1);
for (const r of rows.filter((r) => !r.fault && r.corrected_mae > r.raw_mae)) {
  choice(el('losses'), r.seed + '　·　' + label(r), () => {
    show(r);
    jump('signal');
  });
}
for (const r of H1.profiles) {
  addRow('profiles', [
    label(r),
    number(r.raw_mae, 6),
    number(r.corrected_mae, 6),
    r.worse,
    number(r.p95_ul, 3),
  ]);
}
for (const r of H1.challenges) {
  const tr = addRow('incidents', [
    '',
    r.expected === 'closed' ? '结单' : r.expected === 'gate_jam' ? '卡滞隔离' : r.expected,
    r.starts,
    r.returned,
    r.closed,
    r.passed + ' / ' + r.orders,
  ]);
  choice(tr.firstChild, incidents[r.fault][0], () => {
    el('profile').value = r.fault;
    select();
    jump('journey');
  });
}
show(rows.find((r) => profile(r) === '200-2'));
if (sections.some((d) => '#' + d.id === location.hash)) jump(location.hash.slice(1));

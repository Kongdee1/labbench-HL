'use strict';
const $ = (id) => document.getElementById(id);
const show = (id, str) => {
  $(id).textContent = str;
};
const narrow = matchMedia('(max-width:950px)');
function menu(open) {
  document.body.classList.toggle('compact', !open);
  $('menu').setAttribute('aria-expanded', String(open));
}
menu(!narrow.matches);
$('menu').onclick = () => menu(document.body.classList.contains('compact'));
narrow.addEventListener('change', () => menu(!narrow.matches));
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') menu(false);
});
const entries = [...document.querySelectorAll('details')];
const nav = [...document.querySelectorAll('nav a')];
function refresh() {
  const section =
    entries.filter((d) => d.getBoundingClientRect().top < innerHeight * 0.36).at(-1) ?? entries[0];
  for (const link of nav) {
    if (link.hash === '#' + section.id) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
  show('expand', entries.some((d) => d.open) ? '收起全部' : '展开全部');
}
for (const link of nav)
  link.onclick = () => {
    const section = $(link.hash.slice(1));
    section.open = true;
    if (narrow.matches) menu(false);
    section.scrollIntoView();
  };
$('expand').onclick = () => {
  const open = !entries.some((d) => d.open);
  entries.forEach((d) => (d.open = open));
  if (narrow.matches) menu(false);
};
entries.forEach((d) => d.addEventListener('toggle', refresh));
addEventListener('scroll', refresh, { passive: true });
refresh();

const zones = [
  [
    44,
    81,
    '移动工作台',
    'M01',
    '携带一台机械臂、随行架和可换工具。只运封闭并锁住的载具。靠站、制动和位置复核完成后，才允许伸臂。',
  ],
  [
    15,
    35,
    '立体库存',
    'S',
    '货架在柜内选层，把预留的匣送到统一高度。腕相机先看站号和格位，再读单件码。冷藏和避光库存各自独立管理。',
  ],
  [
    12,
    80,
    '洁净耗材',
    'K',
    '分开储备过滤枪头盒与毛细管活塞盒。按盒号、方向、批次和孔位追踪。开封记录不明的半盒留在待核区。',
  ],
  [
    45,
    38,
    '腕部视觉',
    'M01',
    '腕相机和补光随臂保留，读瓶码、标签和座标记。没有唯一身份时，重拍或转人工复核，禁止按外观猜测。',
  ],
  [
    64,
    38,
    '车载定位',
    'M01',
    '底盘定位负责到达站前，桅杆相机识别靠站标记。二者与腕部近景相互校验。失锁或画面过期时撤销伸臂许可。',
  ],
  [
    56,
    65,
    '工具与小台',
    'M01',
    '换装夹具、空气置换头或正位移头。检查锁扣和工具身份。锁定后按目标体积移液，执行期间不读秤。',
  ],
  [
    46,
    14,
    '固定大台',
    'W',
    '在外缘接驳，内侧分开布架、固定水源、隔振天平与混匀位。天平服务于独立的校准和称量工单。日常移液不读秤。',
  ],
  [
    82,
    16,
    '仪器与结果',
    'D',
    '读数设备和离心机分别暴露装卸口。接收、完成、允许取件和外部结果入账分别记录。设备内部运行由专机负责。',
  ],
  [
    87,
    81,
    '分类回收',
    'R',
    '废头、废液与待核件各有容器和状态。只在指定回收口交接封闭废盒。满载或不确定是否退头时停机。',
  ],
];
zones.forEach(([x, y, name], i) => {
  const b = document.createElement('button');
  b.className = 'pin';
  b.style.left = x + '%';
  b.style.top = y + '%';
  b.setAttribute('aria-label', i + 1 + ' ' + name);
  b.title = name;
  b.innerHTML = '<b>' + (i + 1) + '</b><span>' + name + '</span>';
  b.onclick = () => highlight(i);
  $('photo').append(b);
});
function highlight(i) {
  const [, , name, site, info] = zones[i];
  document.querySelectorAll('.pin').forEach((b, k) => b.setAttribute('aria-pressed', String(i === k)));
  show('zoneName', i + 1 + '　' + name + ' · ' + site);
  show('zoneBody', info);
}
highlight(0);

function buttons(id, labels, select) {
  const container = $(id);
  labels.forEach((name, i) => {
    const b = document.createElement('button');
    if (id === 'steps') b.innerHTML = '<b>0' + (i + 1) + '</b>';
    b.append(name);
    b.onclick = () => select(i);
    container.append(b);
  });
  return (index, max = Infinity) => {
    [...container.children].forEach((button, i) => {
      button.setAttribute('aria-pressed', String(i === index));
      button.disabled = i > max;
    });
  };
}
const trip = [
  [
    '接单',
    '预留架位与目的口',
    '给工单 J17 绑定移动台 M01、载具 TR02、架 BX07、孔 B03 和管 T17。盲样的目标值由独立评估者保留。',
    '调度先确认空位、可用工具、回收容量与返回位置。',
    0,
  ],
  [
    '辨认',
    '到货架核对单件',
    '底盘停稳，先读 S 柜标记，再由腕部相机读瓶码，检查来源和接收件。没有单件码时，用不同角度重读标签。',
    '证据包括图像号、原码、坐标变换版本和物件号。',
    3,
  ],
  [
    '领料',
    '核对随车耗材盒与孔位',
    '每批开始前在 K 领整盒。选定来源后，检查车上耗材盒并预留一孔。到 W 锁定后再装头，封闭载具、退回工具并收臂后才可行走。',
    '记录盒号、批号、孔位以及工具锁止反馈。',
    5,
  ],
  [
    '交付',
    '在 W 布架并按体积移液',
    '核对来源、接收器和校准版本，按 µL 工单执行。天平只用于独立校准。评估者在仿真结束后核对体积。若要求混匀，另验均匀程度。',
    '交付合格与光学结果有效分别判定。废弃接触件需确认落箱。',
    6,
  ],
  [
    '送检',
    '交出控制权，等待独立回执',
    '载具落座后，D01 接收动作 A01 并返回运行号 R28。示例读数 0.417 是虚构的无量纲吸光度。完成时设备仍可禁止取件。',
    '保留原始文件和运行号。此例不需要离心。',
    7,
  ],
  [
    '取回',
    '取得许可，再拿回原件',
    '设备许可后用 A02 取回。检查 BX07 的 B03 仍对应 T17，确认设备位已空、车上已受支撑。完成归库后按需送 R 清退。',
    '物理归还不代表结果已写入外部系统。',
    8,
  ],
  [
    '结单',
    '核对外部回执并清场',
    '以同一结果键查询外部系统。仅当结果归属、独立质控、清退去向和归还均有证据，才允许结单。',
    '本例展示可追溯性，未对真实样品作出科学判断。',
    0,
  ],
];
const paths = [
  ['正常', 6],
  [
    '标签冲突',
    1,
    '停在 S，待核身份',
    '两瓶文字和批号相同，无法唯一绑定 T17。请求换角度或授权复核，保留原图，禁止取件。',
    '工单保持未完成，不能用格号推断物件。',
    3,
  ],
  [
    '退头不明',
    3,
    '停在 W，隔离工具',
    '发出退头动作，但工具在位传感器与废盒接收记录矛盾。冻结该孔位和工具，不能把旧尖放回新盒。',
    '保留去向未明事件，核查废盒前禁止下一次取头。',
    8,
  ],
  [
    '未放行',
    4,
    '设备已完成，尚不能取回',
    'D01 发回 R28 已完成，但没有给出取回许可。夹爪留在边界外，设备继续占有载具。',
    '查询原动作。超时并不构成解锁证据。',
    7,
  ],
  [
    '上传断线',
    6,
    '物件已归还，结果待确认',
    '本地保存不可变结果和原始文件引用，原键查询确认后再记账。不得重做仪器动作。',
    '示例 JSON 进一步展示了补查成功后的终态。',
    7,
  ],
];
let scenario = 0,
  step = 0;
const setPath = buttons(
  'cases',
  paths.map((p) => p[0]),
  (i) => {
    scenario = i;
    go(i ? paths[i][1] : 0);
  },
);
const setStep = buttons(
  'steps',
  trip.map((p) => p[0]),
  go,
);
function go(n) {
  const path = paths[scenario],
    last = path[1];
  step = Math.max(0, Math.min(last, n));
  const failure = scenario && step === last;
  const [title, body, proof, zone] = failure ? path.slice(2) : trip[step].slice(1);
  setPath(scenario);
  setStep(step, last);
  highlight(zone);
  show('tripTitle', title);
  show('tripBody', body);
  show('tripProof', proof);
  show(
    'progress',
    failure ? '异常待核 · 不结单' : '步骤 ' + (step + 1) + ' / ' + trip.length + '　·　' + zones[zone][2],
  );
  $('prev').disabled = step === 0;
  $('next').disabled = step === last;
}
$('prev').onclick = () => go(step - 1);
$('next').onclick = () => go(step + 1);
go(0);

const options = [
  [
    '移动单臂',
    '建议先验证一台随行小台',
    '多柜散单共用一套视觉、一只夹具和两个可换移液头。机械臂只服务标准交接口，设备内部靠专用动作。一次只移动一个锁定载具。',
    '先测定位耗时、错件拦截、换头次数和柜前净空。车台停机影响整条路线。',
  ],
  [
    '固定单臂与短驳',
    '让统一载具在两站之间流动',
    '同一对固定设备之间的高频任务可保留单臂岛和固定移液头。短驳搬运整架，入站和出站分别留缓存。',
    '固定线调度较简单，但每换一个入口都需复核接口与交接。比较每单搬运次数和占地。',
  ],
  [
    '移动台与固定臂',
    '把长时间占臂的动作交给大台',
    '移动台负责取还和散单，固定臂常驻 W 服务批量工单。两边通过受管缓存交权，可分别等待和作业。',
    '若大台持续有队列且移动台有别的工单，才值得增加一臂。共用秤和唯一入口可能仍是瓶颈。',
  ],
  [
    '双臂移动台',
    '先证明确实需要同时操作',
    '一臂固定另一臂操作，只考虑被动夹座无法替代的双手任务。若只为换头节省时间，也应比较固定双工具腕。',
    '需重新核算载荷、两臂互撞、视野遮挡、底盘稳定和故障后持件。当前无双臂验证。',
  ],
];
const setChoice = buttons(
  'designs',
  options.map((d) => d[0]),
  choose,
);
function choose(i) {
  const [, title, description, test] = options[i];
  setChoice(i);
  $('choice').innerHTML = '<h3>' + title + '</h3><p>' + description + '</p><p class="fine">' + test + '</p>';
}
choose(0);

const xy = ([x, y]) => [5 + 80 * x, 485 - 80 * y];
const svg = (tag, attrs) => {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attrs)) el.setAttribute(name, value);
  $('lines').append(el);
};
for (const [key, route] of Object.entries(roomPlan.routes)) {
  const path = roomPlan
    .vertices(route)
    .map((p) => xy(p).join(' '))
    .join(' L');
  svg('path', { d: 'M' + path, class: key === 'core' ? 'core' : 'spare' });
}
for (const pt of Object.values(roomPlan.docks)) {
  const [cx, cy] = xy(pt);
  svg('circle', { cx, cy, r: 8 });
}
const inputs = ['n', 'b', 'd', 'h'];
function update() {
  const [n, b, d, h] = inputs.map((key, i) => {
    const value = $(key).valueAsNumber;
    show('o' + key, value + [' 单', ' 单', ' s', ' 层'][i]);
    return value;
  });
  const compare = roomPlan.estimate(n, 1, d, h);
  const batch = roomPlan.estimate(n, b, d, h);
  const line = (title, q) =>
    '<tr><td>' +
    title +
    '</td><td>' +
    q.exchanges +
    '</td><td>' +
    q.stops +
    '</td><td>' +
    q.distance.toFixed(1) +
    '</td><td>' +
    (q.seconds / 60).toFixed(2) +
    '</td></tr>';
  $('math').innerHTML =
    '<table><thead><tr><th>补给方式</th><th>批数</th><th>停靠次数</th><th>路程 / m</th><th>用时 / min</th></tr></thead><tbody>' +
    line('逐单', compare) +
    line('按容量', batch) +
    '</tbody></table><p>这组假设下少走 <strong>' +
    (compare.distance - batch.distance).toFixed(1) +
    ' m</strong>，少停靠 ' +
    (compare.stops - batch.stops) +
    ' 次。每单仍换新接触件。</p>';
  show(
    'storage',
    '两柜各留一层周转，每层六格。可用 ' +
      batch.slots +
      ' 格，折合整室每平方米 ' +
      batch.density.toFixed(2) +
      ' 格。层数不改变停靠点。',
  );
}
inputs.forEach((id) => ($(id).oninput = update));
$('reset').onclick = () => {
  inputs.forEach((id) => ($(id).value = $(id).defaultValue));
  update();
};
update();

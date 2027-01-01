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
const fmt = (n, d = 2) => n.toFixed(d);
function fleet(trips) {
  const lanes = LAB.report.lanes;
  set(
    'lead',
    '三台车收臂运输空件，按编码器反馈逐段释放车后空间。48 组可完成任务的累计仿真时长缩短 ' +
      fmt((1 - lanes.concurrent_s / lanes.serial_s) * 100, 1) +
      '%，两车外形最小间距 ' +
      fmt(lanes.min_mm, 1) +
      ' mm。另测设备失联与体积误差。',
  );
  let view;
  try {
    view = room(el('stage'), LAB.geometry);
  } catch (e) {
    set('failure', '浏览器未能开启 WebGL 2。仍可查看调度表、腕部图像和计量数据。');
    console.error(e);
  }
  const titles = {
    grant: '前往',
    dock: '到达',
    park: '已归位',
    pause: '暂停等待',
    resume: '恢复通行',
    hold: '保留占用',
  };
  const carts = all('#units button'),
    views = all('#views button');
  const dest = (slot) => (slot < 0 ? '停车位' : ['库存柜', '工作台', '读数站'][slot]);
  let clip,
    playing = false,
    t = 0,
    frame,
    eye = 'all',
    chosen = 0,
    last = 0;
  function point() {
    let a = 0,
      b = clip.frames.length - 1;
    while (b - a > 1) {
      const i = (a + b) >> 1;
      if (clip.frames[i][0] <= t) a = i;
      else b = i;
    }
    const left = clip.frames[a],
      right = clip.frames[b];
    return left.map((x, i) => x + ((right[i] - x) * (t - left[0])) / (right[0] - left[0]));
  }
  function pause() {
    playing = false;
    set('play', t === clip.steps ? '重播' : '播放');
  }
  function scrub(step) {
    t = Math.min(clip.steps, Math.max(0, step));
    el('seek').value = t;
    const events = clip.events.filter((e) => e.t <= t);
    const caption = (e) =>
      e ? titles[e.event] + (['grant', 'dock'].includes(e.event) ? dest(e.slot) : '') : '等待放行';
    const now = events.at(-1);
    frame = point();
    set('clock', fmt(t * 0.002, 1) + ' / ' + fmt(clip.seconds, 1) + ' s');
    set('clear', '间距 ' + fmt(frame[16] * 1000, 1) + ' mm');
    set(
      'event',
      t === clip.steps
        ? clip.stopped
          ? '通道持续阻塞，保留占用'
          : '三车全部归位'
        : now
          ? 'M0' + (now.cart + 1) + '　' + caption(now)
          : '等待首车出发',
    );
    carts.forEach(
      (btn, i) =>
        (btn.querySelector('span').textContent = caption(events.filter((e) => e.cart === i).at(-1))),
    );
    if (t === clip.steps || !playing) pause();
  }
  function select() {
    const matches = trips.filter((x) => x.scene === el('scene').value);
    clip = matches.find((x) => +x.parallel === Number(el('method').value));
    pause();
    el('seek').max = clip.steps;
    scrub(0);
    set(
      'comparison',
      clip.stopped
        ? '持续停车 4 秒后保持隔离，不计算提速'
        : '逐车 ' + fmt(matches[0].seconds) + ' s　/　按空间 ' + fmt(matches[1].seconds) + ' s',
    );
  }
  function aim() {
    for (const b of views) b.setAttribute('aria-pressed', String(b.dataset.eye === eye));
    carts.forEach((b, i) => b.setAttribute('aria-pressed', String(i === chosen)));
    view?.switchView(eye, chosen);
  }
  views.forEach(
    (b) =>
      (b.onclick = () => {
        eye = b.dataset.eye;
        aim();
      }),
  );
  carts.forEach(
    (b, i) =>
      (b.onclick = () => {
        chosen = i;
        if (eye !== 'front') eye = 'follow';
        aim();
      }),
  );
  el('scene').onchange = el('method').onchange = select;
  el('reset').onclick = () => {
    pause();
    scrub(0);
    eye = 'all';
    aim();
  };
  el('seek').oninput = (e) => {
    pause();
    scrub(Number(e.target.value));
  };
  el('play').onclick = () => {
    if (playing) return pause();
    if (t === clip.steps) scrub(0);
    playing = true;
    last = performance.now();
    set('play', '暂停');
  };
  el('near').onclick = () => {
    pause();
    scrub(clip.nearest);
  };
  el('next').onclick = () => {
    pause();
    scrub(clip.events.find((e) => e.t > t)?.t ?? clip.steps);
  };
  select();
  aim();
  function draw(ms) {
    if (!el('fleet').open || document.hidden) {
      if (playing) pause();
    } else {
      if (playing) scrub(t + (Math.max(0, Math.min(ms - last, 100)) * parseInt(el('speed').value)) / 2);
      view?.draw(frame, el('boxes').checked);
    }
    last = ms;
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
}

function track(id, left, right) {
  const tr = add(el(id), 'div');
  tr.className = 'track';
  add(tr, 'span', left);
  const area = add(tr, 'div');
  add(tr, 'span', right);
  return (start, end, css = '') => {
    const bar = add(area, 'i');
    bar.className = css;
    bar.style.left = start * 100 + '%';
    bar.style.width = (end - start) * 100 + '%';
  };
}
const labels = {
  regular2: '两路常规',
  regular3: '三路常规',
  regular4: '四路常规',
  mixed4: '四路故障混排',
  clean: '无干预',
  after_seat: '落座后重连',
  after_start: '启动后重连',
  after_complete: '读数后重连',
  before_permit: '放行前重连',
  post_lost: '写入确认丢失',
  stale: '旧凭证重放',
  blackout: '持续断联',
  wrong_seat: '座位错件',
  wrong_run: '运行号不符',
  wrong_file: '文件串单',
  wrong_values: '数值串单',
  wrong_permit: '取件许可串单',
  wrong_ack: '入账凭证串单',
  standby: '主机失联，备用可用',
  offline_b: '备用位离线',
  busy_b: '备用位已占',
  blackout_b: '两台均失联',
  third: '连续失联，启用 C',
  restart_b: '备用进程重启',
  swap_b: '备用位数值串单',
  wrong_site: '错站',
  unlocked: '未锁定',
  wrong_well: '错孔',
  uneven: '读数不均',
  jam: '卡住',
  start_lost: '启动确认丢失',
  late: '延迟放行',
  offline: '接收端离线',
  receipt_lost: '回执丢失',
  gap: '采样缺口',
  spinning: '设备未停',
  missing_zone: '缺区',
  reference: '参照异常',
  timeout: '放行超时',
  conflict: '入账冲突',
};
function queue(batches) {
  const groups = new Map();
  for (const batch of batches) {
    const key = ['regular', 'mixed'].includes(batch.group) ? batch.group + batch.width : batch.scene;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(batch);
  }
  option(
    'group',
    [...groups.keys()].map((k) => [k, labels[k]]),
  );
  const group = () => groups.get(el('group').value);
  const selected = () => group().filter((x) => x.batch === Number(el('batch').value));
  const state = (done, stop) => (done ? '结单' : stop === 'blocked' ? '未入场' : '保护停机');
  const issue = (r) => labels[r.fault || r.case] || '等待前单';
  function draw() {
    const b = selected().find((x) => x.spares === Number(el('capacity').value));
    const rows = b.rows
      .slice()
      .sort((a, b) => (a.ready ?? Infinity) - (b.ready ?? Infinity) || a.line - b.line);
    el('timeline').replaceChildren();
    el('outcomes').replaceChildren();
    for (const r of rows) {
      const item = r.item;
      const plot = track(
        'timeline',
        item,
        r.slot
          ? r.slot + ' · ' + (r.returned ? '已交权' : '隔离')
          : r.ready === null
            ? '准备中止'
            : '排队受阻',
      );
      plot(0, (r.ready ?? r.ticks) / b.makespan);
      if (r.slot) plot(r.grant / b.makespan, r.until / b.makespan, r.returned ? 'running' : 'held');
      row('outcomes', [
        item,
        issue(r),
        state(r.h2_closed, r.h2_stop),
        state(r.closed, r.stop),
        r.grant === null ? '—' : r.slot + ' · ' + r.grant,
        r.wait ?? '—',
        r.starts,
        r.returned ? '已确认' : '—',
      ]);
    }
    const added = rows.filter((r) => r.closed && !r.h2_closed).length;
    set(
      'out',
      '同批 ' +
        rows.length +
        ' 张，H2 结单 ' +
        rows.filter((r) => r.h2_closed).length +
        ' 张，H3 结单 ' +
        rows.filter((r) => r.closed).length +
        ' 张。' +
        (added ? '恢复 ' + added + ' 张原受阻单。' : '') +
        '未入场 ' +
        rows.filter((r) => r.stop === 'blocked').length +
        ' 张。',
    );
    option(
      'identity',
      rows.map((r, i) => [i, r.item + ' / ' + r.order]),
    );
    const recovered = rows.findIndex((r) => r.closed && !r.h2_closed);
    if (recovered >= 0) el('identity').value = String(recovered);
    function receipt() {
      const r = rows[+el('identity').value];
      set(
        'receipt',
        '分配位置 ' +
          (r.slot || '准备线') +
          '　·　运行号 ' +
          (r.run || '无') +
          '　·　' +
          (r.receipt ? '入账确认 ' + r.receipt : '未确认入账') +
          '　·　' +
          (r.stop ? '停止记录 ' + r.stop : '已核对物件与结果'),
      );
    }
    el('identity').onchange = receipt;
    receipt();
  }
  function loadBatch() {
    const old = el('capacity').value;
    option(
      'capacity',
      selected().map((b) => [b.spares, b.spares === 1 ? 'A ＋ 备用 B' : 'A ＋ 备用 B、C']),
    );
    if (selected().some((x) => x.spares === Number(old))) el('capacity').value = old;
    draw();
  }
  function loadGroup() {
    option(
      'batch',
      [...new Set(group().map((x) => x.batch))].map((k) => [k, '第 ' + k + ' 批']),
    );
    loadBatch();
  }
  function example() {
    const found = groups
      .get('mixed4')
      .find((b) => b.rows.some((r) => r.slot === 'C' && r.closed && !r.h2_closed));
    el('group').value = 'mixed4';
    loadGroup();
    if (found) {
      el('batch').value = found.batch;
      loadBatch();
      el('capacity').value = '2';
      draw();
    }
  }
  el('group').onchange = loadGroup;
  el('batch').onchange = loadBatch;
  el('capacity').onchange = draw;
  el('example').onclick = example;
  example();
}
async function stock() {
  const names = {
    normal: '常规往返',
    wait: '延迟完成',
    restart: '设备重启',
    shift: '到站前移位',
    displaced: '重启后移位',
    identity: '物件错码',
    occluded: '遮挡',
    timeout: '放行超时',
    missing_tip: '第二支缺货',
    full: '废弃位已满',
  };
  const reasons = {
    localization: '定位失效',
    identity: '物件号不匹配',
    unreadable: '遮挡后仍不可读',
    timeout: '未获放行',
    out_of_stock: '新枪头缺货',
    waste_full: '废弃位已满',
  };
  const kind = { station: '站口', sample: '空件', empty: '空位' };
  option('mission', Object.entries(names));
  async function read() {
    const mode = el('mission').value;
    const r = await unpack(LAB.frames[mode]);
    if (mode !== el('mission').value) return;
    option(
      'frame',
      r.images.map((im, i) => [
        i,
        fmt(im.t) +
          ' s　' +
          kind[im.kind] +
          '　' +
          (im.read?.[0] ?? (im.kind === 'empty' ? '查空位' : '未读出')),
      ]),
    );
    function photo() {
      const im = r.images[+el('frame').value];
      el('rgb').src = 'data:image/png;base64,' + im.png;
      set(
        'stamp',
        fmt(im.t) +
          ' s　/　' +
          (im.read
            ? im.read[0] + '　横向偏差 ' + fmt(im.read[1] * 1000) + ' mm'
            : im.kind === 'empty'
              ? '查空位，不解码'
              : '未读出标签'),
      );
    }
    el('frame').onchange = photo;
    photo();
    set('item', r.item + '　/　' + r.holder);
    set(
      'status',
      (r.closed ? '已结单' : reasons[r.reason] + '，已停机') +
        '。完成 ' +
        r.moves.length +
        ' 次转移，记录 ' +
        r.images.length +
        ' 帧。',
    );
    el('tips').replaceChildren();
    const events = LAB.stock.filter((e) => e.job === r.order);
    r.volumes.forEach((v, i) => {
      const cleared = r.trace.some((e) => e.event === 'eject' && e.tip === 'tip' + i);
      add(
        el('tips'),
        'div',
        (i ? '正位移头' : '空气头') +
          '　' +
          v.target +
          ' µL　偏差 ' +
          fmt(v.error_ul, 3) +
          ' µL' +
          (cleared ? '　已退头' : '　未退头'),
      );
    });
    set(
      'exchanges',
      r.package
        ? '枪头盒 ' +
            r.package[0] +
            ' 与废弃位 ' +
            r.package[1] +
            ' 共 ' +
            events.length +
            ' 条台账。' +
            (events.filter((e) => ['empty', 'waste'].includes(e.action)).length === 2
              ? '已分别确认空盒与废弃物。'
              : '待核对清退。')
        : r.moves.length
          ? '独立故障工位，未动用常规盒。'
          : '未进入耗材工位。',
    );
  }
  el('mission').onchange = () => read().catch(fail);
  await read();
}
function meter() {
  option('target', [['all', '全部体积'], ...[150, 200, 350, 420].map((k) => [k, k + ' µL'])]);
  function draw() {
    const more = el('trial').value === '1';
    const data = more ? LAB.extra.metrics : LAB.report.volume.results;
    const key = el('target').value;
    if (key === 'all') el('level').value = '';
    el('level').disabled = key === 'all';
    const sub = key + el('level').value;
    el('metrics').replaceChildren();
    el('bars').replaceChildren();
    for (const [name, groups] of Object.entries(data)) {
      const m = groups[sub];
      row('metrics', [
        name,
        m.total - m.failed + ' / ' + m.total,
        fmt(m.mae, 3),
        fmt(m.p95, 3),
        fmt(m.maximum, 3),
      ]);
      track('bars', name, fmt(m.p95, 3) + ' µL')(0, Math.min(1, m.p95 / 2));
    }
    set(
      'decision',
      more
        ? '补充组的八个非零阈值均在开发时出现回退，按预登记规则保留 C3。独立复测 ' +
            LAB.extra.metrics.C3.all.total +
            ' 单，启用新补偿 ' +
            LAB.extra.switches +
            ' 次。'
        : 'MO3 总体平均误差降低，350 与 420 µL 的 P95 升高。' +
            LAB.report.volume.worse_c3 +
            ' 单的绝对误差高于 C3，原基线保留。',
    );
  }
  for (const id of ['target', 'level', 'trial']) el(id).onchange = draw;
  draw();
}
function fail(error) {
  console.error(error);
  set('failure', '记录加载失败。请用支持 gzip 解压的浏览器打开完整目录。');
}
async function start() {
  meter();
  await Promise.all([unpack(LAB.fleet).then(fleet), unpack(LAB.queues).then(queue), stock()]);
  jump(location.hash);
  mark();
}
start().catch(fail);

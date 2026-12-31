import { pistonArea } from './flow.js';
import { names, inRange } from './policy.js';
import { supported, faults, media, stages, config, validate, plan, sample } from './engine.js';
import { model } from './model.js';
const $ = (id) => document.getElementById(id);
const scene = model($('world'));
let batch = null;
function endBatch() {
  batch = null;
  $('batch').textContent = '连续演示 ▶';
  $('hint').textContent = '拖动旋转 · 滚轮缩放';
}
function nextBatch() {
  const i = batch.index++;
  choose([0, 1, 3, 4, 5, 2][i], batch.stock);
  $('batch').textContent = '退出连续 ' + (i + 1) + '/6';
  $('hint').textContent = '连续任务 · 每轮外部更换接收器与液源';
  play(true);
}
$('batch').onclick = () => {
  if (batch) {
    play(false);
    endBatch();
    return;
  }
  batch = { index: 0, stock: undefined };
  nextBatch();
};
let id = 0,
  run,
  t = 0,
  last,
  playing = false,
  dirty = true,
  trace = [];
const mass = (n) => n.toFixed(1) + ' <span>mg</span>';
const row = (title, v) => '<div class="data">' + title + '<b>' + v + '</b></div>';
function play(on) {
  playing = on;
  last = performance.now();
  $('play').textContent = on ? 'Ⅱ' : '▶';
  $('play').ariaLabel = on ? '暂停' : '播放';
}
function draw() {
  const s = sample(run, t),
    { c } = run;
  scene.draw(run, s);
  $('stage').textContent =
    '0' + (s.e.stage + 1) + ' / 08　' + media[c.id].name + '　→　' + (c.tube ? 'EP 管' : '烧杯');
  $('action').textContent = s.e.label;
  $('axes').textContent = s.pos.map((v, i) => 'XYZ'[i] + ' ' + v.toFixed(1)).join('　') + ' mm';
  $('mass').innerHTML = mass(s.reading);
  $('load').innerHTML = s.coarse === null ? '—' : s.coarse + ' <span>mg</span>';
  const missed = s.e.kind === 'finish' && !run.ok;
  const held = s.e.kind === 'stop' || missed;
  if (missed) $('action').textContent = '误放行 · 事后核验失败';
  $('action').classList.toggle('bad', held);
  $('safety').classList.toggle('hold', held);
  $('device').textContent =
    names[run.slot] +
    (run.pd ? ' 正位移' : run.powder ? '' : ' 空气置换') +
    ' · ' +
    (s.mounted ? '已锁紧' : '工具库');
  $('interlock').textContent = missed
    ? '异物 ' + s.foreign.toFixed(2) + ' mg'
    : held
      ? '禁止交付'
      : s.e.kind === 'finish'
        ? '归位完成'
        : !s.checked
          ? '等待联锁'
          : run.powder
            ? '专瓶 · 批次 ' + c.lot
            : s.tip
              ? (run.pd ? 'CP1000 #' : '过滤枪头 #') + s.tips
              : '接口已核验';
  const powder = run.powder,
    limited = run.h?.limited;
  const k = s.e.kind;
  const service = run.c.fault === 'purge';
  const sampling = ['sample', 'settle'].includes(k);
  $('process').hidden = !powder && !limited;
  $('processBar').style.background = '';
  if (powder) {
    const closed = s.sealed && !['dose', 'discard'].includes(k);
    $('processTitle').textContent =
      k === 'seal' ? '出料口 · 关闭中' : closed ? '出料口 · 已密封' : '出料口 · 未密封';
    $('processValue').textContent = s.waste.toFixed(3) + ' mg 排废';
    $('processNote').textContent =
      service && s.e.stage >= 5
        ? '维护清理 · 不放行'
        : held
          ? '停止交付'
          : s.e.stage >= 5
            ? '针道留存 ' + (s.retained + s.load).toFixed(3) + ' mg'
            : '正常任务 · 关阀直返';
    $('processBar').style.width = (k === 'seal' ? 100 * s.u : closed ? 100 : 0) + '%';
  } else if (run.pd) {
    const stroke = Math.max(0, s.load - s.film) / c.rho / pistonArea;
    $('processTitle').textContent = 'L2 正位移 · ' + s.pressure.toFixed(2) + ' kPa';
    $('processValue').textContent = stroke.toFixed(2) + ' mm 行程';
    $('processNote').textContent =
      k === 'sample'
        ? '活塞限速 ' + run.h.rate.toFixed(1) + ' µL/s'
        : k === 'dose' && s.e.command_uL < 100
          ? '小行程补加 · 未标定'
          : (s.load / c.rho).toFixed(1) + ' µL · 毛细管活塞';
    $('processBar').style.width = Math.min(100, s.load / c.rho / 10) + '%';
    $('processBar').style.background = '#514cb1';
  } else if (limited) {
    $('processTitle').textContent =
      sampling || s.pressure < -0.01
        ? '气垫表压 · ' + s.pressure.toFixed(2) + ' kPa'
        : '高黏度 · ' + c.prop + ' mPa·s';
    $('processValue').textContent = (s.load / c.rho).toFixed(1) + ' µL 枪内';
    $('processNote').textContent =
      k === 'sample'
        ? '活塞限速 ' + run.h.rate.toFixed(1) + ' µL/s'
        : k === 'settle'
          ? '活塞静止 · 液柱继续上升'
          : s.film + s.tipWaste > 0
            ? '模拟挂壁 ' + (s.film + s.tipWaste).toFixed(2) + ' mg'
            : '限速吸取 · 浸没后再提起';
    $('processBar').style.width = Math.min(100, (s.load / c.target) * 100) + '%';
  }
  $('gap').innerHTML = s.delta === null ? '—' : mass(s.delta);
  $('scale').textContent = s.e.kind === 'weigh' ? '天平稳定中' : '固定天平 · 0.1 mg';
  $('seek').value = t;
  $('time').textContent = t.toFixed(1) + ' / ' + run.end.toFixed(1) + ' s';
  [...$('steps').children].forEach((b, i) => b.classList.toggle('on', i === s.e.stage));
  const x = (230 * t) / run.end,
    y = 60 - (49 * s.reading) / c.target;
  const points = trace.slice(0, Math.floor((t / run.end) * 230) + 1).join(' ') + ' ' + x + ',' + y;
  $('plot').innerHTML =
    '<path stroke="#ad7443" stroke-dasharray="4 3" d="M0 11H230"/>' +
    '<polygon fill="#d4efeb" points="0,60 ' +
    points +
    ' ' +
    x +
    ',60"/>' +
    '<polyline fill="none" stroke="#00796e" stroke-width="2" points="' +
    points +
    '"/><circle fill="#00796e" cx="' +
    x +
    '" cy="' +
    y +
    '" r="3"/>';
  const count = (kind) => run.events.filter((e) => e.kind === kind && e.b.t <= t).length;
  $('audit').innerHTML =
    row('目标 / 分配次数', c.target + ' mg · ' + count('dose') + ' 次') +
    row('来源减少', (run.initial - run.carried - s.src).toFixed(2) + ' mg') +
    row(
      powder ? '针道留存' : '随枪头丢弃',
      (powder ? s.retained + s.load : s.tipWaste).toFixed(3) + ' mg',
    ) +
    row('排废 / 洒落', s.waste.toFixed(2) + ' / ' + s.spill.toFixed(2) + ' mg') +
    row(
      '交付核验',
      missed
        ? '误放行'
        : held
          ? '已隔离'
          : s.e.stage === 7
            ? (run.ok ? '通过' : '未通过') + ' · ' + s.cup.toFixed(2) + ' mg'
            : '待完成',
    );
  dirty = false;
}
function seek(time) {
  play(false);
  t = Math.max(0, Math.min(time, run.end));
  draw();
}
function view(v) {
  scene.view(v);
  dirty = true;
  for (let b of $('views').children) b.classList.toggle('on', b.dataset.mode === v);
}
function update(previous) {
  play(false);
  const c = {
    id,
    head: $('head').value,
    fault: $('fault').value,
    lot: 'A',
    target: $('target').valueAsNumber,
    rho: $('rho').valueAsNumber,
    prop: $('prop').valueAsNumber,
    tube: $('vessel').value === 'ep',
  };
  for (const opt of $('fault').options) opt.disabled = !supported(c, opt.value);
  if (!supported(c, c.fault)) $('fault').value = c.fault = 'none';
  const error = validate(c);
  $('pair').disabled = !!error || media[id].powder || !inRange(c) || c.fault !== 'none';
  $('error').textContent = error;
  for (const b of [$('play'), $('run'), $('seek'), $('reset'), $('record'), ...$('steps').children])
    b.disabled = !!error;
  $('volume').textContent = error ? '' : '约 ' + (c.target / c.rho).toFixed(1) + ' µL';
  $('tol').textContent = error ? '' : '容差 ±' + (c.target * 0.002).toFixed(2) + ' mg';
  if (error) return;
  run = plan(c, previous);
  $('steps').children[5].textContent = run.powder ? (c.fault === 'purge' ? '清理' : '关阀') : '清退';
  if (!run.powder)
    $('assume').textContent = run.pd
      ? 'L2 正位移 · CP1000，微量补加为仿真假设。'
      : run.h.limited
        ? '高黏度模型 · 限压慢吸、浸没等待、慢速提离。'
        : '预设参考 20 °C。颜色仅用于区分样品。';
  trace = Array.from(
    { length: 231 },
    (_, i) => i + ',' + (60 - (49 * sample(run, (i / 230) * run.end).reading) / c.target),
  );
  $('seek').max = run.end;
  for (const [i, b] of [...$('steps').children].entries())
    b.disabled = !run.events.some((e) => e.stage === i);
  seek(0);
}
function choose(i, previous) {
  id = i;
  $('fault').value = 'none';
  const c = config(i),
    p = media[i].powder;
  [...$('materials').children].forEach((b, n) => b.classList.toggle('on', n === i));
  for (const k of ['rho', 'prop', 'target']) $(k).value = c[k];
  $('rhoLabel').textContent = p ? '堆积密度' : '密度';
  $('propLabel').textContent = p ? '流动系数 · 0.1–1' : '动力黏度 · mPa·s';
  $('assume').textContent = p
    ? i === 3
      ? '堆积密度参考氯化钠样品。流动系数为假设值。'
      : '惰性颗粒代理。堆积密度和流动系数均为假设值。'
    : '预设参考 20 °C。颜色仅用于区分样品。';
  $('head').disabled = p;
  $('head').value = 'auto';
  $('head').options[0].textContent = p ? '专属粉末头' : '自动选择';
  $('vessel').value = c.tube ? 'ep' : 'cup';
  $('vessel').options[0].disabled = p;
  view('auto');
  update(previous);
}
for (const [key, text] of Object.entries(faults)) $('fault').add(new Option(text, key));
media.forEach((m, i) => {
  const b = document.createElement('button');
  b.innerHTML = m.name + '<span>' + m.tag + '</span>';
  b.onclick = () => {
    endBatch();
    choose(i);
  };
  $('materials').append(b);
});
stages.forEach((stage, i) => {
  const b = document.createElement('button');
  b.textContent = stage;
  b.onclick = () => {
    const kind = [
      'lock',
      'sample',
      'move',
      'dose',
      'compare',
      run.powder ? (run.c.fault === 'purge' ? 'discard' : 'seal') : 'eject',
      'unlock',
      'finish',
    ][i];
    const e =
      run.events.find((e) => e.stage === i && e.kind === kind && (i !== 2 || e.label === '水平转移')) ||
      run.events.find((e) => e.stage === i);
    seek(i === 7 ? run.end : e.a.t + [0.85, 0.84, 0.5, 0.67, 0.9, 0.47, 0.7, 1][i] * (e.b.t - e.a.t));
  };
  $('steps').append(b);
});
for (const b of $('views').children) b.onclick = () => view(b.dataset.mode);
for (const k of ['rho', 'prop', 'target', 'vessel', 'fault', 'head'])
  $(k).oninput = () => {
    endBatch();
    update();
  };
$('defaults').onclick = () => {
  endBatch();
  choose(id);
};
$('play').onclick = () => {
  if (t === run.end) t = 0;
  play(!playing);
};
$('reset').onclick = () => seek(0);
$('run').onclick = () => {
  seek(0);
  play(true);
};
$('seek').oninput = () => seek(+$('seek').value);
function info(title, html) {
  play(false);
  $('heading').textContent = title;
  $('info').innerHTML = html;
  $('dialog').showModal();
}
$('close').onclick = () => $('dialog').close();
$('record').onclick = () => {
  const done = run.events.filter((e) => e.b.t <= t);
  info(
    '动作记录 · ' + media[id].name,
    '<p>仅显示已完成的动作。时间为仿真秒数，质量单位为 mg。粗称列显示最近一次稳定值。</p><pre id="log">结束时间     粗称      天平    动作\n' +
      done
        .map(
          (e) =>
            [e.b.t.toFixed(2), e.b.coarse == null ? '—' : String(e.b.coarse), e.b.reading.toFixed(1)]
              .map((x) => x.padStart(8))
              .join(' ') +
            '    ' +
            e.label,
        )
        .join('\n') +
      '</pre><button id="export">导出已完成动作 · JSON</button>',
  );
  $('export').onclick = () => {
    const log = {
      simulation: 'T03-v5.2',
      material: media[id].name,
      config: run.c,
      units: {
        pos: 'mm (XYZ)',
        t: 's',
        mass: 'mg',
        rho: 'g/mL',
        prop: media[id].powder ? 'dimensionless' : 'mPa·s',
      },
      initial_mg: run.initial,
      carried_mg: run.carried,
      flow_model: run.h,
      as_of_s: t,
      completed: done,
      accepted: t === run.end ? run.accepted : null,
      verified: t === run.end ? run.ok : null,
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(log, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.download = 'T03-v5.2-' + media[id].name + '-' + run.c.target + 'mg.json';
    a.href = url;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
};
$('pair').onclick = () => {
  const c = run.c;
  const pair = ['air', 'pd'].map((head) => plan({ ...c, head }));
  const metric = (title, fn) =>
    '<tr><td>' + title + '</td>' + pair.map((r) => '<td>' + fn(r) + '</td>').join('') + '</tr>';
  info(
    '双头对照 · ' + media[id].name + ' / ' + c.target + ' mg',
    '<p>两次独立仿真均从初始库存出发。' +
      c.prop +
      ' mPa·s，' +
      c.rho +
      ' g/mL，容差 ±' +
      run.tolerance.toFixed(2) +
      ' mg。</p>' +
      '<table class="pairTable"><tr><th>单次仿真</th><th>L1 空气置换</th><th>L2 正位移</th></tr>' +
      metric('核验', (r) => (r.ok ? '通过' : '隔离')) +
      metric('交付偏差 (mg)', (r) => (r.final.cup - c.target).toFixed(3)) +
      metric('排废合计 (mg)', (r) => r.final.waste.toFixed(3)) +
      metric('其中挂液 (mg)', (r) => r.final.tipWaste.toFixed(3)) +
      metric('吸取及等待 (s)', (r) =>
        r.events
          .filter((e) => ['sample', 'settle'].includes(e.kind))
          .reduce((n, e) => n + e.b.t - e.a.t, 0)
          .toFixed(2),
      ) +
      metric('累计时间 (s)', (r) => r.end.toFixed(2)) +
      '</table><p>偏差取自仿真账本。若任务隔离，时间和排废只计至停机。L2 标称范围 100–1,000 µL，微量补加未经实物验证。</p><button id="swap" class="primary">播放' +
      (run.pd ? '空气置换' : '正位移') +
      '过程</button>',
  );
  $('swap').onclick = () => {
    $('dialog').close();
    endBatch();
    $('head').value = run.pd ? 'air' : 'pd';
    update();
    play(true);
  };
};
$('spec').onclick = () =>
  info(
    '模型与规格',
    '<p>三轴行程 300 × 300 × 180 mm。坐标以名义出料口为基准。快换器参考 ATI QC-001，直径 45 mm，耦合高度 16.9 mm。对接时核验身份、批次、接触历史和锁紧信号。</p>' +
      '<p>L1 使用过滤枪头，L2 使用独立毛细管和接液活塞，余液和用过的枪头分别收集。粉末采用各自专属的 16 mL 储瓶与 2.5 mm 分配针。正常分配后关闭出料口，留粉封存在专瓶针道内，同批次下次优先使用。仅异常清理前往废粉口，随后隔离。</p>' +
      '<p>黏度 ≥100 mPa·s 且目标在 100–950 µL 时自动选 L2。Gilson CP1000 长 70.4 mm，尖端内径 1.02 mm。自动驱动和小于 100 µL 的补加未经标定。两种头均模拟流阻、弹性滞后和挂壁。工具粗称假设 1 mg 分度，固定天平按 0.1 mg 读数。比较每次工具失重与接收增重，差值超过 1.6 mg 即停机。演示容差 ±0.2%。</p>' +
      '<p>单次运行默认重置。连续演示在六个任务间保留枪头消耗、工具状态和专瓶库存，外部更换液源和接收容器。残留标志为模拟信号，不能证明实物洁净。仿真未连接硬件。<a href="README.md" target="_blank">规格与测试</a></p>',
  );
scene.controls.addEventListener('change', () => {
  dirty = true;
});
scene.controls.addEventListener('start', () => {
  for (const b of $('views').children) b.classList.remove('on');
});
new ResizeObserver(() => {
  dirty = true;
}).observe($('world'));
function tick(now) {
  if (playing) {
    t = Math.min(run.end, t + (Math.max(0, now - last) / 1000) * parseFloat($('speed').value));
    last = now;
    if (t === run.end) {
      play(false);
      if (batch && batch.index < 6 && run.accepted) {
        batch.stock = run.stock;
        nextBatch();
      } else if (batch) endBatch();
    }
    dirty = true;
  }
  if (dirty) draw();
  requestAnimationFrame(tick);
}
choose(2);
requestAnimationFrame(tick);
window.station = {
  choose,
  seek,
  view,
  get plan() {
    return run;
  },
};

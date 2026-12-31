import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { armModel } from '../../../library/models/ur12e-v1.js';
const $ = (id) => document.getElementById(id);
const { frames, layout, cases, metrics } = STUDY;
const scene = new T.Scene(),
  camera = new T.OrthographicCamera(-1, 1, 1, -1, 1, 16000);
const renderer = new T.WebGLRenderer({ canvas: document.querySelector('canvas'), antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setClearColor(0xe9edf3);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFSoftShadowMap;
camera.up.set(0, 0, 1);
const orbit = new OrbitControls(camera, renderer.domElement);
orbit.maxPolarAngle = Math.PI * 0.49;
orbit.minZoom = 0.5;
orbit.maxZoom = 5;
const sun = new T.DirectionalLight(0xfff9ef, 2.1);
sun.position.set(700, -1200, 2600);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, {
  left: -2300,
  right: 2300,
  top: 2300,
  bottom: -2300,
  near: 200,
  far: 6200,
});
sun.shadow.normalBias = 2;
scene.add(sun, new T.HemisphereLight(0xf6fbff, 0xc4ccd6, 1.85));
let root,
  move,
  rows,
  key,
  playing = false,
  pitch;
const notes = {
  near: 'A → B → C → B → A，全程检查 189 个位置。三个交接点横跨 1,600 mm，超出当前龙门的 500 mm 行程。',
  blocked: '横移高度 160 mm。工具包络在 X = −575 mm 处与 260 mm 高的障碍重叠，回放停在前一个位置。',
  raised: '横移高度提高至 380 mm 后，279 个采样位置均有连续解，工具包络避开指定障碍。',
  wide: '最外站距固定底座的水平距离约 1,523 mm。首个位置无解，图中只标基座与目标，不绘制虚构姿态。',
  slide: '基座沿 X 轴在 −600、0、600 mm 三处停靠。全程增加 4 次滑台移位，滑动时保持工具抬起。',
  side: '单独检查沿 Y 方向水平伸入 120 mm 再退出。没有演算从朝下姿态转向侧面的过程。',
};
function box(x, y, z, w, d, h, color) {
  const m = new T.Mesh(
    new T.BoxGeometry(w, d, h),
    new T.MeshStandardMaterial({ color, roughness: 0.62 }),
  );
  m.position.set(x, y, z);
  m.receiveShadow = m.castShadow = true;
  root.add(m);
  return m;
}
function label(text, x, y, z) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 96;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#34465a';
  ctx.beginPath();
  ctx.roundRect(0, 0, 256, 96, 18);
  ctx.fill();
  ctx.fillStyle = 'white';
  ctx.textAlign = 'center';
  ctx.font = 'bold 58px Arial';
  ctx.fillText(text, 128, 68);
  const map = new T.CanvasTexture(c);
  map.colorSpace = T.SRGBColorSpace;
  const s = new T.Sprite(new T.SpriteMaterial({ map, depthTest: false }));
  s.renderOrder = 5;
  s.position.set(x, y, z);
  s.scale.set(230, 86, 1);
  root.add(s);
}
function table(x, name) {
  const y = layout.station_y_mm;
  box(x, y, -25, 740, 590, 50, 0xf9fbfd);
  box(x, y, -62, 725, 565, 28, 0x8b9aad);
  for (const dx of [-320, 320])
    for (const dy of [-240, 240]) box(x + dx, y + dy, -225, 48, 48, 310, 0x96a7ba);
  box(x, y, 2, 180, 128, 4, 0x89a4ab);
  box(x, y, 5, 70, 80, 2, 0xe1e8ed);
  label(name, x + 214, y - 184, 32);
}
function draw() {
  renderer.render(scene, camera);
}
function fit() {
  const w = $('stage').clientWidth,
    h = $('stage').clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  const size = Math.max(key === 'side' ? 1550 : 1630, ((pitch * 2 + 1170) * h) / w);
  camera.top = size / 2;
  camera.bottom = -camera.top;
  camera.right = (size * w) / h / 2;
  camera.left = -camera.right;
  camera.updateProjectionMatrix();
  draw();
}
function reset(top = false) {
  camera.zoom = 1;
  orbit.target.set(0, 400, 137);
  camera.position.set(
    ...(top ? [0, 399, 4500] : key === 'side' ? [3100, -650, 1250] : [900, -2950, 1690]),
  );
  orbit.update();
  fit();
}
function show(i) {
  $('step').value = i;
  $('count').textContent = rows.length ? i + 1 + ' / ' + rows.length : '无解';
  if (!rows.length) {
    $('read').textContent = '固定底座　·　超出范围';
    draw();
    return;
  }
  const [phase, points] = rows[i],
    [x, y, z] = points.at(-1);
  move(points);
  const [op, station] = phase.split('_');
  const stage = {
    above: '到站',
    seat: '下降',
    lift: '抬升',
    slide: '基座平移',
    standby: '就绪',
    enter: '伸入',
    withdraw: '退出',
  }[op];
  $('read').textContent =
    stage + ' ' + (station || '') + '　·　XYZ  ' + [x, y, z].map(Math.round).join(' / ') + ' mm';
  draw();
}
function stop() {
  playing = false;
  $('play').textContent = '播放';
}
function load() {
  stop();
  if (root) {
    root.traverse((m) => {
      m.geometry?.dispose();
      m.material?.map?.dispose();
      m.material?.dispose();
    });
    scene.remove(root);
  }
  key = $('scenario').value;
  rows = frames[key];
  root = new T.Group();
  scene.add(root);
  const side = key === 'side',
    config = cases[key];
  pitch = side ? 0 : config.pitch_mm;
  const rail = config?.rail_half_mm || 0;
  box(0, 0, -240, rail * 2 + 360, 274, 280, 0x8393a4);
  box(0, 0, -50, rail * 2 + 380, 290, 100, 0x465771);
  if (rail) for (const y of [-110, 110]) box(0, y, 2, rail * 2 + 205, 24, 6, 0xcfdce5);
  if (side) {
    table(0, 'B');
    for (const x of [-170, 170]) box(x, 855, 175, 35, 125, 350, 0x8198a8);
    box(0, 855, 372, 375, 125, 44, 0x52657e);
  } else {
    layout.stations.forEach((name, i) => table((i - 1) * pitch, name));
    if (config.obstacle) {
      const [x, y, z, w, d, h] = layout.obstacle_xyz_size_mm;
      box(x, y, z + h / 2, w, d, h, 0xb46656);
    }
    const point = metrics[key].arm.xyz_mm;
    if (point) {
      const m = new T.Mesh(new T.SphereGeometry(30), new T.MeshBasicMaterial({ color: 0xb63b31 }));
      m.position.set(...point);
      root.add(m);
    }
  }
  if (rows.length) {
    move = armModel(T, root, side);
    const pts = rows.map((r) => new T.Vector3(...r[1].at(-1)));
    const line = new T.Line(
      new T.BufferGeometry().setFromPoints(pts),
      new T.LineDashedMaterial({ color: 0xa6473b, dashSize: 24, gapSize: 12 }),
    );
    line.computeLineDistances();
    root.add(line);
  }
  $('note').textContent = notes[key];
  $('step').max = Math.max(0, rows.length - 1);
  $('play').disabled = $('step').disabled = !rows.length;
  reset();
  show(0);
}
let timer;
$('play').onclick = () => {
  clearInterval(timer);
  if (playing) {
    stop();
    return;
  }
  if (+$('step').value === rows.length - 1) show(0);
  playing = true;
  $('play').textContent = '暂停';
  timer = setInterval(
    () => {
      if (!playing) {
        clearInterval(timer);
        return;
      }
      const i = +$('step').value + 1;
      show(i);
      if (i === rows.length - 1) stop();
    },
    key === 'side' ? 200 : 45,
  );
};
$('step').oninput = (e) => {
  stop();
  show(+e.target.value);
};
$('scenario').onchange = load;
$('reset').onclick = () => reset();
$('plan').onclick = () => reset(true);
$('toggle').onclick = () => {
  $('toggle').setAttribute('aria-expanded', !document.body.classList.toggle('hide'));
};
$('view').ontoggle = () => {
  if (!$('view').open) stop();
};
orbit.addEventListener('change', draw);
new ResizeObserver(fit).observe($('stage'));
load();

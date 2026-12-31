import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
const $ = (id) => document.getElementById(id);
const names = {
  standby: '准备',
  approach: '接近',
  lift: '提起与撤出',
  verify: '等候稳定',
  deliver: '转运与落座',
  grasp: '夹紧',
  open: '松指',
  withdraw: '退出',
  dock: '对接',
  return: '移回',
  clear: '撤离',
  park: '归架',
  proof: '试提',
  use: '移出工具',
  over_rack: '移至架上',
  release: '松指',
  operate: '沿机构运动',
  lower: '下降',
  turn: '翻转',
  restore: '反转复位',
  extent: '到达行程',
  closed: '闭合复核',
  lock: '锁定',
  follow: '跟随复核',
  unlock: '解锁',
  parked: '归架复核',
  rest: '落座复核',
};
const notes = {
  cross: '从 A 经 B 到 C，再经 B 返回 A。每一程都松指、复核落座，再重新夹取。灰红色方柱高 260 mm。',
  side: '从侧面送入空盒，退出后再取回。注意退指时掌部与支座的间隙。',
  change: '依次取放平指和阶梯指。两次试提后分别归架，手指固定张开。',
  drawer: '拉出抽屉，再沿同一条直线推回。橙色部分是把手。',
  door: '沿铰链圆弧转动手腕，保持两指接触，再关门退出。',
  screw: '旋转同时抬升，沿模拟螺纹退回。盖子始终连接在座上。',
  lid: '夹住凸耳绕水平轴打开翻盖，再沿弧线合回。这里只测角度。',
  invert: '空件离座后翻转，再反向复位。深色条标出了原来的上沿。',
  rack: '从低位取出，放到高位并退指，再回到低位。两层中心相距 300 mm。',
};
async function start() {
  const bytes = Uint8Array.from(atob(STUDY), (c) => c.charCodeAt(0));
  const data = await new Response(
    new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')),
  ).json();
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-1, 1, 1, -1, 1, 16000);
  const renderer = new T.WebGLRenderer({ canvas: document.querySelector('canvas'), antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setClearColor(0xe9edf3);
  camera.up.set(0, 0, 1);
  const orbit = new OrbitControls(camera, renderer.domElement);
  orbit.maxPolarAngle = Math.PI * 0.5;
  orbit.minZoom = 0.45;
  orbit.maxZoom = 12;
  const sun = new T.DirectionalLight(0xfff9ef, 2.25);
  sun.position.set(700, -1200, 2000);
  scene.add(sun, new T.HemisphereLight(0xf6fbff, 0xbbc8dc, 1.85));
  const grid = new T.GridHelper(3000, 30, 0xb4bece, 0xcfd7e2);
  grid.rotateX(Math.PI / 2);
  grid.position.z = -15;
  scene.add(grid);
  let task,
    record,
    root,
    meshes,
    index,
    tracking,
    target,
    adapter,
    playing = false,
    time,
    prev;
  const center = new T.Vector3(),
    matrix = new T.Matrix4();
  function draw() {
    renderer.render(scene, camera);
  }
  function resize() {
    const w = $('stage').clientWidth,
      h = $('stage').clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    const height = tracking
      ? Math.max(245, (325 * h) / w)
      : task === 'cross'
        ? Math.max(1190, (2110 * h) / w)
        : Math.max(1080, (1400 * h) / w);
    camera.top = height / 2;
    camera.bottom = -camera.top;
    camera.right = (height * w) / h / 2;
    camera.left = -camera.right;
    camera.updateProjectionMatrix();
    draw();
  }
  function pose(i) {
    index = i;
    const f = record.frames[i];
    meshes.forEach((mesh, j) => {
      mesh.position.fromArray(f.xyz[j]);
      const a = f.rotation[j];
      matrix.set(a[0], a[1], a[2], 0, a[3], a[4], a[5], 0, a[6], a[7], a[8], 0, 0, 0, 0, 1);
      mesh.quaternion.setFromRotationMatrix(matrix).normalize();
    });
    if (tracking) {
      center.copy(meshes[target < 0 ? adapter : target].position);
      if (target < 0) center.z -= 70;
      camera.position.add(center.clone().sub(orbit.target));
      orbit.target.copy(center);
    }
    $('step').value = i;
    $('count').textContent = f.t.toFixed(2) + ' / ' + record.seconds.toFixed(2) + ' s';
    $('read').textContent =
      names[f.phase] +
      (task === 'change'
        ? '　·　' + (f.active[0] ? '平指锁定' : f.active[1] ? '阶梯指锁定' : '未锁定')
        : '');
    orbit.update();
    draw();
  }
  function view(close) {
    tracking = close;
    orbit.target.set(0, task === 'cross' ? 370 : 400, 350);
    const direction = close
      ? task === 'screw'
        ? [1, -1, 1.6]
        : [1.3, -0.76, 0.6]
      : task === 'cross'
        ? [0.34, -1, 0.48]
        : [1, -0.54, 0.42];
    camera.position.fromArray(direction).normalize().multiplyScalar(3550).add(orbit.target);
    camera.zoom = 1;
    pose(index);
    resize();
  }
  function stop() {
    playing = false;
    $('play').textContent = '播放';
  }
  function seek(i) {
    stop();
    time = record.frames[i].t;
    pose(i);
  }
  function color(name) {
    if (/^(target|flat|stem|pad)/.test(name)) return 0xe1812e;
    if (/^arm[12]/.test(name)) return 0x7394b2;
    if (name.startsWith('arm')) return 0x355776;
    if (name === 'tower') return 0xbd8174;
    if (/^(left|right)/.test(name)) return 0x25867e;
    if (/^(head|palm|adapter)/.test(name)) return 0x27394d;
    return name === 'panel' ? 0x96acb8 : 0x8d9aaf;
  }
  function change() {
    stop();
    if (root) {
      scene.remove(root);
      root.traverse((o) => {
        o.geometry?.dispose();
        o.material?.dispose();
      });
    }
    root = new T.Group();
    scene.add(root);
    task = $('scenario').value;
    record = data[task];
    tracking = false;
    meshes = record.geom.map(([name, type, [x, y, z]]) => {
      let shape;
      if (type === 6) shape = new T.BoxGeometry(x * 2, y * 2, z * 2);
      else if (type === 3) shape = new T.CapsuleGeometry(x, y * 2, 10, 32).rotateX(Math.PI / 2);
      else if (type === 5) shape = new T.CylinderGeometry(x, x, y * 2, 36).rotateX(Math.PI / 2);
      else throw Error('unknown geometry');
      const mesh = new T.Mesh(
        shape,
        new T.MeshStandardMaterial({ color: color(name), roughness: 0.54, metalness: 0.16 }),
      );
      if (type === 6)
        mesh.add(
          new T.LineSegments(
            new T.EdgesGeometry(shape),
            new T.LineBasicMaterial({ color: 0x253a52, transparent: true, opacity: 0.46 }),
          ),
        );
      if (name === 'target') {
        const mark = new T.Mesh(
          new T.BoxGeometry(x * 1.4, 2 * y + 0.55, 4),
          new T.MeshBasicMaterial({ color: 0x743421 }),
        );
        mark.position.set(-x * 0.28, 0, z - 1.8);
        mesh.add(mark);
      }
      root.add(mesh);
      return mesh;
    });
    target = record.geom.findIndex((g) => g[0] === 'target');
    adapter = record.geom.findIndex((g) => g[0] === 'adapter');
    const points = record.frames.map((f) =>
      new T.Vector3().fromArray(f.xyz[target < 0 ? adapter : target]),
    );
    const line = new T.Line(
      new T.BufferGeometry().setFromPoints(points),
      new T.LineDashedMaterial({ color: 0xa6473b, dashSize: 10, gapSize: 6 }),
    );
    line.computeLineDistances();
    root.add(line);
    const events = record.events,
      rest = events.filter((e) => e.event === 'rest'),
      extent = events.find((e) => e.event === 'extent');
    const label = [];
    if (extent) label.push('行程 ' + extent.extent.toFixed(2) + (task === 'drawer' ? ' mm' : '°'));
    if (extent?.rise_mm) label.push('升高 ' + extent.rise_mm.toFixed(3) + ' mm');
    if (rest.length)
      label.push(
        rest.length + ' 次落座',
        '最大偏差 ' + Math.max(...rest.map((e) => e.error_mm)).toFixed(3) + ' mm',
      );
    if (task === 'change')
      label.push(
        '两套工具',
        '最低试提 ' +
          Math.min(...events.filter((e) => e.event === 'follow').map((e) => e.rise_mm)).toFixed(3) +
          ' mm',
      );
    if (events.at(-1).event === 'closed')
      label.push(
        '退出后残差 ' + Math.abs(events.at(-1).residual).toFixed(3) + (task === 'drawer' ? ' mm' : '°'),
      );
    $('note').textContent = notes[task];
    $('measure').textContent = '本次标称运行　' + label.join('　·　');
    $('event').replaceChildren(new Option('跳至检查点', ''));
    events.forEach((e) =>
      $('event').add(
        new Option(
          names[e.event] + ' · ' + e.s.toFixed(2) + ' s',
          Math.min(record.frames.length - 1, Math.round(e.s / 0.08)),
        ),
      ),
    );
    $('step').max = record.frames.length - 1;
    seek(0);
    view(false);
  }
  $('event').onchange = () => {
    if ($('event').value !== '') seek(+$('event').value);
    $('event').selectedIndex = 0;
  };
  $('scenario').onchange = change;
  $('wide').onclick = () => view(false);
  $('focus').onclick = () => view(true);
  $('step').oninput = () => seek(+$('step').value);
  $('play').disabled = false;
  $('play').onclick = () => {
    if (playing) {
      stop();
      return;
    }
    if (index === record.frames.length - 1) seek(0);
    prev = performance.now();
    playing = true;
    $('play').textContent = '暂停';
  };
  function tick(now) {
    if (playing) {
      time += (now - prev) * 0.001 * Number($('speed').value);
      prev = now;
      const i = Math.min(Math.floor(time / 0.08), record.frames.length - 1);
      if (i !== index) pose(i);
      if (time >= record.seconds) stop();
    }
    requestAnimationFrame(tick);
  }
  orbit.addEventListener('change', draw);
  change();
  new ResizeObserver(resize).observe($('stage'));
  requestAnimationFrame(tick);
}
$('toggle').onclick = () => {
  const hidden = document.body.classList.toggle('hide');
  $('toggle').setAttribute('aria-expanded', String(!hidden));
};
document
  .querySelectorAll('nav a')
  .forEach((a) => (a.onclick = () => (document.querySelector(a.hash).open = true)));
start().catch((err) => {
  $('read').textContent = '回放加载失败，请用支持 WebGL 2 和 gzip 解压的浏览器打开。';
  console.error(err);
});

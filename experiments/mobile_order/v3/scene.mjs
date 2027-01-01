import * as T from '../../t03_water/node_modules/three/build/three.module.js';
import { OrbitControls } from '../../t03_water/node_modules/three/examples/jsm/controls/OrbitControls.js';

export function room(host, geometry) {
  const renderer = new T.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  host.append(renderer.domElement);
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(32, 1, 0.015, 60);
  scene.background = new T.Color(0xe0e5eb);
  camera.up.set(0, 0, 1);
  const orbit = new OrbitControls(camera, renderer.domElement);
  orbit.minDistance = 1.1;
  orbit.maxDistance = 21;
  orbit.maxPolarAngle = Math.PI * 0.48;
  scene.add(new T.HemisphereLight(0xf9fcff, 0xbfc6cb, 1.87));
  const sun = new T.DirectionalLight(0xfff8e9, 2.5);
  sun.position.set(-1, -4, 8);
  sun.castShadow = true;
  sun.target.position.set(1.6, -1, 0);
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -4.8, right: 4.8, top: 5, bottom: -5, near: 0.1, far: 16 });
  sun.shadow.normalBias = 0.002;
  sun.shadow.bias = -0.00006;
  sun.shadow.camera.updateProjectionMatrix();
  scene.add(sun, sun.target);
  const sky = new T.DirectionalLight(0xd9edff, 1.05);
  sky.position.set(5, 1, 3);
  scene.add(sky);
  const create = () => {
    const g = new T.Group();
    scene.add(g);
    return g;
  };
  const carts = Array.from({ length: 3 }, create),
    samples = Array.from({ length: 3 }, create);
  const ink = 0x233946,
    fog = 0xf1f5f7,
    steel = 0x748693,
    colors = [0x127780, 0xab503e, 0x465a80];
  const cube = new T.BoxGeometry(),
    tire = new T.CylinderGeometry(0.5, 0.5, 1, 24),
    materials = new Map();
  const boundaries = [];
  function box(parent, color, xyz, dimensions, shape = cube) {
    if (!materials.has(color))
      materials.set(color, new T.MeshStandardMaterial({ color, roughness: 0.59, metalness: 0.12 }));
    const obj = new T.Mesh(shape, materials.get(color));
    obj.position.set(...xyz);
    obj.scale.set(...dimensions);
    obj.castShadow = dimensions[2] > 0.01;
    obj.receiveShadow = true;
    parent.add(obj);
    return obj;
  }
  function label(parent, title, xyz, w, bg = ink, flat = false) {
    const c = document.createElement('canvas');
    c.width = 768;
    c.height = 144;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#' + bg.toString(16).padStart(6, '0');
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.font = '600 78px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#fff';
    ctx.fillText(title, 384, 78, 720);
    const texture = new T.CanvasTexture(c);
    texture.colorSpace = T.SRGBColorSpace;
    texture.anisotropy = 4;
    const panel = new T.Mesh(new T.PlaneGeometry(w, w * 0.1875), new T.MeshBasicMaterial({ map: texture }));
    panel.position.set(...xyz);
    panel.rotation.x = flat ? 0 : Math.PI / 2;
    parent.add(panel);
  }
  // Physical boxes and the recorded translations are from the archived MuJoCo model.
  for (const [name, id, x, y, z, a, b, c, r, g, h] of geometry) {
    const i = Number(id.at(-1)),
      body = id.startsWith('cart') ? carts[i] : id.startsWith('load') ? samples[i] : scene;
    let color = new T.Color().setRGB(r, g, h, T.SRGBColorSpace).getHex();
    if (name === 'floor') color = 0xbecad2;
    if (name.startsWith('chassis')) color = 0x344956;
    if (/^(load|boom|nest)/.test(name)) color = colors[i];
    box(body, color, [x, y, z], [2 * a, 2 * b, 2 * c]);
  }
  // Illustrative panels and floor markings are outside the contact model.
  for (let x = -1.6; x < 5.1; x += 0.55) box(scene, 0xa7b4be, [x, -1.55, 0.0005], [0.004, 5.75, 0.001]);
  for (let y = -4.3; y < 1.4; y += 0.55) box(scene, 0xa7b4be, [1.7, y, 0.0005], [6.85, 0.004, 0.001]);
  for (const y of [-0.98, -2.34]) box(scene, fog, [1.7, y, 0.002], [6.85, 0.03, 0.002]);
  for (let x = -1.55; x < 5.1; x += 0.43) box(scene, fog, [x, -1.55, 0.002], [0.19, 0.025, 0.003]);
  for (let i = 0; i < 3; i++) {
    const X = i * 1.7,
      cart = carts[i],
      tint = colors[i];
    label(scene, ['S101  /  库存柜', 'W202  /  工作台', 'D303  /  读数站'][i], [X - 0.23, 1.4, 2.14], 1.26);
    for (let j = 0; j < 4; j++) {
      box(scene, ink, [X - 0.71 + j * 0.312, 0.47, 0.51], [0.152, 0.02, 0.014]);
      box(scene, fog, [X - 0.71 + j * 0.312, 0.47, 0.34], [0.115, 0.01, 0.034]);
    }
    for (let side of [-1, 1]) {
      box(scene, fog, [X + side * 0.435, -0.11, 0.004], [0.025, 1, 0.005]);
      box(scene, fog, [X + side * 0.435, -3.15, 0.004], [0.025, 1.18, 0.005]);
    }
    label(scene, 'P0' + (i + 1), [X, -3.85, 0.006], 0.68, tint, true);
    for (let j = 0; j < 5; j++) box(scene, ink, [X - 0.32 + j * 0.16, 0.41, 0.005], [0.075, 0.035, 0.004]);
    box(cart, fog, [0, -0.302, 0.409], [0.633, 0.022, 0.5]);
    box(cart, ink, [0, -0.32, 0.4], [0.56, 0.018, 0.335]);
    label(cart, 'M0' + (i + 1), [0, -0.334, 0.43], 0.48, tint);
    box(cart, tint, [0, -0.33, 0.294], [0.42, 0.01, 0.016]);
    box(cart, tint, [0, -0.317, 0.703], [0.68, 0.012, 0.036]);
    for (let j of [-1, 1]) {
      for (let k of [-1, 1]) {
        box(cart, ink, [j * 0.302, k * 0.2, 0.081], [0.156, 0.106, 0.156], tire).rotation.z = Math.PI / 2;
        box(cart, steel, [j * 0.36, k * 0.2, 0.081], [0.07, 0.009, 0.07], tire).rotation.z = Math.PI / 2;
      }
      box(cart, 0xe3e8eb, [j * 0.35, 0, 0.403], [0.01, 0.53, 0.4]);
      box(cart, tint, [j * 0.36, 0, 0.403], [0.01, 0.51, 0.096]);
    }
    box(cart, steel, [-0.27, -0.27, 1.385], [1.16, 0.01, 0.024]);
    box(cart, steel, [0, -0.04, 1.24], [0.034, 0.034, 0.204]);
    box(cart, ink, [0, -0.23, 1.348], [0.104, 0.118, 0.134]);
    box(cart, ink, [0, -0.01, 1.31], [0.092, 0.091, 0.106]);
    box(cart, tint, [-0.28, -0.3, 1.18], [0.076, 0.022, 0.28]);
    box(cart, fog, [-0.28, -0.316, 1.23], [0.032, 0.012, 0.034]);
    for (const x of [-0.844, 0.304]) {
      box(cart, ink, [x, -0.23, 1.385], [0.026, 0.077, 0.103]);
    }
    for (const x of [-0.29, 0.29]) {
      box(cart, fog, [x, -0.332, 0.701], [0.052, 0.011, 0.02]);
      box(cart, steel, [x, 0.14, 0.804], [0.005, 0.274, 0.003]);
    }
    for (let j = 0; j < 5; j++) box(cart, steel, [0.18 + j * 0.025, -0.317, 0.619], [0.012, 0.012, 0.045]);
    box(cart, ink, [0, 0, 1.169], [0.042, 0.058, 0.021]);
    box(cart, steel, [0, -0.033, 1.105], [0.118, 0.023, 0.017]);
    for (let j of [-1, 1]) {
      box(cart, steel, [j * 0.055, -0.017, 1.087], [0.01, 0.044, 0.015]);
      box(cart, tint, [j * 0.055, -0.017, 1.066], [0.011, 0.012, 0.031]);
    }
    box(cart, fog, [0, -0.74, 1.31], [0.07, 0.054, 0.068]);
    box(samples[i], fog, [0, 0, 0.0202], [0.036, 0.03, 0.0003]);
    box(samples[i], ink, [0, 0, 0.0205], [0.024, 0.012, 0.0003]);
    const ring = new T.LineLoop(
      new T.BufferGeometry().setFromPoints(
        [
          [-0.86, -0.77],
          [0.374, -0.77],
          [0.374, 0.32],
          [-0.86, 0.32],
        ].map(([x, y]) => new T.Vector3(x, y, 0.014)),
      ),
      new T.LineBasicMaterial({ color: tint }),
    );
    boundaries.push(ring);
    cart.add(ring);
    const pad = new T.Mesh(
      new T.PlaneGeometry(1.234, 1.09),
      new T.MeshBasicMaterial({ color: tint, transparent: true, opacity: 0.085, depthWrite: false }),
    );
    pad.position.set(-0.243, -0.225, 0.012);
    cart.add(pad);
    boundaries.push(pad);
  }
  for (let i = 0; i < 5; i++)
    for (let j = 0; j < 4; j++)
      box(scene, steel, [-0.65 + j * 0.153, 0.881, 0.98 + i * 0.245], [0.079, 0.01, 0.017]);
  label(scene, 'D01   /   R01', [3.4, 0.8, 1.06], 0.41);
  for (let i = 0; i < 5; i++) box(scene, steel, [3.4, 0.811, 0.87 + 0.018 * i], [0.425, 0.017, 0.008]);
  for (const x of [-0.2, 1.5, 3.2]) {
    box(scene, steel, [x, 1.4, 1.965], [1.3, 0.008, 0.013]);
    box(scene, 0x2e697b, [x, 1.395, 1.965], [0.5, 0.009, 0.014]);
  }
  for (let i = 0; i < 5; i++) label(scene, 'A0' + (i + 1), [-0.425, 0.823, 0.89 + 0.245 * i], 0.175);
  for (let i = 0; i < 2; i++) {
    const x = 1.7 + [-0.66, -0.76][i];
    box(scene, 0xa6473b, [x, 0.591, 0.775], [0.09, 0.004, 0.027]);
    for (const j of [-1, 1]) box(scene, 0xa6473b, [x + j * 0.042, 0.635, 0.775], [0.004, 0.09, 0.026]);
  }
  let mode = 'all',
    index = 0,
    dirty = true;
  const vec = (...a) => new T.Vector3(...a);
  function switchView(key, id) {
    mode = key;
    index = id;
    dirty = true;
    orbit.enabled = key !== 'front';
    camera.fov = key === 'front' ? 67 : 32;
    camera.up.set(0, 0, 1);
    const span = Math.max(1.14, 1.53 / camera.aspect);
    const center = vec(1.5, -1.36, 0.7);
    let offset = vec(2.02, -7.65, 6.3).multiplyScalar(span);
    if (key === 'top') offset = vec(0, -0.02, 12.4).multiplyScalar(Math.max(1, 1.16 / camera.aspect));
    if (key === 'follow') {
      offset = vec(1.75, -2.36, 1.69).multiplyScalar(Math.max(1, 1.3 / camera.aspect));
      center.copy(carts[index].position).add(vec(0, 0, 0.79));
    }
    camera.position.copy(center).add(offset);
    orbit.target.copy(center);
    camera.updateProjectionMatrix();
  }
  function size() {
    const w = host.clientWidth,
      h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    switchView(mode, index);
  }
  new ResizeObserver(size).observe(host);
  size();
  orbit.addEventListener('change', () => {
    dirty = true;
  });
  let previous;
  return {
    switchView,
    draw(frame, bounds) {
      if (!host.clientWidth) return;
      if (previous === frame && boundaries[0].visible === bounds && !dirty) return;
      previous = frame;
      for (let i = 0; i < 3; i++) {
        carts[i].position.set(frame[1 + 2 * i], frame[2 + 2 * i], 0);
        samples[i].position.fromArray(frame, 7 + 3 * i);
      }
      for (const b of boundaries) b.visible = bounds;
      const p = carts[index].position;
      if (mode === 'front') {
        camera.position.set(p.x, p.y - 0.285, 1.48);
        camera.lookAt(p.x, p.y + 0.7, 0.855);
      } else {
        if (mode === 'follow') {
          const aim = vec(p.x, p.y, 0.79);
          camera.position.add(aim.clone().sub(orbit.target));
          orbit.target.copy(aim);
        }
        orbit.update();
      }
      renderer.render(scene, camera);
      dirty = false;
    },
  };
}

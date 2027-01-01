import * as T from '../../t03_water/node_modules/three/build/three.module.js';
import { OrbitControls } from '../../t03_water/node_modules/three/examples/jsm/controls/OrbitControls.js';

export function room(host, options = {}) {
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
  orbit.minDistance = 0.22;
  orbit.maxDistance = 21;
  orbit.maxPolarAngle = Math.PI * 0.48;
  scene.add(new T.HemisphereLight(0xf9fcff, 0xbfc6cb, 1.87));
  const sun = new T.DirectionalLight(0xfff8e9, 2.5);
  sun.position.set(-1, -4, 8);
  sun.castShadow = true;
  sun.target.position.set(2.55, -1, 0);
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 5, bottom: -5, near: 0.1, far: 16 });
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

  const groups = { world: scene },
    carts = [],
    samples = [],
    sleeves = [],
    zones = [],
    lamps = [];
  function group(id, parent = scene) {
    const g = (groups[id] = new T.Group());
    parent.add(g);
    return g;
  }
  for (let i = 0; i < 3; i++) {
    const cart = group('cart' + i);
    carts.push(cart);
    const x = group('a' + i, cart),
      y = group('b' + i, x),
      z = group('lift' + i, y);
    group('left' + i, z);
    group('right' + i, z);
  }
  for (let i = 0; i < 4; i++) samples.push(group('load' + i));
  const ink = 0x233946,
    fog = 0xf1f5f7,
    steel = 0x748693,
    colors = [0x127780, 0xab503e, 0x465a80];
  const cube = new T.BoxGeometry(),
    tire = new T.CylinderGeometry(0.5, 0.5, 1, 24),
    materials = new Map();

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

  let installed = false,
    count = 0,
    dirty = true;
  function load(geometry, layout) {
    count = layout.length;
    for (const g of samples) g.clear();
    for (const [name, id, x, y, z, a, b, c, r, g, h] of geometry) {
      const cargo = id.startsWith('load');
      if (installed && !cargo) continue;
      const i = Number(id.at(-1));
      let color = new T.Color().setRGB(r, g, h, T.SRGBColorSpace).getHex();
      if (name === 'floor') color = 0xc9d3da;
      if (name.startsWith('chassis')) color = 0x344956;
      if (/^(boom|nest)/.test(name)) color = colors[i];
      if (name.startsWith('case')) color = i === 0 ? 0x1c8c8c : 0xbd5d3e;
      if (name.startsWith('grip')) color = layout[i][1] ? 0xf8f6e8 : 0xe19831;
      if (name.startsWith('reader')) color = 0xe3ebf1;
      box(groups[id], color, [x, y, z], [2 * a, 2 * b, 2 * c]);
    }
    for (let i = 0; i < count; i++) {
      if (!layout[i][1]) {
        box(samples[i], fog, [0, 0, 0.0402], [0.036, 0.03, 0.0003]);
        box(samples[i], ink, [0, 0, 0.0405], [0.024, 0.012, 0.0003]);
      } else {
        for (const sign of [-1, 1]) box(samples[i], fog, [0, sign * 0.052, 0.0401], [0.082, 0.014, 0.001]);
      }
    }
    installed = dirty = true;
  }
  // Illustrative panels and floor markings are outside the contact model.
  for (let x = -1.6; x < 6.76; x += 0.55) box(scene, 0xa7b4be, [x, -1.55, 0.0005], [0.004, 5.75, 0.001]);
  for (let y = -4.3; y < 1.4; y += 0.55) box(scene, 0xa7b4be, [2.55, y, 0.0005], [8.5, 0.004, 0.001]);
  for (const y of [-0.98, -2.34]) box(scene, fog, [2.55, y, 0.002], [8.5, 0.03, 0.002]);
  for (let x = -1.55; x < 6.76; x += 0.43) box(scene, fog, [x, -1.55, 0.002], [0.19, 0.025, 0.003]);
  for (let i = 0; i < 4; i++) {
    const X = i * 1.7,
      cart = carts[i],
      tint = colors[i];
    label(
      scene,
      (options.stations || ['S101  /  库存柜', 'W202  /  工作台', 'A   /   主读数位', 'B   /   备用位'])[i],
      [X - 0.23, 1.4, 2.14],
      1.26,
    );
    for (let j = 0; j < 4; j++) {
      box(scene, ink, [X - 0.71 + j * 0.312, 0.47, 0.51], [0.152, 0.02, 0.014]);
      box(scene, fog, [X - 0.71 + j * 0.312, 0.47, 0.34], [0.115, 0.01, 0.034]);
    }
    for (let side of [-1, 1]) {
      box(scene, fog, [X + side * 0.435, -0.11, 0.004], [0.025, 1, 0.005]);
      box(scene, fog, [X + side * 0.435, -3.15, 0.004], [0.025, 1.18, 0.005]);
    }
    if (i >= 2) {
      const lamp = box(scene, ink, [X, 0.792, 1.142], [0.31, 0.026, 0.026]);
      lamp.material = lamp.material.clone();
      lamps.push(lamp);
      label(
        scene,
        options.devices?.[i - 2] ?? (i === 2 ? 'D303   /   A' : 'D304   /   B'),
        [X, 0.782, 1.06],
        0.41,
      );
    }
    if (i === 3) continue;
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

    box(cart, steel, [-0.27, -0.27, 1.416], [1.16, 0.01, 0.024]);
    box(cart, tint, [-0.28, -0.3, 1.18], [0.076, 0.022, 0.28]);
    box(cart, fog, [-0.28, -0.316, 1.23], [0.032, 0.012, 0.034]);
    for (const x of [-0.844, 0.304]) box(cart, ink, [x, -0.23, 1.416], [0.026, 0.077, 0.103]);
    for (const x of [-0.29, 0.29]) {
      box(cart, fog, [x, -0.332, 0.701], [0.052, 0.011, 0.02]);
      box(cart, steel, [x, 0.14, 0.804], [0.005, 0.274, 0.003]);
    }
    for (let j = 0; j < 5; j++) box(cart, steel, [0.18 + j * 0.025, -0.317, 0.619], [0.012, 0.012, 0.045]);
    const a = groups['a' + i],
      b = groups['b' + i],
      w = groups['lift' + i];
    box(a, ink, [0, -0.23, 1.364], [0.115, 0.095, 0.046]);
    // A provisional guide sleeve for orientation only. See MO4-07.
    box(a, steel, [0, -0.145, 1.31], [0.079, 0.21, 0.078]);
    box(b, fog, [0, -0.74, 1.31], [0.07, 0.054, 0.068]);
    box(b, ink, [0, 0, 1.31], [0.094, 0.094, 0.092]);
    box(b, steel, [0, -0.039, 1.232], [0.042, 0.043, 0.122]);
    sleeves.push(box(b, steel, [0, -0.039, 1.13], [0.027, 0.024, 0.08]));
    box(w, ink, [0, -0.005, 0.158], [0.046, 0.034, 0.022]);
    box(w, tint, [0, -0.06, 0.129], [0.08, 0.01, 0.017]);
    for (const sign of [-1, 1]) {
      const finger = groups[(sign < 0 ? 'left' : 'right') + i];
      box(finger, steel, [sign * 0.004, -0.01, 0.045], [0.011, 0.044, 0.009]);
      box(finger, tint, [sign * 0.008, 0, 0.021], [0.002, 0.026, 0.035]);
    }
    const zone = group('zone' + i, cart);
    const outline = new T.LineLoop(
      new T.BufferGeometry().setFromPoints(
        [
          [-0.86, 0],
          [0.374, 0],
          [0.374, 1],
          [-0.86, 1],
        ].map(([x, y]) => new T.Vector3(x, y, 0.016)),
      ),
      new T.LineBasicMaterial({ color: tint }),
    );
    zone.add(outline);
    const panel = new T.Mesh(
      new T.PlaneGeometry(1.234, 1),
      new T.MeshBasicMaterial({ color: tint, transparent: true, opacity: 0.13, depthWrite: false }),
    );
    panel.position.set(-0.243, 0.5, 0.012);
    zone.add(panel);
    zone.position.y = -0.77;
    zones.push(zone);
  }
  for (let i = 0; i < 5; i++)
    for (let j = 0; j < 4; j++)
      box(scene, steel, [-0.65 + j * 0.153, 0.881, 0.98 + i * 0.245], [0.079, 0.01, 0.017]);
  const vec = (...a) => new T.Vector3(...a);
  const decorate = options.setup?.({ scene, box, label });
  let mode = 'all',
    index = 0,
    lastZones;
  function switchView(key, id = index) {
    mode = key;
    index = id;
    dirty = true;
    orbit.enabled = !['wrist', 'front'].includes(mode);
    camera.fov = mode === 'wrist' ? 34 : mode === 'front' ? 65 : 32;
    camera.up.set(0, 0, 1);
    const center = vec(2.26, -1.17, 0.74),
      zoom = Math.max(1.055, 1.73 / camera.aspect);
    let offset = vec(1.45, -8.04, 5.9).multiplyScalar(zoom);
    if (mode === 'top') offset = vec(0, -0.002, 11.25).multiplyScalar(Math.max(1, 1.43 / camera.aspect));
    if (mode === 'follow' || mode === 'tool') {
      offset = mode === 'tool' ? vec(0.46, -0.34, 0.24) : vec(1.65, -2.48, 1.78);
      center.copy(focus());
    }
    if (options.views?.[key]) {
      const [target, direction] = options.views[key];
      center.set(...target);
      offset = vec(...direction).multiplyScalar(Math.max(1, 1.4 / camera.aspect));
    }
    camera.position.copy(center).add(offset);
    orbit.target.copy(center);
    camera.updateProjectionMatrix();
  }
  function focus() {
    if (mode === 'tool') return groups['lift' + index].getWorldPosition(vec()).add(vec(0, 0, 0.031));
    return carts[index].position.clone().add(vec(0, 0.15, 0.82));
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
    load,
    draw(q, bounds, readers, context) {
      if (!host.clientWidth) return;
      if (previous === q && lastZones === bounds && !dirty) return;
      previous = q;
      lastZones = bounds;
      for (let i = 0; i < 3; i++) {
        const k = i * 7;
        carts[i].position.set(q[k], q[k + 1], 0);
        groups['a' + i].position.x = q[k + 2];
        groups['b' + i].position.y = q[k + 3];
        groups['lift' + i].position.z = q[k + 4];
        groups['left' + i].position.x = -q[k + 5];
        groups['right' + i].position.x = q[k + 6];
        sleeves[i].scale.z = 1.24 - q[k + 4] - 0.112;
        sleeves[i].position.z = 1.24 - sleeves[i].scale.z / 2;
        zones[i].visible = bounds;
        zones[i].scale.y = 0.77 + Math.max(0.32, q[k + 3] + 0.1);
      }
      for (let i = 0; i < count; i++) {
        const k = 21 + i * 7;
        samples[i].position.fromArray(q, k);
        samples[i].quaternion.set(q[k + 4], q[k + 5], q[k + 6], q[k + 3]).normalize();
      }
      lamps.forEach((lamp, i) =>
        lamp.material.color.setHex(
          readers[i] === '隔离' ? 0xb13c2e : readers[i] === '空闲' ? 0x59717e : 0x00c398,
        ),
      );
      if (mode === 'wrist') {
        groups['lift' + index].getWorldPosition(camera.position);
        camera.position.z += 0.12;
        camera.quaternion.identity();
      } else if (mode === 'front') {
        const p = carts[index].position;
        camera.position.set(p.x, p.y - 0.285, 1.48);
        camera.up.set(0, 0, 1);
        camera.lookAt(p.x, p.y + 0.505, 0.87);
      } else {
        if (mode === 'follow' || mode === 'tool') {
          const aim = focus();
          camera.position.add(aim.clone().sub(orbit.target));
          orbit.target.copy(aim);
        }
        orbit.update();
      }
      decorate?.(context);
      renderer.render(scene, camera);
      dirty = false;
    },
  };
}

import * as T from '../../t03_water/node_modules/three/build/three.module.js';
import { OrbitControls } from '../../t03_water/node_modules/three/examples/jsm/controls/OrbitControls.js';

// The camera, labels, wheels and cabinet detailing are for display only.
// Only the archived MuJoCo transforms move the physical components.
export function makeView(host) {
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  host.appendChild(renderer.domElement);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene();
  scene.background = new T.Color(0xe0e5ea);
  const camera = new T.PerspectiveCamera(32, 1, 0.002, 40);
  camera.up.set(0, 0, 1);
  const control = new OrbitControls(camera, renderer.domElement);
  control.minDistance = 0.125;
  control.maxDistance = 11;
  control.maxPolarAngle = Math.PI * 0.485;
  const hemi = new T.HemisphereLight(0xfafcff, 0xc1ced6, 1.86);
  hemi.position.set(0, 0, 6);
  scene.add(hemi);
  const sun = new T.DirectionalLight(0xfff6ec, 2.25);
  sun.position.set(-1, -3, 7);
  sun.target.position.set(1.7, 0, 0.7);
  scene.add(sun, sun.target);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -4, right: 4, bottom: -3.5, top: 3.5, near: 0.2, far: 15 });
  sun.shadow.normalBias = 0.0015;
  sun.shadow.bias = -0.00008;
  sun.shadow.camera.updateProjectionMatrix();
  const rim = new T.DirectionalLight(0xe5efff, 1.2);
  rim.position.set(6, 3, 4);
  scene.add(rim);
  const cube = new T.BoxGeometry();
  const cylinder = new T.CylinderGeometry(0.5, 0.5, 1, 24);
  const materials = new Map();
  const steel = 0x617583,
    night = 0x203847,
    frost = 0xe7ecf0,
    teal = 0x148a90,
    amber = 0xb65842;
  const V = (...a) => new T.Vector3(...a);
  let group,
    bodies,
    track,
    mode = 'all',
    size,
    offset = null,
    focus = null;
  function mesh(parent, color, xyz, whd, shape = cube) {
    if (!materials.has(color))
      materials.set(color, new T.MeshStandardMaterial({ color, metalness: 0.09, roughness: 0.63 }));
    let g = new T.Mesh(shape, materials.get(color));
    g.position.set(...xyz);
    g.scale.set(...whd);
    g.castShadow = g.receiveShadow = true;
    parent.add(g);
    return g;
  }
  function text(parent, label, x, y, z, width, tint = '#203847', bg = '#edf3f7') {
    const cv = document.createElement('canvas');
    cv.width = 640;
    cv.height = 96;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, 640, 96);
    ctx.fillStyle = tint;
    ctx.font = '600 53px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, 320, 51);
    const tex = new T.CanvasTexture(cv);
    tex.colorSpace = T.SRGBColorSpace;
    tex.anisotropy = 4;
    const plate = new T.Mesh(
      new T.PlaneGeometry(width, width * 0.15),
      new T.MeshBasicMaterial({ map: tex }),
    );
    plate.rotation.x = Math.PI * 0.5;
    plate.position.set(x, y, z);
    parent.add(plate);
  }
  function cylinderZ(p, c, at, r, h) {
    const g = mesh(p, c, at, [r, h, r], cylinder);
    g.rotation.x = Math.PI / 2;
    return g;
  }
  function trim() {
    const base = bodies.base;
    for (let k = 0; k < 3; k++) {
      const X = k * 1.7;
      const titles = ['S101   /   五层库存', 'W202   /   工作台', 'D303   /   读数台'];
      text(group, titles[k], X - 0.21, 1.398, 2.16, 1.16);
      mesh(group, teal, [X - 0.21, 1.399, 2.037], [1.14, 0.006, 0.012]);
      for (let i = 0; i < 4; i++) {
        const x = X - 0.71 + i * 0.312;
        mesh(group, night, [x, 0.477, 0.51], [0.163, 0.012, 0.017]);
        mesh(group, frost, [x, 0.474, 0.33], [0.095, 0.01, 0.037]);
      }
      for (let s of [-0.79, 0.31]) mesh(group, steel, [X + s, 0.55, 0.04], [0.085, 0.1, 0.08]);
      for (let h = 0; h < 2; h++)
        mesh(group, h ? steel : frost, [X - 0.245, 0.46, 0.743 - h * 0.021], [1.27, 0.022, 0.016]);
      mesh(group, night, [X, 0.41, 0.005], [0.48, 0.028, 0.009]);
      for (let side of [-1, 1]) mesh(group, frost, [X + side * 0.41, -0.025, 0.005], [0.023, 0.808, 0.009]);
      for (let i = 0; i < 4; i++)
        mesh(group, frost, [X - 0.32 + i * 0.2, 0.413, 0.009], [0.067, 0.05, 0.01]);
    }
    for (let i = 0; i < 5; i++) {
      for (let j = 0; j < 4; j++)
        mesh(
          group,
          j === i ? teal : steel,
          [-0.65 + j * 0.153, 0.882, 0.99 + 0.245 * i],
          [0.08, 0.01, 0.024],
        );
      text(group, 'A' + (i + 1) + '  /  STORAGE', -0.42, 0.819, 0.89 + 0.245 * i, 0.26);
    }
    for (let i = 0; i < 7; i++) mesh(group, steel, [3.395, 0.815, 0.83 + i * 0.012], [0.42, 0.012, 0.004]);
    text(group, 'D01    /    R01', 3.4, 0.813, 1.09, 0.36, '#d4f7ee', '#1e3846');
    for (let i = 0; i < 3; i++)
      mesh(group, i === 0 ? teal : steel, [3.69, 0.818, 1.14 - i * 0.044], [0.015, 0.015, 0.02]);
    for (let i = 0; i < 2; i++) {
      const x = 1.7 + [-0.66, -0.76][i];
      for (let s of [-1, 1]) mesh(group, amber, [x + s * 0.045, 0.635, 0.777], [0.004, 0.09, 0.034]);
      mesh(group, amber, [x, 0.59, 0.777], [0.09, 0.004, 0.034]);
      const head = bodies['tool' + i];
      mesh(head, frost, [0, -0.0242, 0.003], [0.032, 0.001, 0.016]);
      mesh(head, night, [0, -0.0248, 0.003], [0.015, 0.001, 0.003]);
    }
    for (let x of [-0.31, 0.31])
      for (let y of [-0.2, 0.2]) {
        let tire = mesh(base, night, [x, y, 0.082], [0.16, 0.106, 0.16], cylinder);
        tire.rotation.z = Math.PI / 2;
        let hub = mesh(base, steel, [x * 1.18, y, 0.082], [0.08, 0.01, 0.08], cylinder);
        hub.rotation.z = Math.PI / 2;
      }
    mesh(base, steel, [0, -0.305, 0.395], [0.64, 0.021, 0.5]);
    mesh(base, frost, [0, -0.319, 0.398], [0.594, 0.013, 0.45]);
    mesh(base, night, [0, -0.329, 0.378], [0.53, 0.014, 0.26]);
    text(base, 'M01  /  MOBILE', 0, -0.342, 0.42, 0.428, '#f6fcfe', '#203847');
    mesh(base, teal, [0, -0.339, 0.326], [0.315, 0.006, 0.02]);
    mesh(base, night, [0, -0.312, 0.71], [0.695, 0.056, 0.046]);
    for (let s of [-1, 1]) mesh(base, frost, [0.302 * s, -0.344, 0.71], [0.038, 0.01, 0.014]);
    mesh(base, steel, [-0.28, -0.3, 1.12], [0.053, 0.012, 0.42]);
    mesh(base, teal, [-0.28, -0.31, 1.28], [0.065, 0.016, 0.065]);
    mesh(base, steel, [-0.27, -0.275, 1.39], [1.15, 0.02, 0.018]);
    mesh(bodies.a, night, [0, -0.23, 1.332], [0.089, 0.112, 0.122]);
    mesh(bodies.a, steel, [0, -0.02, 1.325], [0.045, 0.43, 0.04]);
    mesh(bodies.b, night, [0, 0, 1.303], [0.074, 0.1, 0.091]);
    mesh(bodies.lift, steel, [0, -0.046, 0.235], [0.038, 0.028, 0.23]);
    mesh(bodies.lift, night, [0, 0, 0.135], [0.042, 0.064, 0.022]);
    cylinderZ(bodies.lift, teal, [0, 0, 0.124], 0.019, 0.006);
    for (const [name, s] of [
      ['left', -1],
      ['right', 1],
    ]) {
      mesh(bodies[name], steel, [0.004 * s, -0.013, 0.043], [0.009, 0.046, 0.014]);
      mesh(bodies[name], night, [0.004 * s, -0.017, 0.016], [0.011, 0.01, 0.028]);
    }
    mesh(bodies.sample, teal, [0, -0.0301, 0.003], [0.043, 0.001, 0.006]);
    for (let x = -1.4; x < 5; x += 0.625) mesh(group, 0x99acb6, [x, -0.62, 0.0004], [0.002, 3.3, 0.0007]);
    for (let y = -2.2; y < 1.45; y += 0.625) mesh(group, 0x99acb6, [1.7, y, 0.0005], [6.7, 0.002, 0.0008]);
  }
  function load(blob) {
    if (group) {
      group.traverse((o) => {
        if (o.material?.map) {
          o.material.map.dispose();
          o.material.dispose();
          o.geometry.dispose();
        }
      });
      scene.remove(group);
    }
    group = new T.Group();
    scene.add(group);
    track = blob.frames;
    bodies = { world: group };
    for (const id of blob.ids.slice(1)) {
      bodies[id] = new T.Group();
      group.add(bodies[id]);
    }
    for (const [name, idx, x, y, z, hx, hy, hz, r, g, b] of blob.geoms) {
      const color = new T.Color().setRGB(r, g, b, T.SRGBColorSpace).getHex();
      const part = mesh(bodies[blob.ids[idx]], color, [x, y, z], [2 * hx, 2 * hy, 2 * hz]);
      if (hz <= 0.001) {
        part.castShadow = false;
        part.receiveShadow = false;
      }
    }
    trim();
    setView(mode);
  }
  function setView(key) {
    mode = key;
    offset = null;
    focus = null;
    camera.up.set(0, 0, 1);
    control.enabled = !['eye', 'front'].includes(mode);
    camera.fov = mode === 'eye' ? 34 : mode === 'front' ? 65 : 32;
    if (mode === 'all') {
      const span = Math.max(1, 1.95 / camera.aspect);
      camera.position.set(1.7 + 1.82 * span, 0.36 - 4.9 * span, 1 + 2.68 * span);
      control.target.set(1.45, 0.43, 0.94);
    }
    if (control.enabled && mode !== 'all') {
      offset = mode === 'arm' ? V(0.2, -0.306, 0.155) : V(1.52, -1.65, 1.04);
      offset.multiplyScalar(Math.max(1, 1.18 / camera.aspect));
    }
    camera.updateProjectionMatrix();
  }
  function resize() {
    size = [host.clientWidth, host.clientHeight];
    if (!size[0] || !size[1]) return;
    renderer.setSize(...size, false);
    camera.aspect = size[0] / size[1];
    setView(mode);
  }
  function render(t) {
    if (!track || host.clientWidth === 0) return;
    let l = 0,
      h = track.length - 1;
    while (h - l > 1) {
      const m = (l + h) >> 1;
      if (track[m][0] < t) l = m;
      else h = m;
    }
    const a = track[l],
      b = track[h],
      f = T.MathUtils.clamp((t - a[0]) / (b[0] - a[0]), 0, 1);
    let i = 1;
    const q = new T.Quaternion();
    for (const body of Object.values(bodies).slice(1)) {
      body.position.set(
        a[i] + (b[i] - a[i]) * f,
        a[i + 1] + (b[i + 1] - a[i + 1]) * f,
        a[i + 2] + (b[i + 2] - a[i + 2]) * f,
      );
      body.quaternion
        .set(a[i + 4], a[i + 5], a[i + 6], a[i + 3])
        .slerp(q.set(b[i + 4], b[i + 5], b[i + 6], b[i + 3]), f);
      i += 7;
    }
    const wrist = bodies.lift.position,
      base = bodies.base.position;
    if (mode === 'eye') {
      camera.up.set(0, 1, 0);
      camera.position.copy(wrist).add(V(0, 0, 0.12));
      camera.lookAt(wrist);
    } else if (mode === 'front') {
      camera.position.copy(base).add(V(0, -0.285, 1.48));
      camera.lookAt(base.clone().add(V(0, 0.53, 0.85)));
    } else {
      if (offset) {
        const next =
          mode === 'arm' ? wrist.clone().add(V(0, 0, 0.018)) : base.clone().add(V(-0.1, 0.2, 0.86));
        if (focus) camera.position.add(next.clone().sub(focus));
        else camera.position.copy(next).add(offset);
        control.target.copy(next);
        focus = next;
      }
      control.update();
    }
    renderer.render(scene, camera);
  }
  new ResizeObserver(resize).observe(host);
  resize();
  return { render, load, setView, control };
}

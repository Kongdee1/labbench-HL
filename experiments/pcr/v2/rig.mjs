// The collision primitives and their transforms come directly from MuJoCo.
// Structural context can be switched off without hiding any collision surface.
import * as T from '../../t03_water/node_modules/three/build/three.module.js';
import { OrbitControls } from '../../t03_water/node_modules/three/examples/jsm/controls/OrbitControls.js';
import { tree } from './poses.mjs';

const graphite = 0x263f52,
  rail = 0x648096,
  silver = 0xb3c5d3,
  frost = 0xecf3f7,
  teal = 0x147d80,
  copper = 0xb05438,
  gold = 0xe59632;
const cylinder = (radius, h) => new T.CylinderGeometry(radius, radius, h, 56).rotateX(Math.PI / 2);

function insert(model, kind, spec) {
  const { nodes, set } = tree(model),
    parts = {},
    context = [],
    world = nodes.world;
  const s = spec.inserts[kind].scale,
    tool = spec.tool_at_scale_1;
  const [x, y] = spec.travel.to;
  function mesh(g, shape, color, xyz, opacity = 1, metalness = 0.13) {
    const obj = new T.Mesh(
      shape,
      new T.MeshStandardMaterial({
        color,
        metalness,
        roughness: 0.39,
        transparent: opacity < 1,
        opacity,
        depthWrite: opacity === 1,
      }),
    );
    obj.position.fromArray(xyz);
    obj.castShadow = opacity === 1;
    obj.receiveShadow = true;
    g.add(obj);
    return obj;
  }
  const body = kind === 'ep15' ? teal : 0x5069a1;
  function surface(n) {
    if (n.startsWith('adjacent')) return [0x88a4b4, 0.26];
    if (n.startsWith('target')) return [n.includes('Stop') ? silver : graphite];
    if (n.startsWith('source')) return [n.includes('Stop') ? silver : rail];
    if (n.startsWith('clamp')) return [0x256a7a];
    if (n.startsWith('pad')) return [0x394650];
    if (n.startsWith('back')) return [silver];
    if (n.startsWith('bead')) return [gold];
    return {
      barrel: [0xabdaed, 0.78],
      taper: [0xbddeee, 0.83],
      cover: [body],
      tab: [body],
      lip: [0x7cbfcd],
      collar: [frost],
      roller: [gold],
      shim: [copper],
    }[n];
  }
  for (const geom of model.geoms) {
    const { name, parent, type, pos, size, quat } = geom;
    let shape;
    if (type === 'box') shape = new T.BoxGeometry(...size.map((v) => 2 * v));
    if (type === 'cylinder') shape = cylinder(size[0], 2 * size[1]);
    if (type === 'sphere') shape = new T.SphereGeometry(size[0], 36, 24);
    if (type === 'capsule') shape = new T.CapsuleGeometry(size[0], 2 * size[1], 12, 32).rotateX(Math.PI / 2);
    if (type === 'mesh') {
      shape = new T.BufferGeometry();
      shape.setAttribute('position', new T.Float32BufferAttribute(model.vertices, 3));
      shape.setIndex(model.indices);
      shape.computeVertexNormals();
    }
    if (!shape || !surface(name)) throw Error('Missing insert geometry ' + name);
    const m = (parts[name] = mesh(nodes[parent], shape, surface(name)[0], pos, surface(name)[1]));
    m.quaternion.set(quat[1], quat[2], quat[3], quat[0]);
  }
  function detail(g, shape, color, pos) {
    let obj = mesh(g, shape, color, pos, 1, 0.27);
    context.push(obj);
    return obj;
  }
  function block(g, color, pos, dim) {
    return detail(g, new T.BoxGeometry(...dim), color, pos);
  }
  function shaft(g, color, pos, r, h, axis = 'z') {
    const shape = cylinder(r, h);
    if (axis === 'x') shape.rotateY(Math.PI / 2);
    return detail(g, shape, color, pos);
  }
  // Optional casing, gimbal pin and posts give scale. They are not used for collision decisions.
  const pivot = tool.pivot * s;
  shaft(nodes.tube, rail, [0, -pivot, 0], 0.86 * s, 6 * s, 'x');
  block(nodes.tube, silver, [0, -5.8 * s, -1.95 * s], [4.2 * s, 2.5 * s, 1.75 * s]);
  block(nodes.tube, rail, [0, -pivot, -0.9 * s], [4.2 * s, 1.44 * s, 1.3 * s]);
  const ring = new T.TorusGeometry(spec.inserts[kind].diameter / 2 - 0.3 * s, 0.31 * s, 12, 64);
  detail(nodes.tube, ring, 0xe1f2fa, [0, 0, -s * 1.13]);
  const mouth = detail(nodes.tube, cylinder(spec.inserts[kind].diameter / 2 - 0.6 * s, 0.04 * s), 0x497281, [
    0,
    0,
    -s * 0.995,
  ]);
  mouth.castShadow = false;
  for (const sign of [-1, 1]) {
    const end = sign < 0 ? 'L' : 'R';
    const finger = nodes['finger' + end];
    block(finger, rail, [sign * 1.77 * s, 0, 9 * s], [0.86 * s, 4.5 * s, 14 * s]);
    block(finger, graphite, [sign * 1.77 * s, 0, 17 * s], [3 * s, 6 * s, 3 * s]);
    block(nodes['keeper' + end], silver, [sign * 4 * s, 0, 0], [6 * s, 7 * s, 1.4 * s]);
    block(nodes['keeper' + end], rail, [sign * 6.4 * s, 0, -3.4 * s], [1.2 * s, 7 * s, 6 * s]);
    for (const [cx, cy] of [spec.travel.from, spec.travel.to]) {
      const px = cx + sign * 7.4 * s;
      const top = -18 * s;
      block(world, rail, [px, cy, (top - 47) / 2], [2.4 * s, 11 * s, 47 + top]);
      block(world, graphite, [px, cy, -46], [5 * s, 14 * s, 2]);
      for (const v of [-1, 1]) shaft(world, silver, [px, cy + v * 7 * s, top - 1.4 * s], 0.66 * s, 2.7 * s);
    }
  }
  block(nodes.hand, graphite, [0, 0, 14.9 * s], [26, 8 * s, 5 * s]);
  block(nodes.hand, frost, [0, 0, 20.8 * s], [27, 11 * s, 7 * s]);
  block(nodes.hand, teal, [0, 0, 24.4 * s], [20, 7 * s, 0.3 * s]);
  shaft(nodes.hand, rail, [0, 0, 40 * s], 3 * s, 32 * s);
  shaft(nodes.probe, silver, [4.25 * s, 0, 0], 0.5 * s, 7.5 * s, 'x');
  shaft(nodes.probe, graphite, [12 * s, 0, 0], 1.45 * s, 8 * s, 'x');
  shaft(nodes.probe, gold, [9.2 * s, 0, 0], 1.54 * s, 0.8 * s, 'x');
  shaft(nodes.probe, rail, [22 * s, 0, 0], 1.16 * s, 12 * s, 'x');
  // Sliding tool support follows the probe's two transverse axes. No decorative
  // strut is used as a substitute for any of the solver's collision geometry.
  const carriage = new T.Group();
  world.add(carriage);
  const column = x + 46 * s;
  block(world, graphite, [column + 4 * s, y, (33 * s - 47) / 2], [4 * s, 6 * s, 47 + 33 * s]);
  block(world, rail, [column + 4 * s, y, -46], [12 * s, 18 * s, 2]);
  block(world, silver, [column + 1.8 * s, y, (32 * s - 47) / 2], [0.8 * s, 2 * s, 47 + 32 * s]);
  block(carriage, rail, [0, 0, 0], [5 * s, 6 * s, 8 * s]);
  block(carriage, frost, [-3 * s, 0, 0], [1.6 * s, 7 * s, 7 * s]);
  const sleeve = shaft(world, silver, [0, 0, 0], 1.55 * s, 1, 'x');
  const slider = block(world, graphite, [0, 0, 0], [2 * s, 1, 3 * s]);
  block(world, graphite, [x, y + 9.1 * s, -15 * s], [2 * s, 2 * s, 10 * s]);
  shaft(world, rail, [x, y + 9.1 * s, -8 * s], 0.67 * s, 4 * s);
  shaft(nodes.pin, silver, [0, 0, -6 * s], 0.37 * s, 8.2 * s);
  for (const sign of [-1, 1]) {
    block(world, rail, [x + sign * 12 * s, y, -18 * s], [7 * s, 9 * s, 2 * s]);
    block(world, silver, [x + sign * 14 * s, y, -16 * s], [2 * s, 6 * s, 3 * s]);
  }
  function update(f, fault, plain) {
    set(f);
    const tip = nodes.probe.position;
    carriage.position.set(column, tip.y, tip.z);
    const start = tip.x + 27.9 * s;
    sleeve.position.set((column + start) * 0.5, tip.y, tip.z);
    sleeve.scale.x = column - start;
    slider.position.set(column, (tip.y + y) * 0.5, tip.z);
    slider.scale.y = Math.abs(tip.y - y) + 3 * s;
    for (const o of context) o.visible = !plain;
    for (const [id, active] of [
      ['roller', f[24] > 0],
      ['tab', f[24] > 0],
      ['clampL', f[21] > 0],
      ['clampR', f[21] > 0],
      ['lip', f[22] > 0],
      ['targetL', f[23] > 0],
      ['targetR', f[23] > 0],
      ['shim', f[25] > 0],
    ]) {
      parts[id].material.emissive.setHex(
        active ? (id === 'shim' ? 0x9b180c : id === 'roller' || id === 'tab' ? 0x693311 : 0x074543) : 0,
      );
    }
    for (const side of ['L', 'R'])
      for (let j = 0; j < 4; j++) parts['pad' + side + j].material.emissive.setHex(f[20] > 0 ? 0x805320 : 0);
    for (const name of fault?.split('/') || []) parts[name]?.material.emissive.setHex(0x922812);
    if (!fault) parts.taper.material.emissive.setHex(0);
  }
  return { world, update };
}

export function rig(host, data) {
  const renderer = new T.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  host.append(renderer.domElement);
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(32, 1, 0.45, 1400);
  camera.up.set(0, 0, 1);
  const orbit = new OrbitControls(camera, renderer.domElement);
  orbit.minDistance = 9;
  orbit.maxDistance = 340;
  orbit.maxPolarAngle = Math.PI * 0.7;
  scene.background = new T.Color(0xe3e9ee);
  scene.fog = new T.Fog(0xe3e9ee, 200, 510);
  scene.add(new T.HemisphereLight(0xfffefd, 0xb3c6d9, 1.82));
  const key = new T.DirectionalLight(0xfff3de, 2.35);
  key.position.set(-52, 43, 104);
  key.castShadow = true;
  Object.assign(key.shadow.camera, { left: -72, right: 72, top: 82, bottom: -70, near: 5, far: 220 });
  key.shadow.camera.updateProjectionMatrix();
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.normalBias = 0.035;
  key.shadow.bias = -0.00013;
  const rim = new T.DirectionalLight(0xdfeafa, 1.6);
  rim.position.set(1, -2, 1);
  scene.add(key, key.target, rim);
  const deck = new T.Mesh(
    new T.PlaneGeometry(800, 800),
    new T.MeshStandardMaterial({ color: 0xc4d0dc, roughness: 0.8 }),
  );
  deck.position.z = -47.02;
  deck.receiveShadow = true;
  scene.add(deck);
  const grid = new T.GridHelper(520, 104, 0x8396a7, 0x9cacba);
  grid.rotation.x = Math.PI / 2;
  grid.position.z = -47;
  grid.material.opacity = 0.28;
  grid.material.transparent = true;
  scene.add(grid);
  const stages = {};
  for (const k of Object.keys(data.geometry)) {
    stages[k] = insert(data.geometry[k], k, data.spec);
    scene.add(stages[k].world);
  }
  let last = '',
    frame = null,
    dirty = true;
  function position(key, kind) {
    last = key + kind;
    const s = data.spec.inserts[kind].scale;
    let [x, y] = data.spec.travel.to;
    const presets = {
      bench: [
        [0, 1, 3],
        [56, -151, 82],
      ],
      socket: [
        [x, y, -7 * s],
        [-44 * s, 58 * s, 28 * s],
      ],
      cover: [
        [x, y, 3 * s],
        [-36 * s, 19 * s, 15 * s],
      ],
      top: [
        [0, 2, 1],
        [0, -0.1, 124],
      ],
      grasp: [
        [-18, 0, -5 * s],
        [-38 * s, 52 * s, 22 * s],
      ],
    };
    const [at, offset] = presets[key];
    orbit.target.fromArray(at);
    camera.position
      .fromArray(offset)
      .multiplyScalar(Math.max(1, (key === 'bench' || key === 'top' ? 1.1 : 0.85) / camera.aspect))
      .add(orbit.target);
    orbit.update();
    dirty = true;
  }
  function size() {
    if (!host.clientWidth || !host.clientHeight) return;
    camera.aspect = host.clientWidth / host.clientHeight;
    renderer.setSize(host.clientWidth, host.clientHeight, false);
    camera.updateProjectionMatrix();
    last = '';
    dirty = true;
  }
  orbit.addEventListener('change', () => {
    dirty = true;
  });
  new ResizeObserver(size).observe(host);
  size();
  return (f, key, kind, pair, plain) => {
    if (!host.clientWidth) return;
    if (last !== key + kind) position(key, kind);
    if (frame !== f) {
      frame = f;
      for (const [k, stage] of Object.entries(stages)) stage.world.visible = k === kind;
      stages[kind].update(f, pair, plain);
      dirty = true;
    }
    if (dirty) {
      renderer.render(scene, camera);
      dirty = false;
    }
  };
}

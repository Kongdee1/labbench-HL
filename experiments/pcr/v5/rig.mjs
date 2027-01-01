// The collision primitives and their transforms come directly from MuJoCo.
// Structural context can be switched off without hiding any collision surface.
import * as T from '../../t03_water/node_modules/three/build/three.module.js';
import { OrbitControls } from '../../t03_water/node_modules/three/examples/jsm/controls/OrbitControls.js';
import { tree } from './poses.mjs';

const ink = 0x253d50,
  slate = 0x55748a,
  bone = 0xe8eff5,
  metal = 0xaabdcf,
  amber = 0xc65b24,
  ocean = 0x117b83,
  blue = 0x3473a8;
const cylinder = (r, h) => new T.CylinderGeometry(r, r, h, 40).rotateX(Math.PI / 2);
function stage(model, kind) {
  const { nodes, set } = tree(model),
    world = nodes.world,
    context = [],
    parts = new Map(),
    solids = new Map(),
    surfaces = new Map();
  const finish = kind === 'pcr200' ? blue : ocean;
  function material(color, translucent = false) {
    const key = color + '-' + translucent;
    if (!surfaces.has(key))
      surfaces.set(
        key,
        new T.MeshStandardMaterial({
          color,
          metalness: 0.13,
          roughness: 0.39,
          opacity: translucent ? 0.68 : 1,
          transparent: translucent,
          depthWrite: !translucent,
        }),
      );
    return surfaces.get(key);
  }
  function solid({ type, size }) {
    const key = type + size;
    if (solids.has(key)) return solids.get(key);
    const [r, h] = size;
    let shape;
    switch (type) {
      case 'box':
        shape = new T.BoxGeometry(...size.map((x) => 2 * x));
        break;
      case 'sphere':
        shape = new T.SphereGeometry(r, 20, 12);
        break;
      case 'cylinder':
        shape = cylinder(r, 2 * h);
        break;
      case 'capsule':
        shape = new T.CapsuleGeometry(r, 2 * h, 8, 32).rotateX(Math.PI / 2);
        break;
      case 'mesh':
        shape = new T.BufferGeometry();
        shape.setAttribute('position', new T.Float32BufferAttribute(model.vertices, 3));
        shape.setIndex(model.indices);
        shape.computeVertexNormals();
        break;
      default:
        throw Error(type);
    }
    solids.set(key, shape);
    return shape;
  }
  function tint({ name: k, parent: b }) {
    if (k.startsWith('neighbor')) return k.endsWith('wall') ? 0xabc0cf : k.endsWith('rim') ? slate : 0x879eb1;
    if (k.startsWith('keeper')) return 0x00a099;
    if (k.startsWith('cheek')) return ink;
    if (k === 'rim' && nodes.flex) return 0xe2b672;
    if (k === 'back_rib') return 0xf18b36;
    if (k === 'stem' || k === 'beak') return amber;
    if (b.startsWith('jaw')) return ink;
    if (b === 'sleeve') return k === 'handle' ? ocean : k.startsWith('socket') ? blue : slate;
    if (b === 'lid' || b === 'pivot' || k === 'face0' || k === 'part' || b === 'plug') return finish;
    if (k === 'wall' || k === 'cone') return 0xb3e4e8;
    if (k === 'palm' || k === 'housing' || k === 'console' || k === 'bottle' || k === 'dummy') return bone;
    if (k.startsWith('face') || k === 'rim') return metal;
    if (k === 'railStop' || k === 'blocker' || k === 'bottleMark') return 0xaa4137;
    return k.includes('uide') ? metal : slate;
  }
  function mesh(parent, g, color, pos, translucent = false) {
    const obj = new T.Mesh(g, material(color, translucent));
    obj.position.fromArray(pos);
    obj.castShadow = !translucent;
    obj.receiveShadow = true;
    nodes[parent].add(obj);
    return obj;
  }
  for (const g of model.geoms) {
    const obj = mesh(g.parent, solid(g), tint(g), g.pos, ['wall', 'cone'].includes(g.name));
    // Faces shared by the three primitives of each integral rail need a
    // deterministic drawing order. Leave their geometry untouched.
    if (g.name.startsWith('keeper') || g.name.startsWith('cheek')) {
      obj.material = obj.material.clone();
      obj.material.polygonOffset = true;
      obj.material.polygonOffsetUnits = g.name.startsWith('keeper') ? -8 : -4;
      obj.material.polygonOffsetFactor = g.name.startsWith('keeper') ? -2 : -1;
    }
    const [w, x, y, z] = g.quat;
    obj.quaternion.set(x, y, z, w);
    parts.set(g.name, [obj, obj.material]);
  }
  // Reference surfaces, drive housing and witness marks are optional, never used for collision.
  function trim(parent, g, color, ...pos) {
    const o = mesh(parent, g, color, pos);
    context.push(o);
    return o;
  }
  function box(p, color, x, y, z, ...size) {
    return trim(p, new T.BoxGeometry(...size), color, x, y, z);
  }
  for (const [z, r, h, c] of [
    [28.7, 5.6, 1.4, ink],
    [30.3, 4.7, 1.8, metal],
    [32, 4.2, 1.6, slate],
    [35, 3.6, 4.4, bone],
  ])
    trim('head', cylinder(r, h), c, 0, 0, z);
  box('head', ink, 0, 0, 20, 32, 8, 1.5);
  for (const s of [-1, 1]) {
    box('jaw' + (s < 0 ? 'L' : 'R'), slate, s * 0.45, 0, 19, 3.1, 6, 2);
    for (const side of [-1, 1]) {
      trim('head', cylinder(0.96, 0.24), slate, 15 * s, side * 6, 24).rotation.x = Math.PI / 2;
      trim('head', cylinder(0.45, 0.28), ink, 15 * s, side * 6, 24).rotation.x = Math.PI / 2;
    }
    box('head', slate, 0, s * 6.01, 24, 13, 0.05, 1.8);
    for (let j = -1; j < 2; j++) box('head', bone, 2 * j, s * 6.05, 24, 0.75, 0.06, 1.2);
  }
  if (nodes.tube) {
    const r = model.geoms.find((g) => g.name === 'cap').size[0],
      s = r / 6.5;
    trim('lid', cylinder(0.75 * s, 4 * s), ink, 0, 0, 0).rotation.y = Math.PI / 2;
    trim('lid', new T.TorusGeometry(0.79 * r, 0.11 * s, 8, 48), 0x77ccc6, 0, r, s);
    box('tube', slate, 0, -r + 0.55 * s, -1.45 * s, 3.2 * s, 2.5 * s, 2.6 * s);
    for (const z of [6, 9, 12, 15])
      trim('tube', new T.TorusGeometry(5.4 * s, 0.06 * s, 6, 36), bone, 0, 0, -z * s);
    const pts = [[0, 0], ...model.geoms.filter((g) => g.name.endsWith('_lid')).map((g) => g.pos)];
    const xs = pts.map((p) => p[0]),
      ys = pts.map((p) => p[1]);
    const a = Math.min(...xs),
      b = Math.max(...xs),
      d = Math.min(...ys),
      e = Math.max(...ys);
    const dx = b - a + 18 * s,
      dy = e - d + 20 * s,
      height = s * 39.5;
    box('world', metal, (a + b) / 2, (d + e) / 2, -height - 1, dx, dy, 1.8);
    for (const i of [-1, 1]) {
      box('world', 0x90a9bc, (a + b) / 2, (d + e) / 2 + i * (dy / 2 + 1), -height / 2, dx + 4, 2, height);
      box('world', metal, (a + b) / 2 + i * (dx / 2 + 1), (d + e) / 2, -height / 2, 2, dy, height);
      box('world', ink, (a + b) / 2, (d + e) / 2 + i * (dy / 2 + 1), -3, dx + 4, 2.25, 1.4);
      for (const u of [-1, 1])
        box(
          'world',
          slate,
          (a + b) / 2 + u * (dx / 2 - 6),
          (d + e) / 2 + i * (dy / 2 - 5),
          -(47 + height) / 2,
          8,
          6,
          47 - height,
        );
      box('world', metal, 14, 105 + 9 * s * i, -12.2 * s - 1.8, 61, 2.2, 2);
      for (const x of [-12, 40])
        box('world', slate, x, 105 + 9 * s * i, -(47 + 12.2 * s + 2.8) / 2, 4, 2.2, 47 - 12.2 * s - 2.8);
    }
    for (const [x, y] of pts)
      if (x || y) trim('world', new T.TorusGeometry(r * 0.78, 0.08 * s, 6, 32), 0xc2d2df, x, y, s);
  } else if (nodes.pivot) {
    trim('world', cylinder(0.92, kind === 'ring' ? 14 : 32), ink, 0, 0, 0).rotation.y = Math.PI / 2;
    if (kind === 'ring') trim('world', new T.TorusGeometry(16, 0.52, 10, 60), metal, 0, 6, -3);
    else box('world', ink, 0, 12, -4, 27, 30, 2.5);
  } else if (nodes.key0) {
    for (const i of [-1, 0, 1]) {
      box('world', slate, 0, i * 10, -2, kind === 'panel' ? 19 : 9, 6, 2.5);
      trim('key' + i, new T.TorusGeometry(1.6, 0.14, 8, 32), bone, 0, 0, 1.03);
    }
  }
  if (nodes.plunger) {
    const flip = kind === 'under' ? -1 : 1;
    for (const i of [-1, 1]) box('world', metal, 6 * i, 0, -flip * 23, 5, 14, 14);
    box('world', slate, 0, 0, -flip * 31.5, 20, 18, 3);
    box('world', ink, 0, 0, -flip * 33.3, 17, 15, 0.6);
  }
  if (kind === 'twist') {
    trim('turntable', cylinder(8, 3), metal, 0, 0, -1.5);
    trim('world', cylinder(13, 1), ink, 0, 0, -30.5);
  }
  // Only v4 needs decorative feet. In v5 both feet are collision solids.
  if (nodes.sleeve && nodes.flex && !model.geoms.some((g) => g.name.startsWith('foot'))) {
    const guide = model.geoms.find((g) => g.name === 'runner0');
    const top = guide.pos[2] + guide.size[2];
    for (const g of model.geoms.filter((g) => g.name.startsWith('socketEnd'))) {
      const base = g.pos[2] - g.size[2];
      box('sleeve', slate, g.pos[0], g.pos[1], (top + base) * 0.5, g.size[0] * 2, g.size[1] * 2, base - top);
    }
  }
  let hits = [];
  return {
    world,
    update(f, pair, plain, gain) {
      set(f, gain);
      for (const o of context) o.visible = !plain;
      for (const [obj, mat] of hits) obj.material = mat;
      hits = (pair || '')
        .split('/')
        .filter(Boolean)
        .flatMap((name) =>
          parts.has(name)
            ? [parts.get(name)]
            : [...parts].filter(([k]) => k.startsWith(name)).map(([, obj]) => obj),
        )
        .filter(Boolean);
      for (const [obj] of hits) obj.material = material(0xd63224);
    },
  };
}
export function rig(host, models) {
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
  orbit.maxDistance = 640;
  orbit.maxPolarAngle = Math.PI * 0.7;
  scene.background = new T.Color(0xe3e9ee);
  scene.fog = new T.Fog(0xe3e9ee, 320, 730);
  scene.add(new T.HemisphereLight(0xfffefd, 0xb3c6d9, 1.82));
  const key = new T.DirectionalLight(0xfff3de, 2.35);
  key.position.set(-52, 43, 104);
  key.castShadow = true;
  Object.assign(key.shadow.camera, { left: -106, right: 106, top: 115, bottom: -113, near: 5, far: 220 });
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
  let last = '',
    frame,
    active,
    dirty = true;
  function position(view, kind) {
    last = view + kind;
    const s = kind === 'pcr200' ? 0.63 : 1;
    const task = ['ep15', 'pcr200'].includes(kind) ? null : kind;
    deck.position.z = kind === 'under' ? -159.02 : -47.02;
    grid.position.z = deck.position.z + 0.02;
    const rear = kind === 'under' ? -1 : 1;
    const work =
      kind === 'cover'
        ? [
            [-12, 16, 23],
            [102, 155, 75],
          ]
        : kind === 'ring'
          ? [
              [-14, 9, 8],
              [42, 99, 38],
            ]
          : ['panel', 'button'].includes(kind)
            ? [
                [-14, 0, 6],
                [55, 90, 60],
              ]
            : [
                [6, 0, (kind === 'twist' ? 6 : 11) * rear],
                [71, -150, 32 * rear],
              ];
    const presets = {
      bench: [
        [0, 50, 2],
        [158, -313, 214],
      ],
      rack: [
        [0, 0, 0],
        [84, -143, 107],
      ],
      grasp: [
        [0, 0, 4],
        [29, -64, 38],
      ],
      slide: [
        [21, 105, 6],
        [37, 124, 53],
      ],
      bearing: [
        [0, 105, -0.65 * s],
        [34 * s, 24 * s, 5.5 * s],
      ],
      rail: [
        [-3 * s, 105, -2.5 * s],
        [-37 * s, 12 * s, 6 * s],
      ],
      head: [
        [-15, 105, 8],
        [29, 98, 28],
      ],
      tip: [
        [0, 105, 4 * s],
        [39 * s, 22 * s, 14 * s],
      ],
      top: [
        [0, 48, 0],
        [0, -0.01, 400],
      ],
    };
    let [at, offset] = task ? work : presets[view];
    if (task) {
      if (view === 'top') offset = [0, -0.1, 175];
      if (view === 'bench') offset = offset.map((v) => v * 1.72);
      if (view === 'tip') {
        at = [
          0,
          kind === 'cover' ? 23 : kind === 'ring' ? 11 : 0,
          kind === 'cover' ? 22 : kind === 'ring' ? 6 : 4 * rear,
        ];
        offset = [39, 46, 25 * rear];
      }
    }
    orbit.target.fromArray(at);
    camera.position
      .fromArray(offset)
      .multiplyScalar(Math.max(1, (view === 'bench' || view === 'top' ? 1.13 : 1.04) / camera.aspect))
      .add(orbit.target);
    key.target.position.fromArray(at);
    key.position.copy(orbit.target).add(new T.Vector3(-52, 43, 104));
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
  return (f, key, o, pair, plain, gain) => {
    if (!host.clientWidth) return;
    const kind = o.task || o.kind;
    if (last !== key + kind) position(key, kind);
    if (frame !== f) {
      frame = f;
      const id = o.model;
      if (!stages[id]) stages[id] = stage(models[id], kind);
      if (active !== stages[id]) {
        if (active) scene.remove(active.world);
        active = stages[id];
        scene.add(active.world);
      }
      active.update(f, pair, plain, gain);
      dirty = true;
    }
    if (dirty) {
      renderer.render(scene, camera);
      dirty = false;
    }
  };
}

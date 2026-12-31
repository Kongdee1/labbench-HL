import { pistonArea } from './flow.js';
import * as T from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import {
  S,
  T as DST,
  W,
  PAN,
  media,
  base,
  BIN,
  DUST,
  rack,
  pdRack,
  tipAt,
  docks,
  parked,
  area,
  tubeHeight,
  liquidTop,
  smooth,
} from './engine.js';

export function model(canvas, armFactory = null) {
  const renderer = new T.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.8));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(29, 1, 0.45, 4000);
  const pm = new T.PMREMGenerator(renderer),
    room = new RoomEnvironment();
  scene.environment = pm.fromScene(room, 0.04).texture;
  scene.environmentIntensity = 0.52;
  room.dispose();
  pm.dispose();
  const light = new T.DirectionalLight(0xfff8ec, 1.65);
  light.position.set(260, 540, 260);
  light.castShadow = true;
  light.shadow.mapSize.set(2048, 2048);
  light.shadow.normalBias = 0.23;
  light.shadow.bias = -0.00015;
  Object.assign(light.shadow.camera, {
    left: -380,
    right: 380,
    top: 480,
    bottom: -260,
    near: 1,
    far: 1300,
  });
  scene.add(light, new T.HemisphereLight(0xe3efff, 0xdde3ef, 0.78));
  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = true;
  controls.maxPolarAngle = 1.53;
  controls.minDistance = 36;
  controls.maxDistance = armFactory ? 4200 : 2000;
  const material = (color, metalness = 0.08, roughness = 0.44) =>
    new T.MeshStandardMaterial({ color, metalness, roughness });
  const white = material(0xf4f6f6),
    alloy = material(0xaab9c4, 0.74, 0.29),
    silver = material(0xd2dfe8, 0.68, 0.29),
    dark = material(0x203440, 0.45),
    ink = material(0x101d25),
    teal = material(0x047b72, 0.42),
    black = material(0x152029),
    grey = material(0x637881, 0.5),
    amber = material(0xf8a650),
    lightTeal = material(0x47d8ba);
  const glass = (opacity, color = 0x8ec9da) =>
    new T.MeshPhongMaterial({
      color,
      transparent: true,
      opacity,
      shininess: 94,
      specular: 0xffffff,
      depthWrite: false,
      side: T.DoubleSide,
    });
  const wall = glass(0.17),
    lip = glass(0.65, 0x89b9c8),
    pp = glass(0.29, 0xb7d7de),
    highlight = glass(0.66, 0xffffff);
  function group(p, x = 0, y = 0, z = 0) {
    const o = new T.Group();
    o.position.set(x, y, z);
    p.add(o);
    return o;
  }
  function mesh(p, g, m, x = 0, y = 0, z = 0) {
    const o = new T.Mesh(g, m);
    o.position.set(x, y, z);
    p.add(o);
    o.castShadow = o.receiveShadow = !m.transparent;
    return o;
  }
  const box = (p, x, y, z, w, h, d, m, r = 0) =>
    mesh(p, r ? new RoundedBoxGeometry(w, h, d, 2, r) : new T.BoxGeometry(w, h, d), m, x, y, z);
  const cyl = (p, x, y, z, r, h, m, rt = r, open = false) =>
    mesh(p, new T.CylinderGeometry(rt, r, h, 48, 1, open), m, x, y, z);
  const ring = (p, y, r, t, m) => {
    let o = mesh(p, new T.TorusGeometry(r, t, 10, 64), m, 0, y, 0);
    o.rotation.x = Math.PI / 2;
    return o;
  };
  const point = (a, h) => new T.Vector3(a[0] - 150, h, 150 - a[1]);
  function at(a, h) {
    let g = group(scene);
    g.position.copy(point(a, h));
    return g;
  }
  function sign(p, x, y, z, w, h, initial, fg = '#e8f4f4', bg = '#19343e', tilt = 0) {
    const c = document.createElement('canvas');
    c.width = 640;
    c.height = Math.round((640 * h) / w);
    const ctx = c.getContext('2d'),
      map = new T.CanvasTexture(c);
    map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 4;
    const obj = mesh(
      p,
      new T.PlaneGeometry(w, h),
      new T.MeshBasicMaterial({ map, transparent: !bg }),
      x,
      y,
      z,
    );
    obj.rotation.x = tilt;
    obj.castShadow = false;
    obj.renderOrder = 6;
    let old;
    const set = (str) => {
      if (str === old) return;
      old = str;
      ctx.clearRect(0, 0, c.width, c.height);
      if (bg) {
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, c.width, c.height);
      }
      ctx.fillStyle = fg;
      ctx.font = '600 ' + Math.floor(c.height * 0.68) + 'px Menlo,monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(str, 320, c.height * 0.54, 590);
      map.needsUpdate = true;
    };
    set(initial);
    return set;
  }
  function bolt(p, x, y, z, r = 2) {
    cyl(p, x, y, z, r, 0.65, grey);
    mesh(p, new T.CylinderGeometry(0.48 * r, 0.48 * r, 0.76, 6), ink, x, y, z);
  }
  const shadow = mesh(
    scene,
    new T.PlaneGeometry(4000, 4000),
    new T.ShadowMaterial({ opacity: 0.16 }),
    0,
    -31,
    0,
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.receiveShadow = true;
  // Fixed deck and encoded XY axes. X and Y translations are nested.
  box(scene, 0, -14, 0, 446, 24, 428, dark, 7);
  box(scene, 0, -3, 0, 442, 6, 424, silver, 3);
  box(scene, 0, -0.95, 0, 362, 2, 339, white, 1);
  if (!armFactory) {
    for (const x of [-203, 203])
      for (const z of [-185, 185]) {
        cyl(scene, x, -27, z, 13, 8, ink);
        box(scene, x, 129, z, 22, 258, 26, alloy, 2);
        for (const dx of [-5, 5]) box(scene, x + dx, 129, z + 13.1, 3, 254, 0.6, grey);
        box(scene, x, 10, z, 32, 20, 34, teal, 3);
        box(scene, x, 250, z, 28, 20, 34, dark, 2);
      }
    for (const x of [-203, 203]) {
      box(scene, x, 268, -44, 26, 24, 470, alloy, 2);
      box(scene, x, 282, -44, 10, 5, 466, grey, 1);
      box(scene, x, 268, 193, 26, 24, 5, dark, 1);
      box(scene, x, 268, -289, 43, 43, 47, dark, 3);
      for (const y of [263, 273]) box(scene, x, y, 191, 15, 2, 3, ink);
    }
  }
  for (let i = -150; i <= 150; i += 25) {
    box(scene, i, 0.14, 0, 0.18, 0.1, 310, alloy);
    box(scene, 0, 0.14, i, 310, 0.1, 0.18, alloy);
  }
  for (let x of [-168, 168]) for (let z of [-158, -75, 0, 75, 158]) bolt(scene, x, 0.25, z, 2.6);
  sign(scene, -75, -14, 214.1, 109, 12, 'LABBENCH   /   T03', '#eefafa', null);
  for (let i = 0; i < 3; i++) box(scene, 160 + i * 12, -14, 214, 7, 3, 2, i ? grey : lightTeal);
  const bridge = group(scene),
    slide = group(bridge),
    tool = group(armFactory ? scene : slide);
  const drawArm = armFactory?.(scene, tool);
  bridge.visible = !drawArm;
  for (const x of [-203, 203]) {
    box(bridge, x, 292, -80, 36, 17, 56, teal, 3);
    for (let dx of [-10, 10]) for (let z of [-100, -60]) bolt(bridge, x + dx, 301, z);
  }
  box(bridge, 0, 320, -80, 440, 39, 32, silver, 2);
  for (const y of [308, 330]) {
    box(bridge, 0, y, -62, 418, 6, 5, grey, 1);
    box(bridge, 0, y, -59, 414, 2, 0.6, alloy);
  }
  for (let x = -195; x <= 195; x += 15) box(bridge, x, 320, -63, 0.65, 5, 2, dark);
  box(bridge, -231, 320, -80, 24, 44, 44, dark, 2);
  box(bridge, 220, 320, -80, 6, 40, 32, teal);
  box(slide, 0, 318, -51, 65, 80, 15, dark, 3);
  const source = at(S, base),
    dest = at(DST, PAN),
    waste = at(W, base);
  for (const [g, id] of [
    [source, 'S1  /  SOURCE'],
    [waste, 'W1  /  WASTE'],
  ]) {
    box(g, 0, -26, 0, 72, 47, 68, dark, 5);
    box(g, 0, -4, 0, 74, 8, 70, alloy, 3);
    cyl(g, 0, 0.5, 0, 25, 1, grey);
    ring(g, 1, 23, 1.6, id[0] === 'S' ? teal : amber);
    sign(g, 0, -22, 34.1, 55, 9, id, id[0] === 'S' ? '#81f6de' : '#ffc077', null);
    for (let x of [-29, 29]) for (let z of [-26, 26]) bolt(g, x, 0.4, z);
  }
  box(dest, 0, -40, -30, 127, 68, 213, white, 8);
  box(dest, 0, -67, -30, 128, 12, 214, dark, 4);
  box(dest, 0, -6, -30, 126, 4, 211, alloy, 2);
  cyl(dest, 0, -3, 0, 31, 3, dark);
  cyl(dest, 0, -1, 0, 25, 2, silver);
  for (let x of [-52, 52]) for (let z of [59, -115]) bolt(dest, x, -3.8, z, 2.6);
  box(dest, 0, -31, 77, 107, 34, 2, ink, 1);
  const display = sign(dest, -8, -31, 78.25, 79, 20, '0.0 mg', '#89ffd9', '#13272a');
  box(dest, 42, -31, 78, 8, 7, 3, teal, 1);
  sign(dest, 0, -3.6, 50, 64, 10, 'B1   /   0.1 mg', '#364a5d', null, -Math.PI / 2);
  for (let j = 0; j < 7; j++) box(dest, 63.6, -39, 6 + j * 6, 1, 14, 2, grey);
  // Glass scale and short pouring lip.
  function beaker(p) {
    cyl(p, 0, 30, 0, 21, 60, wall, 21, true);
    cyl(p, 0, 1, 0, 21, 2, pp);
    ring(p, 59.8, 21, 0.75, lip);
    ring(p, 1, 20.7, 0.48, lip);
    box(p, -21.6, 59, 0, 6, 1.2, 6, pp, 1);
    for (let i = 1; i <= 5; i++) {
      let h = 2 + (i * 10000) / area;
      box(p, -3, h, 20.92, 6, 0.44, 0.24, grey);
      sign(p, 4, h, 21, 5.3, 3.5, String(i * 10), '#233843', null);
    }
    for (let a of [-1.06, 0.91]) {
      let s = group(p);
      s.rotation.y = a;
      box(s, 0, 30, 21.04, 0.65, 54, 0.15, highlight);
    }
  }
  beaker(source);
  beaker(waste);
  const cup = group(dest);
  beaker(cup);
  const ep = group(dest, 0, 4, 0);
  cyl(ep, 0, -2, 0, 18, 4, teal);
  ring(ep, -0.2, 16, 0.35, silver);
  for (let x of [-8.6, 8.6]) box(ep, x, 6, 0, 2.6, 13, 4.5, alloy, 0.6);
  ring(ep, 12, 6.2, 1.65, teal);
  cyl(ep, 0, 9.45, 0, 1.8, 18.9, pp, 5.35, true);
  cyl(ep, 0, 28.9, 0, 5.4, 20, pp, 5.4, true);
  ring(ep, 38.9, 5.25, 0.45, lip);
  ring(ep, 19, 5.35, 0.18, lip);
  cyl(ep, 0, 0.4, 0, 1.83, 0.8, lip);
  box(ep, -9.2, 38, 0, 8, 1.1, 3.6, pp, 0.35);
  cyl(ep, -17, 38.3, 0, 6.2, 1.7, pp);
  const cap = group(ep, -17, 39.3, 0);
  ring(cap, 0.8, 4.5, 0.7, lip);
  for (let j = 0; j < 3; j++) {
    let y = 1.1 + tubeHeight((j + 1) * 500);
    box(ep, -1.1, y, 5.32, 2, 0.18, 0.1, grey);
    sign(ep, 1.85, y, 5.4, 3.5, 1.75, ((j + 1) / 2).toFixed(1), '#263944', null);
  }
  const fluid = material(0x219fc3, 0.18, 0.2);
  const srcFill = cyl(source, 0, 0, 0, 19, 1, fluid);
  const wasteFill = cyl(waste, 0, 0, 0, 19, 1, fluid);
  const cupFill = cyl(cup, 0, 0, 0, 19, 1, fluid);
  const pile = cyl(cup, 0, 0, 0, 1, 1, fluid, 0.08);
  const epLower = mesh(ep, new T.CylinderGeometry(4.35, 1.45, 1, 48), fluid);
  const epUpper = cyl(ep, 0, 0, 0, 4.35, 1, fluid);
  // The drive stays on the carriage. Only the dry adapters/valved bottles dock.
  box(slide, 0, 317, -39, 40, 252, 15, alloy, 2);
  box(slide, 0, 319, -28, 32, 228, 7, grey, 1);
  box(slide, 0, 455, -29, 45, 28, 35, dark, 3);
  box(slide, 0, 354, -22, 38, 132, 8, white, 2);
  box(slide, 0, 413, -16, 38, 11, 8, teal, 1);
  box(slide, 0, 365, 0, 27, 72, 36, alloy, 3);
  cyl(tool, 0, 236, 0, 9, 198, silver);
  cyl(tool, 0, 145, 0, 12, 18, white);
  // Flexure envelope 47 x 12 x 6 mm. Frame and links are illustrative.
  box(tool, 0, 133, 0, 50, 7, 20, dark, 1);
  box(tool, -18, 128, 0, 9, 5, 10, silver, 1);
  box(tool, 0, 122.5, 0, 47, 6, 12, alloy, 0.8);
  box(tool, 18, 116.5, 0, 8, 6, 10, silver, 1);
  box(tool, 0, 111.5, 0, 44, 4, 15, grey, 1);
  for (const x of [-5, 5]) {
    const hole = cyl(tool, x, 122.5, 6.1, 2, 0.35, black);
    hole.rotation.x = Math.PI / 2;
  }
  cyl(tool, 0, 104.75, 0, 22.5, 9.5, dark);
  const statusRing = ring(tool, 105, 22.25, 0.8, amber);
  const latch = group(tool);
  for (let i = 0; i < 3; i++) {
    const dog = group(latch);
    dog.rotation.y = (i * Math.PI * 2) / 3;
    box(dog, 0, 102, 22.6, 6, 3, 1.4, silver, 0.35);
  }
  const readout = sign(tool, 0, 133, 10.1, 46, 7, 'TARE', '#85ffe1', '#122e39');
  const indicator = material(0xca573e);
  const tones = [teal, material(0x3a6698), material(0xac692e), material(0x77669b), material(0x514cb1)];
  const units = docks.map((xy, i) => {
    const pad = at(xy, 0),
      body = at(xy, parked);
    box(pad, 0, 6, 0, 64, 12, 56, dark, 3);
    box(pad, 0, 15, 0, 45, 6, 46, teal, 2);
    // Discrete side cradles leave a central opening for the cartridge.
    for (const x of [-25, 25]) {
      box(pad, x, 63, 0, 6, 102, 24, alloy, 1);
      box(pad, x * 0.88, 111.6, 0, 11, 6, 27, tones[i], 1);
    }
    box(pad, 0, 56, -22, 40, 88, 5, white, 2);
    box(pad, 0, 12, 25, 58, 20, 6, tones[i], 2);
    sign(
      pad,
      0,
      12,
      28.2,
      53,
      12,
      ['L1  AIR', 'P1  NaCl', 'P2  DRY', 'P3  MIX', 'L2  PISTON'][i],
      '#ffffff',
      null,
    );
    cyl(body, 0, 96.3, 0, 22.5, 7.4, alloy);
    ring(body, 94, 22.3, 0.6, tones[i]);
    cyl(body, 0, 86.3, 0, 14, 12.6, white);
    ring(body, 84, 14, 0.85, tones[i]);
    sign(body, 0, 88, 14.2, 16, 6, ['L1', 'P1', 'P2', 'P3', 'L2'][i], '#12323e', null);
    for (const a of [0, 1.57, 3.14, 4.71]) bolt(body, 16 * Math.cos(a), 100, 16 * Math.sin(a), 1.5);
    if (i === 4) {
      cyl(body, 0, 75.5, 0, 6, 9, tones[i], 9);
      ring(body, 73, 6.45, 0.48, silver);
      cyl(body, 0, 70, 0, 3.65, 3, silver);
      for (const x of [-1, 1]) box(body, x * 4.9, 74, 0, 1.4, 6, 2.8, amber, 0.3);
      return { body, pad };
    }
    if (!i) {
      cyl(body, 0, 75.5, 0, 5, 9, teal, 9);
      cyl(body, 0, 70, 0, 3.7, 3, silver);
      return { body, pad };
    }
    cyl(body, 0, 53, 0, 12, 54, pp, 12, true);
    ring(body, 78, 12, 0.6, silver);
    const stock = cyl(body, 0, 48, 0, 10.3, 1, material(media[i + 2].color, 0, 0.86));
    for (let k = 0; k < 5; k++) box(body, 3, 34 + k * 9, 11.7, k % 2 ? 3 : 6, 0.42, 0.4, grey);
    cyl(body, 0, 23, 0, 12.4, 7, tones[i]);
    cyl(body, 0, 15, 0, 6, 9, silver, 11);
    cyl(body, 0, 6, 0, 3.35, 10, dark, 6);
    const pin = cyl(body, 0, 3.5, 0, 1.25, 7, alloy);
    box(body, 3, 1, -3.7, 15, 1.2, 1.1, silver, 0.25);
    const shutter = box(body, 0, 0, 0, 7, 0.8, 7, teal, 0.3);
    const sealLamp = ring(body, 10.8, 6, 0.64, lightTeal);
    return { body, pad, stock, pin, shutter, sealLamp };
  });
  const pip = group(scene);
  function tipShape(g) {
    cyl(g, 0, 35, 0, 0.58, 70, pp, 4.15, true);
    ring(g, 68, 4, 0.58, teal);
    cyl(g, 0, 65, 0, 3.74, 4, white);
  }
  tipShape(pip);
  const coating = cyl(pip, 0, 22, 0, 0.65, 37, glass(0.43, 0xdc9523), 2.37, true);
  const aspirate = cyl(pip, 0, 0, 0, 0.45, 1, fluid, 3.82);
  // CP1000 reference envelope. The tapered nose and telescopic drive are approximations.
  function cartridge(g) {
    cyl(g, 0, 4, 0, 0.86, 8, pp, 1.15, true);
    ring(g, 0.14, 0.685, 0.175, silver);
    cyl(g, 0, 13, 0, 1.15, 10, pp, 3.7, true);
    cyl(g, 0, 41.2, 0, 3.7, 46.4, pp, 3.7, true);
    cyl(g, 0, 67.4, 0, 4.7, 6, tones[4]);
    ring(g, 65, 4.39, 0.3, white);
    for (let i = 0; i <= 10; i++)
      box(g, -1, 18 + (i * 100) / pistonArea, 3.5, i % 5 ? 1.2 : 2.5, 0.19, 0.16, dark);
    const piston = group(g, 0, 18, 0);
    cyl(piston, 0, 2, 0, 2.78, 4, white);
    cyl(piston, 0, 0.65, 0, 2.8, 1.3, tones[4]);
    ring(piston, 3.2, 2.65, 0.14, black);
    const rod = cyl(g, 0, 44, 0, 1.58, 44, silver);
    return { piston, rod };
  }
  const cp = group(scene),
    { piston, rod } = cartridge(cp);
  const barrel = cyl(cp, 0, 18, 0, 2.8, 1, fluid);
  const throat = cyl(cp, 0, 4, 0, 0.51, 8, fluid);
  const cone = cyl(cp, 0, 13, 0, 0.51, 10, fluid, 2.8);
  function buildRack(pd) {
    const fresh = at(pd ? pdRack : rack, 0),
      tone = pd ? tones[4] : teal;
    box(fresh, 0, 6, 0, 58, 12, 58, dark, 3);
    for (const x of [-26, 26]) box(fresh, x, 41, 0, 3, 65, 49, pp);
    for (let k = -24; k <= 24; k += 12) {
      box(fresh, k, 74, 0, 2, 3, 52, tone, 0.6);
      box(fresh, 0, 74, k, 52, 3, 2, tone, 0.6);
    }
    sign(fresh, 0, 6, 29.1, 47, 8, pd ? 'CP1000  /  16' : 'AIR  /  16', '#83e2d7', null);
    return Array.from({ length: 16 }, (_, i) => {
      const g = at(tipAt(i, pd), 12);
      if (pd) cartridge(g);
      else tipShape(g);
      return g;
    });
  }
  const tips = buildRack(false),
    pistons = buildRack(true);
  for (const [xy, w, h, title] of [
    [BIN, 58, 83, 'TIPS'],
    [DUST, 39, 64, 'DUST'],
  ]) {
    const g = at(xy, 0);
    box(g, 0, 3, 0, w, 6, w, dark, 1);
    for (const j of [-1, 1]) {
      box(g, (j * (w - 3)) / 2, h / 2, 0, 3, h, w, grey, 1);
      box(g, 0, h / 2, (j * (w - 3)) / 2, w, h, 3, dark, 1);
      box(g, 0, h, (j * (w - 3)) / 2, w, 3, 3, amber, 0.5);
    }
    sign(g, 0, h - 16, w / 2 + 0.2, w - 5, 10, title, '#ffd991', null);
  }
  const jet = cyl(tool, 0, 0, 0, 0.45, 1, fluid);
  const particles = new T.InstancedMesh(new T.IcosahedronGeometry(0.38), fluid, 110);
  tool.add(particles);
  const dummy = new T.Object3D();
  function fill(o, vol) {
    let h = vol / area;
    o.visible = h > 0.001;
    o.scale.y = h;
    o.position.y = 2 + h / 2;
  }
  function frustum(o, h, bottom, r0, r1) {
    o.visible = h > 0.001;
    if (!o.visible) return;
    const old = o.userData.r1;
    if (Math.abs((old || 0) - r1) > 0.001) {
      o.geometry.dispose();
      o.geometry = new T.CylinderGeometry(r1, r0, 1, 48);
      o.userData.r1 = r1;
    }
    o.scale.y = h;
    o.position.y = bottom + h / 2;
  }
  let view = 'auto',
    manual = false;
  controls.addEventListener('start', () => {
    manual = true;
  });
  function draw(plan, s) {
    const { c } = plan,
      { powder, color } = media[c.id],
      { pos, e, u } = s;
    const [x, y, z] = pos;
    bridge.position.z = 150 - y;
    slide.position.x = x - 150;
    tool.position.y = z;
    if (drawArm) {
      tool.position.copy(point([x, y], z));
      drawArm(plan, s);
    }
    const stopped = e.kind === 'stop',
      stage = e.stage;
    statusRing.material = stopped ? indicator : s.mounted ? lightTeal : amber;
    latch.rotation.y =
      0.63 * (e.kind === 'lock' ? smooth(u) : e.kind === 'unlock' ? 1 - smooth(u) : +s.mounted);
    readout(stopped ? 'HOLD' : s.coarse == null ? '-- mg' : s.coarse + ' mg');
    units.forEach(({ body, stock, pin, shutter, sealLamp }, i) => {
      const active = i === plan.slot;
      body.position.copy(active && s.mounted ? point([x, y], z) : point(docks[i], parked));
      if (stock) {
        const height = (active ? s.src / c.rho : plan.stock.heads[i].volume) / (Math.PI * 10.3 ** 2);
        stock.scale.y = height;
        stock.position.y = 27 + height / 2;
        const opening = !active
          ? 0
          : e.kind === 'seal'
            ? e.b.sealed
              ? 1 - smooth(u)
              : 1
            : ['dose', 'discard'].includes(e.kind)
              ? 1
              : s.sealed
                ? 0
                : 1;
        shutter.position.x = opening * 7;
        sealLamp.material = opening > 0.02 ? amber : lightTeal;
        pin.position.y =
          3.5 + (active && ['dose', 'discard'].includes(e.kind) ? 3 * Math.sin(Math.PI * u) : 0);
      }
    });
    tips.forEach((tip, i) => (tip.visible = i >= (plan.pd ? plan.stock.tips : s.tips)));
    pistons.forEach((tip, i) => (tip.visible = i >= (plan.pd ? s.tips : plan.stock.pistons)));
    pip.visible = s.tip && !plan.pd;
    cp.visible = s.tip && plan.pd;
    pip.position.copy(point([x, y], z - (e.kind === 'eject' ? 90 * u * u : 0)));
    cp.position.copy(pip.position);
    if (cp.visible) {
      const stroke = Math.max(0, s.load - s.film) / c.rho / pistonArea;
      piston.position.y = 18 + stroke;
      rod.scale.y = (66 - piston.position.y - 4) / 44;
      rod.position.y = (66 + piston.position.y + 4) / 2;
      barrel.visible = throat.visible = cone.visible = stroke > 0.0001;
      barrel.scale.y = Math.max(0.001, stroke);
      barrel.position.y = 18 + stroke / 2;
    }
    ep.visible = c.tube;
    cup.visible = !c.tube;
    fluid.color.set(color);
    fluid.roughness = powder ? 0.91 : 0.16;
    fill(srcFill, powder ? 0 : s.src / c.rho);
    fill(wasteFill, powder ? 0 : (s.waste - s.tipWaste) / c.rho);
    fill(cupFill, powder ? 0 : s.cup / c.rho);
    const a = s.cup / c.rho;
    const radius = Math.min(18, Math.cbrt((3 * a) / (Math.PI * 0.62))),
      hPile = (3 * a) / (Math.PI * radius ** 2 || 1);
    pile.visible = powder && a > 0;
    pile.scale.set(radius, hPile, radius);
    pile.position.y = 2 + hPile / 2;
    const ht = tubeHeight(a);
    frustum(epLower, Math.min(ht, 17), 1.1, 1.45, 1.45 + (Math.min(ht, 17) * 2.9) / 17);
    epUpper.visible = ht > 17;
    epUpper.scale.y = Math.max(0.01, ht - 17);
    epUpper.position.y = 18.1 + epUpper.scale.y / 2;
    coating.visible = s.film > 0;
    const hTip = 70 * Math.cbrt(Math.min(1, Math.max(0, s.load - s.film) / c.rho / 1000));
    frustum(aspirate, hTip, 0, 0.44, 0.44 + hTip * 0.048);
    const flowing = ['discard', 'dose'].includes(e.kind) && u > 0 && u < 1;
    const outlet =
      e.kind === 'discard'
        ? powder
          ? 63
          : base + 2 + (s.waste - s.tipWaste) / c.rho / area
        : powder
          ? PAN + 2 + hPile
          : liquidTop(c, s.cup);
    const dist = Math.max(0.1, z - outlet);
    jet.visible = flowing && !powder;
    particles.visible = flowing && powder;
    if (jet.visible) {
      const thick =
        Math.min(
          1.6,
          0.44 + Math.sqrt(Math.abs(e.kind === 'dose' ? e.b.cup - e.a.cup : e.a.load - e.b.load)) * 0.035,
        ) *
        Math.sin(Math.PI * u) ** 0.4;
      jet.scale.set(thick, dist, thick);
      jet.position.y = -dist / 2;
    }
    if (particles.visible) {
      particles.count = Math.min(
        110,
        Math.ceil(Math.abs(e.kind === 'dose' ? e.b.cup - e.a.cup : e.a.load - e.b.load) * 0.7 + 4),
      );
      for (let i = 0; i < particles.count; i++) {
        let age = (u * 7 + i * 0.618) % 1,
          r = (1 + age * 2) * Math.sin(i * 2.78);
        dummy.position.set(r * Math.sin(i * 16), -dist * age * age, r * Math.cos(i * 16));
        dummy.updateMatrix();
        particles.setMatrixAt(i, dummy.matrix);
      }
      particles.instanceMatrix.needsUpdate = true;
    }
    display(s.reading.toFixed(1) + ' mg');
    const { clientWidth: w, clientHeight: h } = canvas;
    if (w !== canvas._w || h !== canvas._h) {
      canvas._w = w;
      canvas._h = h;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
    if (!manual) {
      const focus = point([150, 154], 157),
        off = new T.Vector3(203, 286, 817);
      const pose = (xy, h, v) => [point(xy, h), new T.Vector3(...v)];
      const full = armFactory
        ? pose([150, -165], 375, [2050, 625, -1110])
        : pose([150, 154], 203, [312, 388, 1330]);
      const station = pose(docks[plan.slot], 107, [62, 72, 284]);
      const receiver = pose(DST, c.tube ? 103 : 112, c.tube ? [51, 56, 163] : [53, 65, 217]);
      const pickup = pose(S, 126, [-43, 45, 191]);
      const follow = (a, v) => {
        focus.lerp(a[0], v);
        off.lerp(a[1], v);
      };
      if (view === 'auto') {
        const clamp = (t) => smooth(Math.min(1, Math.max(0, t)));
        follow(full, 1 - clamp((s.t - 0.45) / 1.25));
        for (const a of plan.events) {
          const weight = Math.min(clamp((s.t - a.a.t + 0.85) / 0.85), clamp((a.b.t + 0.9 - s.t) / 0.9));
          if (!weight) continue;
          if (['scan', 'lock', 'unlock'].includes(a.kind)) follow(station, weight);
          if (['fit', 'grip'].includes(a.kind))
            follow(pose(plan.pd ? pdRack : rack, 85, [58, 95, 230]), weight);
          if (
            !powder &&
            (['sample', 'settle', 'film'].includes(a.kind) ||
              a.label === '慢速脱离液面' ||
              (a.kind === 'stop' && a.a.pos[0] === S[0]))
          )
            follow(pickup, weight);
          if (['seal', 'retain', 'alarm'].includes(a.kind))
            follow(pose(a.a.pos, a.a.pos[2] - 1, [40, 33, 137]), weight);
          if (a.kind === 'move' && a.label === '返回专属工具位' && powder)
            follow(pose([x, y], z + 58, [106, 113, 435]), weight);
          if (a.kind === 'dose' || a.kind === 'weigh' || a.kind === 'compare' || a.stage === 4)
            follow(receiver, weight);
          if (a.kind === 'coarse' && a.stage === 1)
            follow(pose(a.a.pos, a.a.pos[2] + 85, [47, 48, 332]), weight);
          if (a.kind === 'eject') follow(pose(BIN, 119, [55, 44, 277]), weight);
          if (a.kind === 'discard' || (powder && a.kind === 'stop' && a.a.pos[0] === DUST[0]))
            follow(
              pose(powder ? DUST : W, powder ? 85 : 112, powder ? [-108, 126, 151] : [58, 79, 235]),
              weight,
            );
          if (a.kind === 'finish') follow(receiver, weight);
          if (a.kind === 'stop' && a.a.pos[1] === 284) follow(station, weight);
          if (a.kind === 'stop' && a.a.pos[1] === 113) follow(receiver, weight);
        }
      } else
        follow(
          {
            full,
            deck: pose([150, 150], 144, [440, 310, 690]),
            source: pickup,
            dock: station,
            dest: receiver,
            tool: pose([x, y], z + 82, [48, 57, 342]),
          }[view] || full,
          1,
        );
      off.multiplyScalar(Math.max(1, 1.2 / camera.aspect));
      controls.target.copy(focus);
      camera.position.copy(focus).add(off);
    }
    controls.update();
    renderer.render(scene, camera);
  }
  return {
    draw,
    view(v) {
      manual = false;
      view = v;
    },
    controls,
  };
}

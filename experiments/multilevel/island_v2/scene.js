import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { models } from '../../../library/models/v1.js';
import { liquidHeight } from '../v1/engine.js';
import { createArm } from './arm.js';
import { spec, L as original } from '../island_v1/engine.js';
import config from '../../../library/assemblies/island-b-v2.json' with { type: 'json' };

const { layout: L, bottleIds, service, carrier } = config;
const drawerX = (side, extension) => (side === 'I' ? -1 : 1) * (L.windowX + (1 - extension) * L.drawerTravel);
function orient(part, values, i = 0) {
  // Replay quaternions are scalar-first. Three.js expects scalar-last.
  part.quaternion.set(values[i + 1], values[i + 2], values[i + 3], values[i]).normalize();
}

export function islandView(canvas, onPick) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(Math.max(1.5, window.devicePixelRatio || 1), 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-1000, 1000, 800, -800, 10, 12000);
  const controls = new OrbitControls(camera, canvas);
  controls.maxPolarAngle = Math.PI * 0.49;
  controls.minZoom = 0.45;
  controls.maxZoom = 6;
  const hemisphere = new T.HemisphereLight(0xf4f8ff, 0xe7ecff, 1.82);
  const sun = new T.DirectionalLight(0xfff8e9, 1.9);
  sun.position.set(-840, 1750, 990);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {
    left: -1230,
    right: 1230,
    top: 1510,
    bottom: -940,
    near: 50,
    far: 4000,
  });
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.normalBias = 0.9;
  sun.shadow.bias = -0.00019;
  const rim = new T.DirectionalLight(0xb8e8ff, 1.12);
  rim.position.set(400, 700, -500);
  scene.add(hemisphere, sun, rim);
  const { mesh, mat, box, group, cyl, bottle } = models(T);
  const navy = 0x213548,
    steel = 0xa5b7c6,
    white = 0xdce2e8,
    mid = 0x698397,
    teal = 0x00868c,
    black = 0x142634;
  const mint = 0x6adace,
    gold = 0xffa020;
  const fixed = group(scene);
  // Keep all painted rings and badges level with the supporting surface.
  function paint(m) {
    m.material.polygonOffset = true;
    m.material.polygonOffsetFactor = -1;
    m.material.polygonOffsetUnits = -1;
    return m;
  }
  const flat = (c) => new T.MeshBasicMaterial({ color: c });
  function block(p, c, x, y, z, w, h, d, r = 5) {
    return mesh(p, new RoundedBoxGeometry(w, h, d, 2, r), c, x, y, z);
  }
  function ring(p, c, x, y, z, r, w) {
    const m = mesh(p, new T.RingGeometry(r - w, r, 64), c, x, y, z);
    m.rotation.x = -Math.PI / 2;
    return m;
  }
  function print(p, text, x, y, z, w, h, ink = '#fff', bg = '#213548', face = 'top') {
    const el = document.createElement('canvas');
    el.width = 512;
    el.height = Math.round((512 * h) / w);
    const ctx = el.getContext('2d');
    if (bg) {
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, el.width, el.height);
    }
    ctx.fillStyle = ink;
    ctx.font = 'bold ' + el.height * 0.68 + 'px "PingFang SC",sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, 256, el.height * 0.54, 485);
    const map = new T.CanvasTexture(el);
    map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 4;
    const m = mesh(
      p,
      new T.PlaneGeometry(w, h),
      new T.MeshBasicMaterial({ map, transparent: !bg, depthWrite: !!bg }),
      x,
      y,
      z,
    );
    if (face === 'top') m.rotation.x = -Math.PI / 2;
    return m;
  }
  const shadow = mesh(
    scene,
    new T.PlaneGeometry(8000, 8000),
    new T.ShadowMaterial({ opacity: 0.12 }),
    0,
    -194,
    -160,
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.receiveShadow = true;
  block(fixed, black, 0, -138, -145, 1470, 95, 1020, 22);
  block(fixed, navy, 0, -93, -145, 1570, 122, 1110, 22);
  block(fixed, steel, 0, -26, -145, 1584, 36, 1122, 12);
  block(fixed, white, 0, -8, -145, 1584, 16, 1122, 7);
  block(fixed, teal, -523, -90, 411, 398, 48, 4, 2);
  print(fixed, 'B  /  SINGLE ARM   02', -523, -90, 414, 370, 44, '#ffffff', '#007878', 'front');
  for (let i = 0; i < 16; i++) box(fixed, black, 390 + i * 17, -90, 411, 8, 51, 3);
  for (const sx of [-1, 1])
    for (const sz of [-1, 1]) {
      cyl(fixed, black, 656 * sx, -181, -145 + sz * 436, 49, 26);
      cyl(fixed, steel, 751 * sx, 1, -145 + sz * 523, 10, 2);
      cyl(fixed, mid, 751 * sx, 2.3, -145 + sz * 523, 5, 0.7, 6);
    }
  // Central work envelope graduation marks are a scale aid, not an interlock.
  ring(fixed, steel, 0, 0.45, 0, 137, 2);
  ring(fixed, mid, 0, 0.5, 0, 98, 3);
  for (let i = 0; i < 48; i++) {
    const pivot = group(fixed);
    pivot.rotation.y = (i * Math.PI) / 24;
    box(pivot, mid, 0, 0.45, 123, 2, 0.6, i % 4 ? 6 : 14);
  }
  const pickMeshes = [],
    holders = {},
    marks = {};
  for (const side of ['I', 'O']) {
    const sign = side === 'I' ? -1 : 1;
    const drawer = (holders[side] = group(scene));
    marks[side] = [];
    const rest = drawerX(side, 0);
    block(fixed, navy, sign * 530, 1, 0, 344, 2, 658, 1);
    for (const z of [-295, 295]) {
      box(fixed, steel, sign * 530, 4, z, 340, 4, 15);
      box(fixed, black, sign * 530, 6, z, 340, 1, 4);
    }
    for (let i = 0; i < 9; i++) box(fixed, mid, sign * (437 + i * 23), 2.2, 0, 2, 0.5, 525);
    block(drawer, mid, 0, L.deckY - 3.5, 0, 138, 7, 644, 1);
    for (const [i, z] of L.slotZ.entries()) {
      const r = paint(ring(drawer, new T.MeshStandardMaterial(), 0, L.deckY, z, 53, 6));
      marks[side].push(r);
      paint(print(drawer, side + '0' + (i + 1), sign * 47, L.deckY, z + 44, 38, 21));
      if (side === 'I') {
        const spare = bottle(drawer, 'gl250', true, mat(0x7194aa));
        spare.g.position.set(0, 14, z);
        spare.level(63);
        const area = box(drawer, new T.MeshBasicMaterial({ visible: false }), 0, 86, z, 124, 158, 122);
        area.userData = { i: i + 1, bottle: spare.g };
        pickMeshes.push(area);
      }
    }
    box(drawer, teal, -sign * 69, L.deckY - 3.5, 0, 0.2, 5, 639);
    print(fixed, side === 'I' ? 'I   入库匣' : 'O   归还匣', rest, 0.75, 363, 176, 41);
    print(fixed, side === 'I' ? '01   PICK' : '05   RETURN', sign * 469, 0.75, 363, 125, 27, '#486378', null);
  }
  const target = {},
    codes = [];
  for (const id of bottleIds) {
    const m = (target[id] = bottle(scene, id, false, mat(0x069cd4, { roughness: 0.19, metalness: 0.04 })));
    const r = spec(id).diameter / 2;
    cyl(m.g, gold, 0, 39, 0, r + 0.3, 5);
    for (let f = 1; f <= 5; f++) {
      const code = print(m.g, 'Q0' + f, 0, 51, r + 1, 41, 18, '#252933', '#ffc654', 'front');
      codes.push({ code, f, id });
    }
  }
  // The carrier and bottle are independent replay bodies, not children of the arm.
  const cradle = group(scene);
  const sleeves = {};
  const nose = mat(0x698397);
  const translucent = mat(0x698397, { transparent: true, opacity: 0.13, depthWrite: false });
  const frontStops = [];
  for (const [name, x, y, z, w, h, d] of carrier.boxes) {
    const stop = name.startsWith('stop');
    const m = box(cradle, stop ? nose : name.startsWith('lip') ? teal : navy, x, y, z, w, h, d);
    m.name = name;
    if (stop && z > 0) frontStops.push(m);
  }
  const { thickness, height, bottom, span, radialGap } = carrier.sleeve;
  for (const id of bottleIds) {
    const liner = (sleeves[id] = group(cradle));
    const r = spec(id).diameter / 2 + radialGap + thickness / 2;
    for (const dir of [-1, 1]) {
      block(liner, steel, dir * r, bottom + height / 2, 0, thickness, height, span, 0.6);
      block(liner, steel, 0, bottom + height / 2, dir * r, span, height, thickness, 0.6);
    }
  }
  const active = ring(cradle, flat(gold), 0, 0.2, 0, 61, 4);
  const beds = {},
    lamps = {};
  for (const [name, [x, z]] of Object.entries({ A: L.A, B: L.B, C: L.C })) {
    const slide = name !== 'A' ? L.nestTravel : 0;
    block(fixed, mid, x, 2, z - slide / 2, L.trackSize[0], 4, L.trackSize[2] + slide, 2);
    for (const dir of [-1, 1]) box(fixed, steel, x + dir * 59, 5, z - slide / 2, 13, 3, 144 + slide);
    const g = (beds[name] = group(scene, x, 0, z));
    block(g, navy, 0, L.deckY - L.nestSize[1] / 2, 0, ...L.nestSize, 1);
    paint(ring(g, new T.MeshStandardMaterial({ color: teal }), 0, L.deckY, 0, 53, 5));
    lamps[name] = box(g, flat(mint), 0, 10.5, 69, 84, 4, 2);
    print(
      fixed,
      { A: 'A   核验', B: 'B   供液', C: 'C   仪器' }[name],
      x,
      0.65,
      z + 109,
      149,
      39,
      '#fff',
      '#126b72',
    );
  }
  for (const { name, center, size } of L.obstacles) {
    if (name === 'water') continue;
    const c =
      name === 'C.back' || name === 'A.reader' || name === 'B.tower' || name === 'B.plinth' ? navy : white;
    block(fixed, c, ...center, ...size, 7);
  }
  // Reader, storage module, visible fixed feed line and nozzle.
  block(fixed, steel, -242, 149, -454, 128, 67, 8);
  block(fixed, black, -242, 149, -449, 114, 53, 6);
  const scan = box(fixed, flat(mint), -242, 148, -445, 89, 4, 3);
  print(fixed, 'A', -242, 70, -455, 61, 48, '#d7ebf3', '#213548', 'front');
  block(fixed, navy, -500, 18, -554, 299, 36, 227, 9);
  block(fixed, white, -500, 117, -554, 296, 165, 222, 17);
  block(fixed, steel, -500, 201, -554, 294, 18, 220, 8);
  block(fixed, navy, -500, 112, -443, 243, 118, 8, 4);
  const gauge = box(fixed, flat(0x29b6d9), -500, 112, -438, 218, 98, 2);
  for (let j = 1; j < 5; j++) box(fixed, white, -403, 62 + 20 * j, -436, 27, 2, 2);
  print(fixed, 'H₂O    固定水源', -500, 211, -554, 232, 51);
  print(fixed, 'H₂O', -521, 115, -436, 112, 49, '#fff', null, 'front');
  const line = new T.CatmullRomCurve3(
    [
      [-414, 209, -625],
      [-414, 252, -625],
      [-355, 278, -666],
      [-130, 278, -666],
      [-85, 270, -666],
    ].map((p) => new T.Vector3(...p)),
  );
  mesh(fixed, new T.TubeGeometry(line, 32, 7, 10), teal, 0, 0, 0);
  cyl(fixed, navy, -414, 210, -625, 14, 8);
  block(fixed, teal, ...L.connector);
  const headY = L.obstacles.find((o) => o.name === 'B.head').center[1];
  box(fixed, navy, 0, headY, -512, 74, 49, 3);
  print(fixed, 'B', 0, headY, -510, 61, 43, '#d7ebf3', '#213548', 'front');
  const [nx, ny, nz, nr, nh] = L.nozzle;
  cyl(fixed, steel, nx, ny + nh / 2, nz, nr, nh);
  const obstruction = box(scene, 0xe05a2c, ...L.probe);
  const hit = cyl(scene, flat(0xf02210), 0, 0, 0, 4, 7);
  const stream = cyl(scene, flat(0x18b4ff), nx, ny, nz, 2.6, 1);
  block(fixed, navy, 242, 258, -476, 208, 39, 6, 3);
  print(fixed, 'C    INSTRUMENT', 220, 258, -472, 149, 26, '#ecf6ff', '#213548', 'front');
  const receipt = box(fixed, flat(mint), 322, 258, -472, 35, 11, 3);
  for (let i = 0; i < 9; i++) box(fixed, mid, 242, 285.6, -625 + i * 10, 131, 1, 4);
  const armPose = createArm(scene, config);
  const housing = ['mast', 'shoulder', 'elbow'].map((n) => scene.getObjectByName(n));
  // In the side view only the central strip is in front of the near plane.
  const measure = group(scene);
  // Project just the v1 tower onto the current B section. The dynamics and
  // dosing outlet remain v2. Keep this overlay out of normal service views.
  const oldTower = original.obstacles.find((o) => o.name === 'B.tower');
  const overlay = group(scene);
  const [, cy, cz] = oldTower.center,
    [, towerHeight, depth] = oldTower.size;
  const warn = flat(0xb32e20);
  const face = cz + depth / 2;
  const shade = new T.MeshBasicMaterial({
    color: 0xfa5638,
    opacity: 0.34,
    transparent: true,
    depthWrite: false,
  });
  box(overlay, shade, -93, cy, cz, 1, towerHeight, depth);
  for (const z of [cz - depth / 2, face]) box(overlay, warn, -94, cy, z, 1, towerHeight, 1.5);
  for (const y of [cy - towerHeight / 2, cy + towerHeight / 2]) box(overlay, warn, -94, y, cz, 1, 1.5, depth);
  box(overlay, warn, -94, 132, face - 56, 1, 1, 112);
  print(overlay, '旧塔轮廓', -98, 132, face - 128, 76, 19, '#fff', '#A33221', 'front').rotation.y =
    -Math.PI / 2;
  const pinpoint = mesh(overlay, new T.RingGeometry(8, 10, 48), warn, -101, 44, face);
  pinpoint.rotation.y = -Math.PI / 2;
  let showOld;
  const lineMat = flat(0xde7000);
  const tower = L.obstacles.find((o) => o.name === 'B.tower');
  const wallZ = tower.center[2] + tower.size[2] / 2;
  // A nominal section at full insertion. Live minima belong to the replay panel.
  const dimensions = {};
  for (const id of bottleIds) {
    const figure = (dimensions[id] = group(measure));
    const bottleZ = L.B[1] - L.nestTravel - spec(id).diameter / 2;
    const rimY = L.deckY + bottom + spec(id).height;
    function tag(text, y, z) {
      print(figure, '标称 ' + text + ' mm', -109, y, z, 78, 19, '#fff', '#994013', 'front').rotation.y =
        -Math.PI / 2;
    }
    for (const z of [wallZ, bottleZ]) box(figure, lineMat, -103, 74, z, 1, 27, 1.4);
    box(figure, lineMat, -103, 74, (wallZ + bottleZ) / 2, 1, 2, bottleZ - wallZ);
    box(figure, lineMat, -103, 74, wallZ - 5, 1, 1, 10);
    tag(bottleZ - wallZ, 74, wallZ - 48);
    for (const y of [rimY, ny]) box(figure, lineMat, -103, y, nz + 42, 1, 1.2, 84);
    box(figure, lineMat, -103, (rimY + ny) / 2, nz + 70, 1, ny - rimY, 2);
    box(figure, lineMat, -103, (rimY + ny) / 2, nz + 80, 1, 1, 20);
    tag(ny - rimY, (rimY + ny) / 2, nz + 127);
  }
  // Front-on inspection isolates the real replay parts. The front two stops
  // become translucent; the bearing faces on the lips and hooks remain opaque.
  const forces = group(scene);
  const badges = [-1, 1].map((side) => {
    const readout = print(forces, '', side * 69, -22, 0, 65, 15, '#fff', '#213548', 'front');
    const ctx = readout.material.map.image.getContext('2d');
    const { width, height } = ctx.canvas;
    const stroke = flat(teal);
    const guide = group(forces, side * 56, 0, 0);
    box(guide, stroke, 0, -4, 0, 1, 21, 1);
    mesh(guide, new T.ConeGeometry(2.4, 4.5, 12), stroke, 0, 8.5, 0);
    let last;
    return (force) => {
      const value = force.toFixed(2);
      if (value === last) return;
      last = value;
      const loaded = Number(value) > 0;
      guide.visible = loaded;
      ctx.fillStyle = loaded ? '#05615e' : '#41596b';
      ctx.fillRect(0, 0, width, height);
      ctx.fillStyle = '#fff';
      ctx.fillText((side < 0 ? '左钩  ' : '右钩  ') + value + ' N', width / 2, height * 0.54, width * 0.93);
      readout.material.map.needsUpdate = true;
    };
  });
  for (const part of [cradle, forces, scene.getObjectByName('wrist'), ...bottleIds.map((id) => target[id].g)])
    part.traverse((o) => o.layers.enable(1));
  for (const light of [hemisphere, sun, rim]) light.layers.enable(1);
  active.layers.set(0);
  scene.traverse((m) => {
    if (!m.isMesh || m === shadow || m.material.map || !m.material.visible) return;
    if (!m.material.transparent && !m.material.isMeshBasicMaterial) m.castShadow = m.receiveShadow = true;
  });
  const aim = new T.Vector3(),
    eye = new T.Vector3();
  let mode = 'overview',
    q,
    s,
    aspect = 1;
  function draw() {
    if (!s || !canvas.clientWidth) return;
    camera.near = mode === 'gap' ? 1880 : 10;
    camera.far = mode === 'gap' ? 2120 : 12000;
    overlay.visible = mode === 'gap' && !!showOld;
    pinpoint.visible = showOld?.mm < 0;
    measure.visible = mode === 'gap' && !showOld && Math.abs(s.B - L.nestTravel) < 0.5;
    const detail = mode === 'hook';
    camera.layers.set(detail ? 1 : 0);
    scene.getObjectByName('wrist').visible = mode !== 'gap';
    for (const stop of frontStops) {
      stop.material = detail ? translucent : nose;
      stop.castShadow = !detail;
    }
    forces.visible = detail;
    if (detail) {
      forces.position.copy(cradle.position);
      badges[0](s.hookL);
      badges[1](s.hookR);
    }
    for (const part of housing) part.visible = mode !== 'work';
    camera.updateProjectionMatrix();
    if (mode !== 'free') {
      let h;
      if (mode === 'gap') {
        aim.set(0, 156, -554);
        eye.set(-2000, 0, 0);
        h = Math.max(400, 410 / aspect);
      } else if (detail) {
        aim.copy(cradle.position);
        aim.y += 29;
        eye.set(260, -155, 2000);
        h = Math.max(142, 245 / aspect);
      } else if (mode === 'top') {
        aim.set(0, 0, -140);
        eye.set(0, 3000, 2);
        h = Math.max(1360, 1800 / aspect);
      } else if (mode === 'follow') {
        aim.set(s.x, s.bottom + 100, s.z);
        eye.set(700 * Math.tanh((s.x - 100) / 150), 620, 2060);
        h = Math.max(575, 740 / aspect);
      } else if (mode === 'work') {
        aim.set(0, 171, -449);
        eye.set(-115, 645, 2230);
        h = Math.max(560, 950 / aspect);
      } else {
        aim.set(0, 185, -130);
        eye.set(-960, 1850, 2820);
        h = Math.max(1480, 2010 / aspect);
      }
      camera.top = h / 2;
      camera.bottom = -h / 2;
      camera.left = (-h * aspect) / 2;
      camera.right = (h * aspect) / 2;
      camera.position.copy(aim).add(eye);
      camera.lookAt(aim);
      controls.target.copy(aim);
      camera.updateProjectionMatrix();
    }
    renderer.render(scene, camera);
  }
  controls.addEventListener('start', () => {
    if (mode !== 'gap' && mode !== 'hook') mode = 'free';
  });
  controls.addEventListener('change', () => {
    if (mode === 'free') draw();
  });
  let pointer;
  canvas.addEventListener('pointerdown', (e) => (pointer = [e.clientX, e.clientY]));
  canvas.addEventListener('pointerup', (e) => {
    if (
      mode === 'gap' ||
      mode === 'hook' ||
      !pointer ||
      Math.hypot(e.clientX - pointer[0], e.clientY - pointer[1]) > 4 ||
      e.button !== 0
    )
      return;
    const rect = canvas.getBoundingClientRect();
    const ray = new T.Raycaster();
    ray.setFromCamera(
      new T.Vector2(
        ((e.clientX - rect.x) * 2) / rect.width - 1,
        1 - ((e.clientY - rect.y) * 2) / rect.height,
      ),
      camera,
    );
    const result = ray.intersectObjects(pickMeshes, false)[0];
    if (result) onPick(result.object.userData.i);
  });
  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    aspect = w / h;
    renderer.setSize(w, h, false);
    camera.left = -camera.top * aspect;
    camera.right = camera.top * aspect;
    camera.updateProjectionMatrix();
    draw();
  }
  function select(plan) {
    q = plan;
    for (const {
      userData: { i, bottle },
    } of pickMeshes)
      bottle.visible = q.f !== i;
    for (const { code, f, id } of codes) code.visible = q.f === f && q.id === id;
    for (const id of bottleIds) {
      target[id].g.visible = q.id === id;
      sleeves[id].visible = q.id === id;
      dimensions[id].visible = q.id === id;
    }
    for (const [side, list] of Object.entries(marks))
      list.forEach((m, i) => m.material.color.setHex(i + 1 === (side === 'I' ? q.f : q.to) ? gold : steel));
  }
  function render(state) {
    s = state;
    armPose(s);
    holders.I.position.x = drawerX('I', s.src);
    holders.O.position.x = drawerX('O', s.dst);
    target[q.id].g.position.set(s.x, s.bottom, s.z);
    orient(target[q.id].g, s.qb);
    cradle.position.fromArray(s.carrier);
    orient(cradle, s.carrier, 3);
    target[q.id].level(liquidHeight(q.id, s.volume * 1000));
    active.material.color.setHex(s.stop ? 0xdc583e : gold);
    for (const [name, g] of Object.entries(beds)) {
      g.position.z = L[name][1] - (name === 'A' ? 0 : s[name]);
      lamps[name].material.color.setHex(s.holder === name ? gold : mint);
    }
    const fill = Math.max(0.1, (s.water / service.waterStart) * 98);
    gauge.scale.y = fill;
    gauge.position.y = 63 + fill / 2;
    scan.position.y = s.holder === 'A' ? 149 + 17 * Math.sin(s.t * 8) : 149;
    scan.material.color.setHex(s.holder === 'A' ? gold : mint);
    obstruction.visible = q.fault === 'blocked';
    hit.visible = obstruction.visible && !!s.stop;
    if (hit.visible) hit.position.fromArray(q.result.contacts[0].pos);
    stream.visible = !!s.flow;
    const rise = ny - s.bottom - spec(q.id).height;
    stream.position.y = ny - rise / 2;
    stream.scale.y = Math.max(0, rise);
    receipt.material.color.setHex(s.stop ? 0xd25128 : s.holder === 'C' ? gold : mint);
    draw();
  }
  resize();
  return {
    select,
    render,
    resize,
    mode(name, oldTowerSection = false) {
      showOld = oldTowerSection;
      mode = name;
      controls.enabled = name !== 'gap' && name !== 'hook';
      camera.zoom = 1;
      draw();
    },
  };
}

import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { models } from '../../../library/models/v1.js';
import {
  Y,
  xs,
  rack,
  tray,
  fork,
  pump,
  pad,
  spec,
  liquidHeight,
  ab,
  bc,
  A,
  B,
  C,
  bottles,
} from './engine.js';

export function createView(canvas, contactPlugin) {
  const R = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  R.localClippingEnabled = true;
  R.setPixelRatio(Math.min(devicePixelRatio, 1.7));
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(32, 1, 1, 15000);
  const controls = new OrbitControls(camera, canvas);
  controls.minDistance = 125;
  controls.maxDistance = 6800;
  controls.maxPolarAngle = Math.PI * 0.82;
  const { box, cyl, group, mesh, mat, beaker, pallet, bottle } = models(T);
  const frame = group(scene),
    { rear, front } = rack,
    top = Y(rack.levels) + rack.pitch;
  const navy = 0x23374b,
    ink = 0x172737,
    silver = 0x9aafbd,
    white = 0xecf2f4,
    teal = 0x067c80,
    orange = 0xed8333,
    blue = 0x536bb9;
  const colors = [teal, orange, blue];
  const lights = new T.HemisphereLight(0xf8fcff, 0xd4e1f5, 1.91);
  scene.add(lights);
  for (const [x, y, z, s] of [
    [-950, 2450, 1700, 2.15],
    [1450, 1100, -1250, 1.52],
  ]) {
    const l = new T.DirectionalLight(0xfffaf1, s);
    l.position.set(x, y, z);
    scene.add(l);
  }
  // Soft footprint under the three modules.
  const shadow = document.createElement('canvas');
  shadow.width = shadow.height = 192;
  const ctx = shadow.getContext('2d'),
    grad = ctx.createRadialGradient(96, 96, 0, 96, 96, 96);
  grad.addColorStop(0, '#25385466');
  grad.addColorStop(0.7, '#25385433');
  grad.addColorStop(1, '#25385400');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 192, 192);
  const floor = mesh(
    scene,
    new T.PlaneGeometry(3500, 1560),
    new T.MeshBasicMaterial({ map: new T.CanvasTexture(shadow), transparent: true, depthWrite: false }),
    0,
    -2,
    0,
  );
  floor.rotation.x = -Math.PI / 2;
  const grid = new T.GridHelper(4200, 28, 0x90a7bb, 0x90a7bb);
  grid.material.transparent = true;
  grid.material.opacity = 0.21;
  scene.add(grid);
  function label(p, text, x, y, z, w, h, bg = '#243949') {
    const c = document.createElement('canvas');
    c.width = Math.round((110 * w) / h);
    c.height = 110;
    const g = c.getContext('2d');
    g.fillStyle = bg;
    g.fillRect(0, 0, c.width, 110);
    g.fillStyle = '#fff';
    g.font = '600 66px "PingFang SC", sans-serif';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(text, c.width / 2, 59, c.width - 16);
    const map = new T.CanvasTexture(c);
    map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 4;
    return mesh(p, new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ map }), x, y, z);
  }
  const railGroups = [];
  const tags = [],
    cars = [],
    gates = [],
    overhead = [];
  const baseY = Y(1) - 93;
  for (let i = 0; i < 3; i++) {
    const bay = group(frame, xs[i], 0, 0),
      color = colors[i];
    box(bay, navy, 0, baseY / 2, -16, 632, baseY, 693);
    box(bay, silver, 0, baseY, -16, 632, 8, 693);
    box(bay, color, 0, 35, 331, 594, 9, 4);
    for (let sx of [-1, 1]) {
      for (let z of [-348, -20]) {
        box(bay, white, 300 * sx, top / 2, z, 28, top, 28);
        box(bay, silver, 300 * sx, top / 2, z + 15, 6, top, 2);
      }
      // Vertical guides sit behind the front transport corridor.
      const rail = contactPlugin?.moveRails ? group(scene, xs[i], 0, 0) : bay;
      if (rail !== bay) railGroups.push(rail);
      box(rail, navy, sx * 223, top / 2, 36, 29, top, 40);
      box(rail, silver, sx * 223, top / 2, 58, 10, top, 6);
      box(rail, color, sx * 223 + 9, top / 2, 58, 4, top, 3);
      box(rail, ink, 223 * sx, top - 13, 42, 46, 81, 60);
    }
    if (i !== 1) box(bay, navy, 0, top - 12, 0, 623, 42, 132);
    else overhead.push(box(scene, navy, 0, top - 12, 0, 623, 42, 132));
    if (i !== 1) box(bay, white, 0, top - 10, -192, 632, 36, 338);
    else for (let side of [-1, 1]) box(bay, white, side * 302, top - 10, -192, 27, 36, 338);
    if (i !== 1) box(bay, color, 0, top + 10, 69, 603, 6, 5);
    else overhead.push(box(scene, color, 0, top + 10, 69, 603, 6, 5));
    tags.push(
      label(
        scene,
        ['A   /   核验', 'B   /   取液', 'C   /   复核'][i],
        xs[i],
        top - 14,
        68,
        257,
        54,
        ['#086c72', '#b55018', '#445894'][i],
      ),
    );
    if (i === 1) overhead.push(tags.at(-1));
    for (let f = 1; f <= rack.levels; f++) {
      const y = Y(f),
        deck = group(bay, 0, y, rear);
      box(deck, i === 1 && f === B ? navy : white, 0, -12, 0, 582, 24, 316);
      box(deck, navy, 0, -18, 154, 580, 16, 12);
      box(deck, silver, 0, 99, -149, 576, 198, 9);
      box(deck, 0xd2dfe5, 0, 98, -143, 548, 170, 6);
      for (let side of [-1, 1]) box(deck, navy, side * 90, 4, 0, 8, 8, 151);
      if (i === 0) tags.push(label(scene, f + 'F', -1012, y + 65, 28, 87, 49));
      if ((i === 0 && f === A) || (i === 2 && f === C)) {
        for (let sx of [-1, 1]) {
          box(deck, navy, sx * 121, 115, 0, 27, 230, 70);
          box(deck, color, sx * 121, 119, 36, 17, 197, 3);
          box(deck, ink, sx * 103, 128, 0, 12, 32, 33);
          cyl(deck, 0x72ffe4, sx * 121, 236, 0, 9, 13);
        }
        box(deck, white, 0, 245, 0, 272, 18, 75);
        const laser = box(
          scene,
          new T.MeshBasicMaterial({ color: 0x16e7ab, transparent: true, opacity: 0.34 }),
          xs[i],
          y,
          rear,
          205,
          3,
          130,
        );
        gates.push(laser);
        tags.push(label(scene, i === 0 ? 'A  /  IN' : 'C  /  OUT', xs[i] - 208, y + 47, rear + 135, 128, 40));
      } else if (i === 1 && f === B) {
        for (let sx of [-1, 1]) box(deck, silver, sx * 274, 8, 0, 8, 16, 286);
      } else {
        // Spare stock outside the central pickup lane.
        for (let side of [-1, 1]) {
          box(deck, navy, side * 191, 4, 0, 155, 8, 219);
          for (let row = 0; row < 2; row++) {
            const model = bottle(
              deck,
              bottles[(i + f + row + side + 1) % 3],
              true,
              side === 1 ? 0x86b7c4 : 0xcca271,
            );
            model.g.position.set(side * 191, 8, row * 105 - 51);
          }
        }
      }
    }
    const car = group(scene, xs[i], 0, front);
    box(car, navy, 0, -40, -32, 446, 31, 100);
    for (const sx of [-1, 1]) {
      box(car, color, 211 * sx, -34, -88, 34, 57, 26);
      box(car, white, 124 * sx, -44, 0, 36, 44, 200);
      cyl(car, ink, 124 * sx, -19, 63, 10, 10);
    }
    box(car, color, 0, -47, 97, 312, 45, 20);
    label(car, 'L0' + (i + 1), 0, -46, 108, 110, 36);
    const hub = cyl(car, silver, 0, -18, 0, 83, 18);
    const extension = group(car);
    const slides = [];
    for (let j = 0; j < 4; j++) {
      const pair = group(extension);
      for (let side of [-1, 1])
        box(
          pair,
          j === 3 ? orange : navy,
          (side * fork.spacing) / 2,
          -fork.thickness / 2 - (3 - j) * 0.45,
          0,
          fork.width,
          fork.thickness,
          fork.length,
        );
      slides.push(pair);
    }
    cars.push({ car, extension, slides, hub });
  }
  for (let [i, f] of [
    [0, ab],
    [1, bc],
  ]) {
    const h = group(frame, (xs[i] + xs[i + 1]) / 2, Y(f), front);
    const w = spec('bridge').width;
    box(h, navy, 0, -18, -96, 30, 36, 206);
    box(h, white, 0, -11, 0, w, 22, w);
    box(h, teal, 0, -13, w / 2, 180, 27, 5);
    tags.push(
      label(
        scene,
        i ? 'H23' : 'H12',
        (xs[i] + xs[i + 1]) / 2,
        Y(f) - 19,
        front + w / 2 + 4,
        116,
        38,
        '#065c65',
      ),
    );
  }
  // Fixed metering gantry at B. It straddles the drip tray and leaves a clear approach.
  const stand = group(scene, 0, pad, rear);
  for (let x of [-252, 250]) {
    box(stand, navy, x, 195, -105, 24, 426, 38);
    box(stand, silver, x, 183, -82, 12, 394, 8);
  }
  box(stand, navy, 0, 398, -98, 554, 49, 52);
  box(stand, silver, 0, 395, -69, 535, 17, 8);
  const head = group(scene, 0, pad, rear);
  box(head, orange, 0, 397, -44, 55, 57, 106);
  box(head, ink, 0, 349, 0, 44, 163, 35);
  const piston = cyl(head, silver, 0, 300, 0, 9, 1);
  const needle = group(head);
  box(needle, white, 0, pump.tipLength + 27, 0, 36, 61, 34);
  box(needle, teal, 0, pump.tipLength + 27, 17, 19, 32, 2);
  cyl(needle, navy, 0, pump.tipLength - 6, 0, 10, 18);
  cyl(needle, silver, 0, pump.tipLength / 2, 0, 4, pump.tipLength - 17);
  mesh(needle, new T.CylinderGeometry(4, 1, 12, 18), silver, 0, 6, 0);
  const load = cyl(needle, 0x0b80c8, 0, 47, 0, 4.3, 1);
  const cup = beaker(stand);
  cup.g.position.x = pump.offset;
  cyl(stand, silver, pump.offset, -9, 0, 34, 18);
  const stream = cyl(stand, 0x199fd7, pump.offset, 28, 0, 1.2, 52);
  const obstacle = box(
    scene,
    0xc3371e,
    xs[0] + fork.jamStop + tray.width / 2 + 6,
    Y(ab) + 37,
    front,
    12,
    49,
    120,
  );
  const moving = pallet(scene);
  const variants = Object.fromEntries(bottles.map((id) => [id, bottle(moving, id)]));
  const clip = new T.Plane(new T.Vector3(0, -1, 0), pad);
  for (const b of Object.values(variants)) {
    b.liquid.material = b.liquid.material.clone();
    b.liquid.material.clippingPlanes = [clip];
    b.liquid.material.side = T.DoubleSide;
  }
  const spill = cyl(stand, mat(0x21a5da, { transparent: true, opacity: 0.82 }), -153, -16, 0, 1, 2);
  const alarm = box(stand, 0xe24833, 0, -26, 162, 555, 10, 6);
  // Merge fixed cabinet solids by material. Moving parts remain separate.
  frame.updateMatrixWorld(true);
  const batches = new Map();
  frame.traverse((m) => {
    if (!m.isMesh) return;
    if (!batches.has(m.material)) batches.set(m.material, []);
    batches
      .get(m.material)
      .push((m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone()).applyMatrix4(m.matrixWorld));
  });
  for (const [material, geos] of batches) {
    mesh(scene, mergeGeometries(geos), material);
    geos.forEach((g) => g.dispose());
  }
  scene.remove(frame);
  // Optional contact replay supplies solved rigid poses. v1 still uses its nominal trajectory.
  const inspect = contactPlugin?.({ scene, cars, railGroups, moving, variants, clip, obstacle });
  let mode = 'overview',
    focus = new T.Vector3(),
    offset = new T.Vector3();
  function resize() {
    const { clientWidth: w, clientHeight: h } = canvas;
    R.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  function cameraView(state, snap = false) {
    if (mode === 'free') return;
    const k = Math.max(1, 1.16 / camera.aspect);
    let { x, y, z, phase } = state;
    if (inspect?.camera(mode, state, focus, offset)) {
      offset.multiplyScalar(k);
    } else if (mode === 'overview') {
      focus.set(0, 838, -24);
      offset.set(1220, 1035, 3650).multiplyScalar(k * 0.985);
    } else if (
      mode === 'pump' ||
      (mode === 'follow' && (phase === 4 || (phase === 3 && z < 0 && y >= Y(B))))
    ) {
      focus.set(state.angle ? -52 : 55, pad + 102, rear);
      offset.set(12, 109, 635).multiplyScalar(k);
    } else if (
      mode === 'bridge' ||
      (mode === 'follow' && (phase === 2 || phase === 5) && Math.abs(y - Y(phase === 5 ? bc : ab)) < 90)
    ) {
      const late = phase >= 5;
      focus.set(((late ? 1 : -1) * rack.width) / 2, Y(late ? bc : ab) + 69, front);
      offset.set(113, 339, 1380).multiplyScalar(k);
    } else {
      focus.set(x, y + 85, z);
      offset.set(228, 171, 774).multiplyScalar(k);
    }
    const dest = offset.add(focus);
    controls.target.lerp(focus, snap ? 1 : 0.14);
    camera.position.lerp(dest, snap ? 1 : 0.14);
    controls.update();
  }
  function render(state, id, snap = false) {
    const s = state;
    cars.forEach(({ car, extension, slides }, i) => {
      car.position.y = s['y' + i];
      const dx = s['x' + i],
        dz = s['z' + i];
      extension.rotation.y = s['turn' + i];
      slides.forEach((pair, j) => (pair.position.z = ((dx || dz) * j) / 3));
    });
    gates.forEach((g, i) => {
      g.visible = s.scan > 0 && s.phase === (i ? 6 : 1);
      g.position.y = s.y + 26 + 180 * s.scan;
    });
    obstacle.visible = s.obstacle > 0;
    obstacle.scale.y = 49 * s.obstacle;
    moving.position.set(s.x, s.y, s.z);
    for (const [key, b] of Object.entries(variants)) b.g.visible = key === id;
    const b = variants[id],
      r = spec(id).diameter / 2;
    b.g.rotation.z = s.angle;
    b.g.position.set(r * (Math.cos(s.angle) - 1), tray.height + r * Math.sin(s.angle), 0);
    const height = liquidHeight(id, s.source),
      tipOver = Math.sin(s.angle);
    b.level(height + (spec(id).height * 0.62 - height) * tipOver);
    clip.constant = s.y + tray.height + height * (1 - tipOver) + r * 0.55 * tipOver;
    const topOfNeedle = s.tip + pump.tipLength + 55;
    piston.scale.y = Math.max(1, 362 - topOfNeedle);
    piston.position.y = topOfNeedle + piston.scale.y / 2;
    head.position.x = s.head;
    needle.position.y = s.tip;
    load.visible = s.tool > 0;
    load.scale.y = (80 * s.tool) / 1000;
    load.position.y = 14 + load.scale.y / 2;
    spill.visible = alarm.visible = s.spill > 0;
    const fraction = Math.sqrt(s.spill / (spec(id).capacityML * 600));
    spill.scale.set(117 * fraction, 2, 101 * fraction);
    cup.level(s.dest);
    stream.visible = s.stream > 0.001;
    inspect?.update(state, id);
    cameraView(state, snap);
    overhead.forEach(
      (m, i) =>
        (m.visible =
          (i !== 2 || tags[0].visible) &&
          !(camera.position.y > Y(B) && camera.position.z < 950 && Math.abs(camera.position.x) < 470)),
    );
    R.render(scene, camera);
  }
  resize();
  return {
    render,
    resize,
    controls,
    get mode() {
      return mode;
    },
    set mode(value) {
      mode = value;
    },
    labels(value) {
      tags.forEach((m) => (m.visible = value));
    },
  };
}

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
  sourceLevel,
  area,
  tubeHeight,
  liquidTop,
  rim,
  smooth,
} from './engine.js';

export function model(canvas) {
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
  controls.maxDistance = 2000;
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
  for (let i = -150; i <= 150; i += 25) {
    box(scene, i, 0.14, 0, 0.18, 0.1, 310, alloy);
    box(scene, 0, 0.14, i, 310, 0.1, 0.18, alloy);
  }
  for (let x of [-168, 168]) for (let z of [-158, -75, 0, 75, 158]) bolt(scene, x, 0.25, z, 2.6);
  sign(scene, -75, -14, 214.1, 109, 12, 'LABBENCH   /   T03', '#eefafa', null);
  for (let i = 0; i < 3; i++) box(scene, 160 + i * 12, -14, 214, 7, 3, 2, i ? grey : lightTeal);
  const bridge = group(scene),
    slide = group(bridge),
    tool = group(slide);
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
  box(slide, 0, 321, -39, 37, 244, 14, alloy, 2);
  box(slide, 0, 321, -31, 18, 236, 3, grey, 1);
  box(slide, 0, 308, -19, 45, 190, 23, white, 3);
  box(slide, 0, 426, -30, 45, 32, 37, dark, 3);
  // Reference folded housing, outer size 45 x 118 x 337. Rear drive behind quill.
  box(slide, 0, 354, 3, 45, 222, 53, white, 4);
  box(slide, 0, 360, 5, 45, 210, 4, teal);
  box(slide, 0, 476, -28, 45, 30, 118, white, 3);
  box(slide, 0, 202, -23, 45, 96, 22, white, 2);
  box(slide, 0, 451, 30, 42, 16, 2, teal, 1);
  sign(slide, 0, 395, 30, 36, 9, 'Z / 01', '#243842', null);
  for (let y = 267; y <= 302; y += 5) box(slide, 0, y, 29.6, 25, 2, 1, grey, 0.35);
  box(slide, 0, 367, 30, 6, 27, 2, teal, 1);
  box(slide, 0, 360, 31, 3, 9, 1, lightTeal);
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
  const pip = group(tool),
    sampleHead = group(tool);
  cyl(tool, 0, 151, 0, 6.5, 150, alloy);
  cyl(tool, 0, 86, 0, 10, 22, white);
  ring(tool, 81, 10, 0.85, teal);
  cyl(tool, 0, 73, 0, 6, 8, grey);
  cyl(pip, 0, 35, 0, 0.58, 70, pp, 4.15, true);
  ring(pip, 68, 4, 0.58, teal);
  cyl(pip, 0, 67, 0, 4.25, 5, lip);
  const aspirate = cyl(pip, 0, 0, 0, 0.45, 1, fluid, 3.82);
  cyl(sampleHead, 0, 40, 0, 6.25, 66, silver);
  cyl(sampleHead, 0, 3.5, 0, 2.6, 7, alloy, 6.25);
  for (let y of [10, 13, 64, 67]) ring(sampleHead, y, 6.24, 0.32, dark);
  const rotor = group(sampleHead);
  for (let j = 0; j < 3; j++) {
    let arrow = group(rotor);
    arrow.rotation.y = j * 2.094;
    box(arrow, 0, 26, 6.22, 1.75, 16, 0.3, teal);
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
    pip.visible = !powder;
    sampleHead.visible = powder;
    ep.visible = c.tube;
    cup.visible = !c.tube;
    fluid.color.set(color);
    fluid.roughness = powder ? 0.91 : 0.16;
    rotor.rotation.y = (s.load / c.rho) * 0.18;
    fill(srcFill, s.src / c.rho);
    fill(wasteFill, s.waste / c.rho);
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
    const hTip = 70 * Math.cbrt(Math.min(1, s.load / c.rho / 1000));
    frustum(aspirate, hTip, 0, 0.44, 0.44 + hTip * 0.048);
    const flowing = ['discard', 'dose'].includes(e.kind) && u > 0 && u < 1;
    const outlet =
      e.kind === 'discard'
        ? base + 2 + s.waste / c.rho / area
        : powder
          ? PAN + 2 + hPile
          : liquidTop(c, s.cup);
    const dist = Math.max(0.1, z - outlet);
    jet.visible = flowing && !powder;
    particles.visible = flowing && powder;
    if (jet.visible) {
      const thick =
        Math.min(1.6, 0.44 + Math.sqrt(Math.abs(e.a.load - e.b.load)) * 0.035) *
        Math.sin(Math.PI * u) ** 0.4;
      jet.scale.set(thick, dist, thick);
      jet.position.y = -dist / 2;
    }
    if (particles.visible) {
      particles.count = Math.min(110, Math.ceil(Math.abs(e.a.load - e.b.load) * 0.7 + 4));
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
      const focus = point([150, 140], 147),
        off = new T.Vector3(285, 260, 755);
      // Deterministic camera paths are identical for playback and timeline seeks.
      const macro = point(DST, c.tube ? 102 : 110),
        src = point(S, 95);
      const close = new T.Vector3(42, 50, c.tube ? 145 : 214);
      const srcOff = new T.Vector3(98, 100, 232);
      if (view === 'full') {
        focus.set(0, 196, 0);
        off.set(395, 312, 1310);
      } else if (view === 'source') {
        focus.copy(src);
        off.copy(srcOff);
      } else if (view === 'dest') {
        focus.copy(macro);
        off.copy(close);
      } else if (view === 'auto') {
        const center = point([145, 145], 115),
          wide = new T.Vector3(178, 228, 680);
        const opening = smooth(Math.max(0, Math.min(1, (s.t - 0.55) / 1.2)));
        focus.set(0, 196, 0).lerp(center, opening);
        off.set(395, 312, 1310).lerp(wide, opening);
        if (e.stage <= 2) {
          const enter = plan.events.find((a) => a.kind === 'sample' && a.b.t >= s.t);
          const past = plan.events.filter((a) => a.kind === 'sample' && a.b.t < s.t).at(-1);
          const f = (a) =>
            a
              ? Math.min(
                  smooth(Math.max(0, Math.min(1, (s.t - a.a.t + 1.15) / 1.15))),
                  smooth(Math.max(0, Math.min(1, (a.b.t + 0.85 - s.t) / 0.85))),
                )
              : 0;
          const v = Math.max(f(enter), f(past));
          focus.lerp(src, v);
          off.lerp(srcOff, v);
        }
        const d = plan.events.filter((a) => a.kind === 'dose' || a.kind === 'return');
        let v = 0;
        for (let a of d) {
          const b = plan.events[plan.events.indexOf(a) + 1].b.t;
          const weight = (t) => smooth(Math.max(0, Math.min(1, t)));
          v = Math.max(v, Math.min(weight((s.t - a.a.t + 1.15) / 1.15), weight((b + 1 - s.t) / 1)));
        }
        if (e.stage === 6 || s.t > plan.end - 1.8)
          v = Math.max(v, smooth(Math.min(1, (s.t - plan.end + 1.8) / 1.1)));
        focus.lerp(macro, v);
        off.lerp(close, v);
      }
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

// Concept SCARA. All lengths in mm, Y up. The positive planar angle turns +X toward +Z.
// Same rigid links as v1. Absolute wrist yaw and both jaw offsets are replayed independently.
import * as T from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export function createArm(parent, { arm: { L1, L2 }, carrier }) {
  const tau = 2 * Math.PI;
  const finish = (color, roughness = 0.43, metalness = 0.18) =>
    new T.MeshStandardMaterial({ color, roughness, metalness });
  const ceramic = finish(0xe9edef, 0.32);
  const navy = finish(0x20374b);
  const rubber = finish(0x122130, 0.75, 0.03);
  const steel = finish(0xa6baca, 0.29, 0.54);
  const chrome = finish(0xdce8ef, 0.22, 0.62);
  const teal = finish(0x00848b, 0.38);
  const orange = finish(0xde752e, 0.4);
  const light = finish(0x6fede1);
  light.emissive.setHex(0x14705f);
  const root = new T.Group();
  root.name = 'SCARA';
  parent.add(root);

  // Bake the rigid subassemblies once so bolts and ribs do not add draw calls.
  const batches = new Map();
  function rigid(name, y = 0) {
    const part = new T.Group();
    part.name = name;
    part.position.y = y;
    root.add(part);
    batches.set(part, new Map());
    return part;
  }
  function add(part, mat, shape, x, y, z) {
    const pieces = batches.get(part);
    if (!pieces.has(mat)) pieces.set(mat, []);
    const geometry = shape.index ? shape.toNonIndexed() : shape;
    pieces.get(mat).push(geometry.translate(x, y, z));
  }
  function box(part, mat, x, y, z, w, h, d, bevel = 0) {
    const geom = bevel ? new RoundedBoxGeometry(w, h, d, 1, bevel) : new T.BoxGeometry(w, h, d);
    add(part, mat, geom, x, y, z);
  }
  function drum(part, mat, x, y, z, r, h, segments = 40) {
    add(part, mat, new T.CylinderGeometry(r, r, h, segments), x, y, z);
  }
  function bolts(part, x, y, r, count, size) {
    for (let i = 0; i < count; i++) {
      const angle = ((i + 0.5) * tau) / count;
      const bx = x + r * Math.cos(angle),
        bz = r * Math.sin(angle);
      drum(part, steel, bx, y + 0.8, bz, size, 1.6, 10);
      drum(part, rubber, bx, y + 1.65, bz, size * 0.52, 0.2, 6);
    }
  }
  function boom(part, length, mat, bottom, height, r1, r2, bevel) {
    // A tapered capsule. Extrusion runs in +Z, then the mesh is rotated to +Y.
    const profile = new T.Shape();
    const u = r1 - bevel,
      v = r2 - bevel;
    profile.moveTo(0, -u);
    profile.lineTo(length, -v);
    profile.absarc(length, 0, v, -Math.PI / 2, Math.PI / 2, false);
    profile.lineTo(0, u);
    profile.absarc(0, 0, u, Math.PI / 2, (3 * Math.PI) / 2, false);
    profile.closePath();
    const geometry = new T.ExtrudeGeometry(profile, {
      depth: height - 2 * bevel,
      bevelEnabled: !!bevel,
      bevelSize: bevel,
      bevelThickness: bevel,
      bevelSegments: 2,
      curveSegments: 12,
    });
    add(part, mat, geometry.rotateX(-Math.PI / 2), 0, bottom + bevel, 0);
  }

  const mast = rigid('mast');
  drum(mast, navy, 0, 7, 0, 89, 14);
  drum(mast, steel, 0, 16, 0, 86, 4);
  bolts(mast, 0, 18, 78, 8, 4.4);
  drum(mast, navy, 0, 42, 0, 71, 48);
  drum(mast, teal, 0, 68, 0, 71, 4);
  drum(mast, ceramic, 0, 247, 0, 67, 354);
  drum(mast, navy, 0, 440, 0, 72, 32);
  drum(mast, teal, 0, 456, 0, 70, 6);
  drum(mast, steel, 0, 462, 0, 61, 6);
  drum(mast, rubber, 0, 466, 0, 58, 2);
  // Slim service strip on the front of the pedestal.
  box(mast, navy, 0, 247, 65, 30, 344, 6, 2);
  box(mast, light, 0, 384, 68, 11, 28, 2, 1);
  for (let i = 0; i < 6; i++) box(mast, steel, 0, 100 + i * 7, 68, 18, 2, 1);
  box(mast, steel, 0, 247, -65, 30, 344, 7, 2);
  box(mast, rubber, 0, 247, -68, 14, 342, 4);

  const shoulder = rigid('shoulder', 495);
  boom(shoulder, L1, navy, -28, 11, 64, 49, 3);
  boom(shoulder, L1, ceramic, -17, 45, 65, 50, 6);
  drum(shoulder, steel, 0, 29, 0, 49, 2);
  drum(shoulder, navy, 0, 32, 0, 39, 4);
  drum(shoulder, teal, 0, 34.5, 0, 29, 1);
  bolts(shoulder, 0, 30, 44, 6, 3);
  drum(shoulder, rubber, L1, 30, 0, 44, 4);
  drum(shoulder, steel, L1, 36, 0, 42, 8);
  drum(shoulder, teal, L1, 42, 0, 43, 4);

  const elbow = rigid('elbow', 565);
  boom(elbow, L2, navy, -26, 11, 51, 42, 3);
  boom(elbow, L2, ceramic, -15, 41, 52, 43, 6);
  drum(elbow, navy, 0, 41, 0, 44, 30);
  drum(elbow, teal, 0, 58, 0, 44, 4);
  drum(elbow, ceramic, 0, 65, 0, 42, 10);
  drum(elbow, steel, 0, 71, 0, 28, 2);
  bolts(elbow, 0, 70, 35, 6, 3);
  // Fixed curved conduit, anchored to the two housings on this link.
  const path = new T.CatmullRomCurve3(
    [
      [37, 47, 0],
      [62, 54, 0],
      [95, 80, 0],
      [L2 - 104, 78, 0],
      [L2 - 63, 49, 0],
      [L2 - 32, 43, 0],
    ].map((v) => new T.Vector3(...v)),
  );
  add(elbow, rubber, new T.TubeGeometry(path, 32, 6, 10, false), 0, 0, 0);
  box(elbow, steel, 43, 46, 0, 11, 16, 17, 3);
  box(elbow, steel, L2 - 39, 43, 0, 11, 16, 17, 3);
  for (let k = 0; k < 7; k++) {
    box(elbow, navy, 76 + k * 8, 26, 19, 4, 1, 20, 0.4);
  }
  drum(elbow, steel, L2, -42, 0, 33, 10);
  drum(elbow, navy, L2, -31.5, 0, 39, 11);
  drum(elbow, navy, L2, 39, 0, 39, 26);
  drum(elbow, teal, L2, 54.5, 0, 36, 5);
  bolts(elbow, L2, 52, 37, 6, 2.3);

  const wrist = rigid('wrist');
  const [px, py, pz, pw, ph, pd] = carrier.palm;
  const top = py + ph / 2,
    bottom = py - ph / 2;
  drum(wrist, chrome, 0, (top + 6 + 560) / 2, 0, 16, 560 - (top + 6));
  box(wrist, steel, 0, (top + 6 + 560) / 2, 15.7, 4, 558 - (top + 6), 1);
  drum(wrist, navy, 0, 562.5, 0, 18, 5);
  drum(wrist, steel, 0, top + 3, 0, 21, 6);
  box(wrist, navy, px, py - 6, pz, pw, ph - 12, pd, 3);
  box(wrist, ceramic, px, top - 6, pz, pw - 1, 12, pd - 1, 3);
  box(wrist, steel, px, bottom + 1, pz, pw - 9, 2, pd - 6, 1);
  box(wrist, light, px, py - 7, pz + pd / 2, 25, 3, 0.4);
  for (const side of [-1, 1]) {
    for (let i = 0; i < 5; i++) box(wrist, steel, px + side * (44 + 5 * i), py - 7, pz + pd / 2, 1.6, 9, 0.4);
    for (const direction of [-1, 1])
      drum(wrist, navy, px + side * (pw / 2 - 10), top, pz + direction * (pd / 2 - 10), 3, 0.35, 8);
  }

  const gold = finish(0xffaf20, 0.34);
  // Use the same unrounded load faces as the contact model. Local jaw origins
  // are the inner stem faces. The toes therefore extend towards the bottle.
  const fingers = [-1, 1].map((side) => {
    const jaw = rigid(side < 0 ? 'jaw-left' : 'jaw-right');
    wrist.add(jaw);
    for (const [name, x, y, z, w, h, d] of carrier.fingers) {
      if (name === 'stem') {
        box(jaw, orange, side * x, y, z, w, h, d, 0.4);
        // Flush index marks along the exposed front rail, well above the toe.
        for (const dy of [-33, 7, 47, 82]) {
          box(jaw, navy, side * x, y + dy, z + d / 2, w * 0.65, 2, 0.15);
        }
        box(jaw, navy, side * x, y + h / 2 - 7, z, w + 0.01, 14, d + 0.01, 0.35);
      } else {
        box(jaw, gold, side * x, y, z, w, h, d);
      }
    }
    return jaw;
  });

  for (const [part, materials] of batches) {
    for (const [surface, pieces] of materials) {
      const mesh = new T.Mesh(mergeGeometries(pieces), surface);
      mesh.castShadow = mesh.receiveShadow = true;
      part.add(mesh);
    }
  }
  batches.clear();

  return function update({ a, b, y, wrist: yaw, left, right }) {
    const ex = L1 * Math.cos(a),
      ez = L1 * Math.sin(a);
    const x = ex + L2 * Math.cos(b),
      z = ez + L2 * Math.sin(b);
    shoulder.rotation.y = -a;
    elbow.position.set(ex, 565, ez);
    elbow.rotation.y = -b;
    wrist.position.set(x, y, z);
    wrist.rotation.y = -yaw;
    fingers[0].position.x = -left;
    fingers[1].position.x = right;
  };
}

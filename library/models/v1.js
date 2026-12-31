// Simplified visual models. Geometry in mm, local +Y up, origin on the support plane.
// The caller supplies its Three.js instance so different viewers need no shared renderer.
import parts from '../parts/v1.json' with { type: 'json' };
export function models(T) {
  const cache = new Map(),
    cube = new T.BoxGeometry(),
    round = new T.CylinderGeometry(1, 1, 1, 40);
  const mat = (c, extra = {}) =>
    new T.MeshStandardMaterial({ color: c, roughness: 0.43, metalness: 0.14, ...extra });
  function add(parent, object, x = 0, y = 0, z = 0) {
    parent.add(object);
    object.position.set(x, y, z);
    return object;
  }
  const group = (parent, ...xyz) => add(parent, new T.Group(), ...xyz);
  function mesh(p, geometry, c, ...xyz) {
    if (!c.isMaterial && !cache.has(c)) cache.set(c, mat(c));
    return add(p, new T.Mesh(geometry, c.isMaterial ? c : cache.get(c)), ...xyz);
  }
  function box(p, c, x, y, z, w, h, d) {
    const m = mesh(p, cube, c, x, y, z);
    m.scale.set(w, h, d);
    return m;
  }
  function cyl(p, c, x, y, z, r, h) {
    const m = mesh(p, round, c, x, y, z);
    m.scale.set(r, h, r);
    return m;
  }
  const glass = mat(0xbceafa, {
    transparent: true,
    opacity: 0.23,
    depthWrite: false,
    roughness: 0.14,
    side: T.DoubleSide,
  });
  const water = mat(0x17a6dc, { transparent: true, opacity: 0.8, depthWrite: false, roughness: 0.25 });
  const dark = 0x24394b,
    white = 0xe2edf1;
  function bottle(p, id, capped = false, tint = water) {
    const g = group(p),
      { diameter, height: h } = parts[id].spec,
      r = diameter / 2;
    const shell = new T.LatheGeometry(
      [
        [0, 0],
        [r - 4, 0],
        [r, 4],
        [r, h * 0.64],
        [r - 2, h * 0.69],
        [22, h - 25],
        [21, h - 22],
        [21, h],
        [17, h],
        [17, h - 23],
        [r - 3, h * 0.63],
        [r - 3, 4],
        [0, 4],
      ].map(([x, y]) => new T.Vector2(x, y)),
      40,
    );
    mesh(g, shell, glass);
    const { wall, bottom } = parts[id].spec.estimate;
    const liquid = cyl(g, tint, 0, bottom, 0, r - wall, 1);
    function level(height) {
      liquid.visible = height > bottom;
      liquid.scale.y = Math.max(0.01, height - bottom);
      liquid.position.y = (bottom + height) / 2;
    }
    level(h * 0.43);
    for (let k = 0; k < 3; k++) cyl(g, glass, 0, h - 4 - 5 * k, 0, 22.5, 2);
    const lip = mesh(g, new T.TorusGeometry(20, 1.7, 7, 40), 0x92b5c2, 0, h, 0);
    lip.rotation.x = Math.PI / 2;
    if (capped) {
      cyl(g, 0x2269a7, 0, h - 6, 0, 25, 20);
      cyl(g, 0x183d72, 0, h - 14, 0, 26, 3);
    }
    for (let k = 1; k < 6; k++) box(g, white, r * 0.26, k * h * 0.1, r * 0.975, k % 2 === 1 ? 10 : 6, 1, 0.9);
    return { g, liquid, level };
  }
  function pallet(p) {
    const g = group(p),
      { width: w, depth: d, height: h, foot: f } = parts.tray.spec;
    box(g, 0xf4ae38, 0, (h + f) / 2, 0, w, h - f, d);
    for (let sx of [-1, 1])
      for (let sz of [-1, 1]) box(g, dark, sx * (w / 2 - 9), f / 2, sz * (d / 2 - 9), 16, f, 16);
    box(g, dark, 0, h - 3, d / 2 + 0.4, 44, 5, 1);
    for (let i = 0; i < 11; i++) box(g, white, i * 3 - 15, h - 3, d / 2 + 1, i % 3 ? 1 : 2, 4, 1);
    return g;
  }
  function beaker(p) {
    const g = group(p),
      { diameter, height, estimate } = parts.beaker50.spec,
      r = diameter / 2;
    cyl(g, glass, 0, height / 2, 0, r, height);
    const ring = mesh(g, new T.TorusGeometry(r, 1, 7, 36), white, 0, height, 0);
    ring.rotation.x = Math.PI / 2;
    const liquid = cyl(g, 0x078ace, 0, 2, 0, estimate.innerDiameter / 2, 1);
    return {
      g,
      level(uL) {
        const h = uL / (Math.PI * (estimate.innerDiameter / 2) ** 2);
        liquid.visible = uL > 0;
        liquid.scale.y = Math.max(0.01, h);
        liquid.position.y = 2 + h / 2;
      },
    };
  }
  return { group, add, mesh, mat, box, cyl, bottle, pallet, beaker };
}

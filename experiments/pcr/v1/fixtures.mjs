// Station inserts illustrate the tube ledger. They are excluded from the frozen MO4 contact model.
import * as T from '../../t03_water/node_modules/three/build/three.module.js';

const ink = 0x243d4d,
  frost = 0xe7f0f5,
  steel = 0x839cac,
  blue = 0x376387,
  teal = 0x147a7e,
  ember = 0xb45339;
const shade = { MM: blue, PM: 0x896742, A: teal, B: 0x556caa, H: ember, D: 0x755887, L: 0x446556 };
const clamp = (x) => Math.min(1, Math.max(0, x));
export const fixtures = {
  stations: window.PCR01.kit.stations,
  devices: ['T303  热循环', 'G304  成像'],
  views: {
    cold: [
      [-0.36, 0.815, 1.4],
      [0.42, -2.89, 0.85],
    ],
    F101: [
      [-0.434, 0.66, 0.93],
      [-0.21, -0.65, 0.73],
    ],
    W202: [
      [1.24, 0.702, 0.93],
      [0.175, -0.704, 0.743],
    ],
    T303: [
      [3.289, 0.777, 1.023],
      [-0.325, -1.23, 0.844],
    ],
    image: [
      [4.846, 0.748, 1.102],
      [0.17, -1.25, 1.023],
    ],
    G304: [
      [4.584, 0.673, 0.928],
      [0.13, -0.79, 0.736],
    ],
  },
  setup({ scene, box, label }) {
    function group(parent, x, y, z) {
      const g = new T.Group();
      parent.add(g);
      g.position.set(x, y, z);
      return g;
    }
    const body = new T.CylinderGeometry(1, 1, 1, 24);
    const cone = new T.CylinderGeometry(1, 0.22, 1, 24);
    function cylinder(g, c, x, y, z, r, h, shape = body) {
      const m = box(g, c, [x, y, z], [r, h, r], shape);
      m.rotation.x = Math.PI / 2;
      return m;
    }
    const glass = new T.MeshStandardMaterial({
      color: 0xcce7f4,
      transparent: true,
      opacity: 0.36,
      roughness: 0.21,
      depthWrite: false,
    });
    // Vertical insulated shutters expose the existing MO4 storage lanes.
    const shutter = group(scene, -0.42, 0.81, 0.835);
    for (let i = 0; i < 5; i++) {
      const z = 0.123 + i * 0.245;
      box(shutter, frost, [0, 0, z], [0.71, 0.025, 0.24]);
      box(shutter, steel, [0.102, -0.026, z + 0.047], [0.35, 0.035, 0.021]);
      label(
        shutter,
        ['01  混合液', '02  模板', '03  对照', '04  备用', '05  备用'][i],
        [-0.205, -0.014, z],
        0.23,
        blue,
      );
    }
    box(scene, ink, [-0.424, 0.8, 2.083], [0.732, 0.083, 0.08]);
    label(scene, 'F101  冷冻柜', [-0.424, 0.756, 2.083], 0.39, teal);
    const led = box(scene, teal, [-0.143, 0.755, 2.085], [0.075, 0.006, 0.014]);
    led.material = led.material.clone();
    const drawer = group(scene, 4.551, 0.983, 0.76);
    box(drawer, frost, [0, 0, 0.145], [0.43, 0.2, 0.29]);
    box(drawer, blue, [0, -0.104, 0.17], [0.42, 0.025, 0.177]);
    label(drawer, 'L  独立标记仓', [0, -0.119, 0.18], 0.356);
    const lid = group(scene, 3.4, 0.792, 0.953);
    box(lid, ink, [0, -0.158, 0], [0.32, 0.31, 0.035]);
    box(lid, frost, [0, -0.158, 0.035], [0.3, 0.288, 0.042]);
    label(lid, 'PCR   /   04', [0, -0.16, 0.057], 0.253, teal, true);
    const progress = box(scene, teal, [3.4, 0.781, 0.987], [0.424, 0.015, 0.016]);
    const capture = new T.Texture();
    capture.colorSpace = T.SRGBColorSpace;
    const screen = new T.Mesh(
      new T.PlaneGeometry(0.476, (0.476 * 128) / 300),
      new T.MeshBasicMaterial({ map: capture }),
    );
    box(scene, ink, [5.1, 0.802, 1.36], [0.507, 0.038, 0.233]);
    screen.position.set(5.1, 0.781, 1.36);
    screen.rotation.x = Math.PI / 2;
    scene.add(screen);
    const tinted = 0x2e627c;
    // Angular gantries and magnified sockets, in station coordinates (metres).
    function station(site, x, y, rows) {
      const g = group(scene, x, y, 0.761);
      box(g, ink, [0, 0, 0.016], [0.658, 0.275, 0.031]);
      box(g, frost, [0, 0, 0.036], [0.649, 0.268, 0.015]);
      const accent = { F101: blue, W202: teal, G304: ember }[site];
      const posts = [-0.311, 0.311];
      for (const px of posts) {
        box(g, steel, [px, 0.1, 0.186], [0.02, 0.038, 0.31]);
        box(g, ink, [px, 0.1, 0.055], [0.035, 0.052, 0.039]);
        box(g, frost, [px, 0.1, 0.313], [0.042, 0.05, 0.076]);
      }
      box(g, ink, [0, 0.096, 0.326], [0.628, 0.027, 0.036]);
      box(g, steel, [0, 0.077, 0.326], [0.6, 0.013, 0.014]);
      label(g, site, [-0.205, 0.076, 0.327], 0.15, accent);
      const rail = group(g, 0, 0, 0.326);
      box(rail, steel, [0, 0.004, 0], [0.022, 0.218, 0.02]);
      box(rail, accent, [0, 0.094, 0], [0.055, 0.062, 0.061]);
      const head = group(rail, 0, 0, 0);
      box(head, ink, [0, 0, 0], [0.041, 0.04, 0.046]);
      const stem = cylinder(head, steel, 0, 0, -0.003, 0.0085, 0.01);
      const pipette = group(head, 0, 0, 0);
      cylinder(pipette, frost, 0, 0, -0.036, 0.017, 0.084);
      cylinder(pipette, accent, 0, 0, -0.065, 0.0175, 0.019);
      cylinder(pipette, steel, 0, 0, -0.092, 0.01, 0.028);
      const tip = cylinder(pipette, 0xd09b52, 0, 0, -0.124, 0.009, 0.042, cone);
      const sockets = [];
      rows.forEach(([bank, count], i) => {
        const back = i === 0,
          gel = bank === 'G',
          yy = back ? 0.052 : -0.072;
        box(g, gel ? ink : back ? tinted : accent, [0, yy, 0.057], [0.56, 0.094, 0.027]);
        box(g, gel ? blue : steel, [0, yy, 0.072], [0.55, 0.088, 0.005]);
        for (let j = 0; j < count; j++) {
          const xx = (j - (count - 1) / 2) * (0.538 / count),
            p = group(g, xx, yy, 0.075);
          const kind = bank === 'post' ? ['stock-L', 'EP7', 'P', 'P', 'P', 'P'][j] : bank,
            small = kind === 'P';
          const h = gel ? 0.007 : small ? 0.049 : 0.082,
            r = small ? 0.018 : 0.023;
          const item = group(p, 0, 0, 0);
          let cap = null,
            fluid;
          if (gel) {
            box(p, ink, [0, 0.003, 0], [0.078, 0.059, 0.005]);
            fluid = box(item, 0x40d1ae, [0, 0.017, 0.003], [0.066, 0.009, 0.004]);
          } else {
            cylinder(p, ink, 0, 0, 0, r + 0.005, 0.008);
            cylinder(item, frost, 0, 0, h * 0.36, r, h * 0.69, cone).material = glass;
            cylinder(item, frost, 0, 0, h * 0.844, r, h * 0.31).material = glass;
            cylinder(item, frost, 0, 0, h, r + 0.0018, 0.005);
            fluid = cylinder(item, accent, 0, 0, 0.02, r * 0.87, 0.04, cone);
            fluid.material = fluid.material.clone();
            cap = group(item, 0, r, h + 0.006);
            cylinder(cap, accent, 0, -r, 0, r + 0.002, 0.008).material = fluid.material;
          }
          const id = bank === 'post' ? ['stock-L', 'EP7', 'P1', 'P2', 'P3', 'P4'][j] : kind + (j + 1);
          label(
            g,
            kind === 'stock-' ? ['MM', 'PM', 'A', 'B', 'H', 'D'][j] : id === 'stock-L' ? 'L' : id,
            [xx, yy - 0.041, 0.076],
            Math.min(0.079, 0.472 / count),
            ink,
            true,
          );
          sockets.push({ p, item, kind, j, id, h, cap, fluid, xx, yy });
        }
      });
      return (ctx) => {
        const { e, progress: phase, vol, sealed } = ctx;
        let src, dst;
        for (const s of sockets) {
          const { kind, id, j, h, cap, fluid, item } = s;
          let name = id;
          if (site === 'F101' && kind === 'stock-') name = 'stock-' + ['MM', 'PM', 'A', 'B', 'H', 'D'][j];

          const role = ctx.role[name] ?? name.slice(6);
          const isStock = kind.startsWith('stock-');
          const amount = vol[name] || 0;
          const present = Object.hasOwn(vol, name);
          if (site === 'F101')
            item.visible = present && (isStock ? ctx.fActive : !ctx.packed || ctx.returned);
          if (site === 'W202')
            item.visible = present && (kind === 'EP' ? ctx.setting : !ctx.packed || ctx.setting);
          if (site === 'G304')
            item.visible =
              present && (isStock ? ctx.lActive : kind === 'EP7' ? !ctx.carried || ctx.gel : ctx.gel);
          if (cap) {
            cap.rotation.x = sealed.has(name) ? 0 : -1.69;
            const max = isStock ? ctx.stock[role] : kind === 'P' ? 30 : ctx.portion[role];
            fluid.material.color.setHex(shade[role] ?? teal);
            fluid.scale.y = h * 0.85 * clamp(amount / max);
            fluid.position.z = fluid.scale.y * 0.5 + 0.002;
          } else {
            const d = ctx.e.event === 'gel_run' ? phase : ctx.captured ? 1 : 0;
            fluid.position.y = 0.017 - 0.036 * d;
          }
          fluid.visible = amount > 0;
          if (e.src === name) src = s;
          if (e.dst === name) dst = s;
        }
        const active = src && dst && e.station === site;
        const arg = active
          ? { tip_pick: 0, aspirate: 0, dispense: clamp(phase * 2.15), eject: 1 }[e.event]
          : 0;
        const position = active ? T.MathUtils.lerp(src.xx, dst.xx, arg) : 0.269;
        rail.position.x = position;
        head.position.y = active ? T.MathUtils.lerp(src.yy, dst.yy, arg) : -0.01;
        let depth = 0;
        // Move clear of both rims before translating above the next socket.
        if (active) {
          const socket = e.event === 'aspirate' ? src : dst;
          if (e.event === 'aspirate') depth = Math.sin(phase * Math.PI) ** 2;
          if (e.event === 'dispense') depth = Math.sin(clamp(2 * phase - 1) * Math.PI) ** 2;
          depth *= 0.119 - socket.h;
        }
        pipette.position.z = -depth;
        stem.position.z = -depth * 0.5;
        stem.scale.y = depth + 0.005;
        tip.visible = !!active && (e.event !== 'eject' || phase < 0.45);
        g.position.x =
          x + (site === 'W202' && e.event === 'mix' ? 0.002 * Math.sin(phase * 10 * Math.PI) : 0);
      };
    }
    const banks = [
      station('F101', -0.44, 0.648, [
        ['stock-', 6],
        ['EP', 6],
      ]),
      station('W202', 1.238, 0.708, [
        ['EP', 6],
        ['P', 4],
      ]),
      station('G304', 4.583, 0.667, [
        ['post', 6],
        ['G', 5],
      ]),
    ];
    return (ctx) => {
      const { e, progress: p } = ctx;
      screen.visible = Boolean(ctx.captured && ctx.photo);
      if (screen.visible && capture.image !== ctx.photo) {
        capture.image = ctx.photo;
        capture.needsUpdate = true;
      }
      for (const [obj, site] of [
        [shutter, 'F101'],
        [drawer, 'G304'],
      ]) {
        const open = ctx.open[site] ?? 0;
        if (site === 'F101') {
          obj.scale.z = 1 - open * 0.95;
          obj.position.z = 0.835 + 1.16 * open;
        } else obj.position.y = 0.983 - 0.058 * open;
      }
      led.material.color.setHex(ctx.rejected ? ember : teal);
      const close = e.event === 'lock' ? p : e.event === 'permit' ? 1 - p : ctx.locked ? 1 : 0;
      lid.rotation.x = -(1 - close) * 1.28;
      progress.scale.x = (0.424 * ctx.cycle) / 30;
      progress.position.x = 3.188 + progress.scale.x / 2;
      for (const update of banks) update(ctx);
    };
  },
};

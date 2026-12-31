// All half-extents and frames below are exported by assembly.py from MuJoCo.
import * as T from 'three';
import { models } from '../../../library/models/v1.js';
import assembly from './assembly.json' with { type: 'json' };
import spec from '../../../library/contact-v3.json' with { type: 'json' };
const { box, cyl } = models(T);
export const solids = (drop, id) => [
  ...assembly.solids[drop].filter((o) => !o.name.includes('.liner')),
  ...assembly.liners[id],
];
function paint(name) {
  if (name.includes('tine')) return [0x324961, 0x198680, 0xe89b24, 0xc8532a][+name.split('tine')[1][0]];
  if (name.includes('liner')) return 0x00867f;
  if (name.includes('guide') || name.includes('jaw') || name.includes('shoe')) return 0x42769f;
  if (name.includes('ear') || name.includes('plate')) return 0xf6b743;
  if (name.includes('hub')) return 0x139890;
  if (name.endsWith('.post')) return 0xd47b38;
  if (name.includes('adapter') || name.includes('link') || name.includes('rib')) return 0xa5b6be;
  return 0x263e54;
}
export function solid(parent, o) {
  const [x, y, z] = o.size;
  const m =
    o.size.length === 2
      ? cyl(parent, paint(o.name), ...o.xyz, x, 2 * y)
      : box(parent, paint(o.name), ...o.xyz, 2 * x, 2 * y, 2 * z);
  m.name = o.name;
  return m;
}
export function mount(scene, cars, railGroups, moving) {
  const legacy = moving.children.slice(1, 5);
  for (const { car, extension, slides } of cars) {
    legacy.push(...car.children.filter((c) => c !== extension));
    for (const slide of slides) legacy.push(...slide.children);
  }
  const revisions = [];
  for (const drop of [0, 8]) {
    const nodes = [];
    for (const o of assembly.solids[drop]) {
      if (o.body === 'tray' || o.body === 'world') continue;
      for (const { car, extension, slides } of cars) {
        const parent = o.body === 'L1' ? car : o.body === 'L1.turn' ? extension : slides[+o.body.at(-1)];
        nodes.push(solid(parent, o));
      }
    }
    revisions.push({ nodes, drop });
  }
  const kit = assembly.solids[0]
    .filter((o) => o.name.includes('guide') || /^tray\.(foot|ear)/.test(o.name))
    .map((o) => solid(o.body === 'world' ? scene : moving, o));
  const liners = Object.entries(assembly.liners).map(([id, parts]) => ({
    id,
    nodes: parts.map((o) => solid(moving, o)),
  }));
  let last = '';
  return (run) => {
    const key = [run.version, run.id, run.drop].join('/');
    if (key === last) return;
    last = key;
    const active = run.version === 3;
    for (const rail of railGroups) rail.position.z = active ? spec.slider.railZ - 36 : 0;
    for (const node of legacy) node.visible = !active;
    for (const node of kit) node.visible = active;
    for (const { nodes, drop } of revisions)
      for (const node of nodes) node.visible = active && run.drop === drop;
    for (const { nodes, id } of liners) for (const node of nodes) node.visible = active && run.id === id;
  };
}

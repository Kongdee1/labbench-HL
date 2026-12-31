import * as T from 'three';
import { rack, Y, xs, ab, bc, spec, pump, liquidHeight, tray } from '../v1/engine.js';
import rig from '../../../library/contact-v2.json' with { type: 'json' };
import records from './traces.json' with { type: 'json' };
import checks from './checks.json' with { type: 'json' };
import previous from '../v2/checks.json' with { type: 'json' };
import oldTraces from '../v2/traces.json' with { type: 'json' };
import extra from './extra.json' with { type: 'json' };
import { mount } from './mechanics.js';
export const runs = [...checks.runs, ...extra.runs].map((r, i) => ({
  ...r,
  index: i,
  version: 3,
  extra: i >= checks.runs.length,
}));
export const older = previous.runs.map((r, i) => ({ ...r, index: i, version: 2 }));
const newTraces = [...records, ...extra.traces];
export async function load(run) {
  const bytes = Uint8Array.from(atob((run.version === 2 ? oldTraces : newTraces)[run.index]), (c) =>
    c.charCodeAt(0),
  );
  const readable = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  const rows = await new Response(readable).json();
  // Stored axes: joint state x 1e5 SI, time x 1e4, diagnostics x 100.
  function at(time) {
    let lo = 0,
      hi = rows.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (rows[mid][0] <= time * 10000 + 0.0001) lo = mid;
      else hi = mid - 1;
    }
    const a = rows[lo],
      b = rows[Math.min(rows.length - 1, lo + 1)];
    const u = T.MathUtils.clamp((time * 10000 - a[0]) / (b[0] - a[0] || 1), 0, 1);
    const n = (i) => (a[i] + u * (b[i] - a[i])) / 100;
    const pos = (i) => new T.Vector3(n(i), n(i + 1), n(i + 2));
    const quat = (row, i) => new T.Quaternion(row[i + 1], row[i + 2], row[i + 3], row[i]).normalize();
    const orientation = (i) => quat(a, i).slerp(quat(b, i), u);
    const tray = pos(16),
      bottle = pos(23);
    const mark = run.marks.findLast((m) => m[0] <= time);
    const pins = run.events.filter(
      (e) => e.kind === 'collision' && time >= e.time - 0.0001 && time < e.time + 0.35,
    );
    const state = {
      run,
      time,
      mark,
      pins,
      phase: mark[1],
      tray,
      bottle,
      qt: orientation(19),
      qb: orientation(26),
      x: tray.x,
      y: tray.y,
      z: tray.z,
      source: spec(run.id).capacityML * 800,
      scan: 0,
      angle: 0,
      tip: pump.clear,
      head: 0,
      tool: 0,
      dest: 0,
      stream: 0,
      obstacle: 0,
      spill: 0,
      tilt: n(30),
      offset: n(31),
      error: n(32),
      lag: n(33),
      force: a[35] / 100,
      contact: a[34],
      strokes: [],
    };
    for (let i = 0; i < 3; i++) {
      const j = 1 + i * 5;
      state['x' + i] = 0;
      state['z' + i] = 0;
      state['y' + i] = n(j);
      state['turn' + i] = n(j + 1) / 1000;
      state.strokes.push([0, n(j + 2), n(j + 3), n(j + 4)]);
    }
    return state;
  }
  return { at, rows };
}

export function contactPlugin({ scene, cars, railGroups, moving, variants, clip, obstacle }) {
  const pins = Array.from({ length: 8 }, () => {
    const marker = new T.Mesh(
      new T.SphereGeometry(5, 18, 14),
      new T.MeshBasicMaterial({ color: 0xff371d, depthTest: false }),
    );
    marker.renderOrder = 12;
    scene.add(marker);
    return marker;
  });
  const accent = new T.MeshStandardMaterial({ color: 0xdf4931, roughness: 0.5 });
  const bodies = cars.map((c) => c.hub.material);
  const panel = moving.children[0];
  panel.material = panel.material.clone();
  for (const { g } of Object.values(variants)) scene.add(g);
  const configure = mount(scene, cars, railGroups, moving);
  const line = new T.ArrowHelper(new T.Vector3(1, 0, 0), new T.Vector3(), 48, 0x014569, 13, 9);
  moving.add(line);
  line.position.set(10, 20, 57);
  const ghost = new T.LineSegments(
    new T.EdgesGeometry(new T.BoxGeometry(tray.width, tray.height, tray.depth)),
    new T.LineBasicMaterial({ color: 0xbd4d22, depthTest: false }),
  );
  ghost.renderOrder = 9;
  scene.add(ghost);
  return {
    camera(mode, s, focus, offset) {
      if (!['load', 'base', 'top'].includes(mode)) return false;
      const face = s.mark[1] === 2 || s.mark[1] === 5;
      if (mode === 'load') {
        focus.copy(s.tray).lerp(s.bottle, 0.65);
        focus.y += 66;
        offset.set(235, 180, 705).multiplyScalar(Math.max(1, s.offset / 225));
      } else if (mode === 'base') {
        focus.copy(s.tray);
        focus.y += 52;
        if (s.pins.length) focus.lerp(new T.Vector3(...s.pins[0].point), 0.38);
        if (face) offset.set(36, 108, 461);
        else offset.set(483, 156, 203);
      } else {
        focus.copy(s.tray);
        offset.set(0, 425, 22);
      }
      return true;
    },
    update(s, id) {
      const { run } = s;
      configure(run);
      moving.quaternion.copy(s.qt);
      const flask = variants[id].g;
      flask.position.copy(s.bottle);
      flask.quaternion.copy(s.qb);
      const tilt = (s.tilt * Math.PI) / 180;
      clip.constant = s.bottle.y + Math.cos(tilt) * liquidHeight(id, s.source);
      panel.material.transparent = !!s.xray;
      panel.material.opacity = s.xray ? 0.31 : 1;
      panel.material.depthWrite = !s.xray;
      line.visible = !s.xray;
      cars.forEach(({ slides, hub }, i) => {
        hub.position.y = rig.hub.centerY - run.drop;
        hub.material = s.pins.some((e) => e.pair.includes('L' + (i + 1) + '.hub')) ? accent : bodies[i];
        slides.forEach((mesh, j) => (mesh.position.z = s.strokes[i][j]));
      });
      pins.forEach((pin, i) => {
        pin.visible = !!s.pins[i];
        if (pin.visible) pin.position.set(...s.pins[i].point);
      });
      obstacle.visible = run.block > 0;
      if (run.block === 3) {
        obstacle.position.set(xs[2], Y(3) + 34, rack.rear + 137);
        obstacle.scale.set(150, 68, 10);
      } else if (run.block) {
        const j = run.block - 1;
        obstacle.position.set((xs[j] + xs[j + 1]) / 2 - 85, Y(j ? bc : ab) + 34, rack.front);
        obstacle.scale.set(10, 68, 150);
      }
      ghost.visible = s.error > 5;
      const car = run.block === 2 ? 1 : run.block === 3 ? 2 : run.restart === 'H23' ? 2 : run.restart ? 1 : 0;
      // Displaced load outline is the actual last fork stage, not a welded copy of the pallet.
      ghost.position.set(
        xs[car] + Math.sin(s['turn' + car]) * s.strokes[car][3],
        s['y' + car] - tray.foot + tray.height / 2,
        rack.front + Math.cos(s['turn' + car]) * s.strokes[car][3],
      );
    },
  };
}

contactPlugin.moveRails = true;

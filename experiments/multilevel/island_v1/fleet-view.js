import * as T from 'three';
import { createView } from '../v1/model.js';
import { A, B, C, Y, xs, pad, pump, rack, spec } from '../v1/engine.js';
import { contactPlugin, load, runs } from '../v3/projection.js';
import { fleet } from './fleet.js';

// Preserve the v3 geometry and joint transforms. The highlight and flow show
// the selected bottle and the added service clock, outside the contact replay.
function comparisonPlugin(context) {
  const original = contactPlugin(context);
  const ring = new T.Mesh(
    new T.RingGeometry(54, 64, 64),
    new T.MeshBasicMaterial({ side: T.DoubleSide, depthTest: false, depthWrite: false, transparent: true }),
  );
  ring.rotation.x = -Math.PI / 2;
  ring.renderOrder = 10;
  const water = new T.Mesh(new T.CylinderGeometry(2, 2, 1, 12), new T.MeshBasicMaterial({ color: 0x009ddb }));
  context.scene.add(ring, water);
  return {
    camera(mode, s, focus, offset) {
      if (mode === 'work') {
        const i = s.phase < 2 ? 0 : s.phase < 5 ? 1 : 2;
        focus.set(xs[i], Y([A, B, C][i]) + 128, rack.rear);
        offset.set(80, 94, 735);
        return true;
      }
      if (mode === 'top') {
        // Tilt towards the open face when the bottle is under an upper shelf.
        focus.copy(s.bottle);
        focus.y += 75;
        const recessed = T.MathUtils.smoothstep(rack.front - s.z, 10, rack.front - rack.rear);
        offset.set(0, 565 - 225 * recessed, 32 + 482 * recessed);
        return true;
      }
      return false; // Overview and follow use the original three-car cameras.
    },
    update(s, id) {
      original.update(s, id);
      ring.position.copy(s.bottle);
      ring.position.y += 7;
      ring.material.color.setHex(s.station === 'B' ? 0x00ace7 : s.station === 'C' ? 0x00ae88 : 0xe98717);
      ring.scale.setScalar(s.station ? 1.3 + 0.13 * Math.sin(s.clock * 6) : 1);
      water.visible = s.flow;
      if (s.flow) {
        const bottom = s.bottle.y + spec(id).height;
        const top = pad + pump.clear;
        water.scale.y = top - bottom;
        water.position.set(0, (top + bottom) / 2, rack.rear);
      }
    },
  };
}
comparisonPlugin.moveRails = contactPlugin.moveRails;

export async function fleetView(canvas) {
  const view = createView(canvas, comparisonPlugin);
  let current,
    state,
    request = 0;
  async function select(id, f, dose) {
    const ticket = ++request;
    const order = fleet(id, f, dose);
    const trace = current?.order.index === order.index ? current.trace : await load(runs[order.index]);
    if (ticket !== request) return;
    current = { order, trace, id, dose };
    render(0);
  }
  function redraw() {
    if (state && canvas.clientWidth && canvas.clientHeight) view.render(state, current.id, true);
  }
  function render(t) {
    if (!current) return;
    const { order, trace, dose } = current;
    const { rawTime, delivered, station } = order.at(t);
    state = trace.at(rawTime);
    state.clock = t;
    state.station = station;
    state.source += delivered * 1000;
    state.flow = station === 'B' && delivered > 0 && delivered < dose;
    if (station === 'C') {
      state.phase = 6;
      state.scan = 0.5 + 0.45 * Math.sin(t * 3);
    }
    redraw();
  }
  function resize() {
    if (!canvas.clientWidth || !canvas.clientHeight) return;
    view.resize();
    redraw();
  }
  function mode(name) {
    view.mode = name;
    redraw();
  }
  view.controls.addEventListener('start', () => {
    view.mode = 'free';
  });
  view.controls.addEventListener('change', () => {
    if (view.mode === 'free') redraw();
  });
  return { select, render, resize, mode };
}

// Design arithmetic only. Room coordinates are m from the front-left corner.
// Arm coordinates are local X/Z mm from the v2 axis, with +Z toward the operator.
const roomPlan = (() => {
  const room = [8, 6];
  const docks = {
    P: [4, 1.2],
    S: [1.65, 3.6],
    W: [4, 4.5],
    D: [6.35, 3.6],
    K: [1.65, 1.4],
    R: [6.35, 1.4],
  };
  const routes = { core: 'PSWDSP', clean: 'PKP', return: 'PRP' };
  function vertices(route) {
    const points = [docks[route[0]]];
    for (const letter of route.slice(1)) {
      const [x, y] = points[points.length - 1];
      const [u, v] = docks[letter];
      // Leave the front apron along X. Return to it along Y.
      const corner = letter === 'P' || letter === 'D' ? [x, v] : [u, y];
      if (x !== u && y !== v) points.push(corner);
      points.push([u, v]);
    }
    return points;
  }
  function metres(route) {
    const path = vertices(route);
    return path
      .slice(1)
      .reduce((sum, [x, y], i) => sum + Math.abs(x - path[i][0]) + Math.abs(y - path[i][1]), 0);
  }
  function estimate(orders, capacity, dockTime, levels) {
    if (
      ![orders, capacity, levels].every(Number.isInteger) ||
      orders < 1 ||
      capacity < 1 ||
      !Number.isFinite(dockTime) ||
      dockTime < 0 ||
      levels < 2
    )
      throw new RangeError('参数超出试算范围');
    const exchanges = Math.ceil(orders / capacity);
    const stops =
      orders * (routes.core.length - 1) + exchanges * (routes.clean.length + routes.return.length - 2);
    const distance =
      orders * metres(routes.core) + exchanges * (metres(routes.clean) + metres(routes.return));
    const slots = 2 * (levels - 1) * 6; // Two bays, six positions per level, reserve a level per bay.
    return {
      exchanges,
      stops,
      distance,
      seconds: distance / 0.5 + stops * dockTime,
      slots,
      density: slots / (room[0] * room[1]),
    };
  }

  const stations = {
    接驳口: [-435, 0],
    随行架: [310, -80],
    源件: [100, -255],
    接收件: [310, -270],
    洁净头盒: [500, -220],
    夹具: [505, -15],
    空气置换头: [520, 165],
    正位移头: [300, 155],
  };
  // Same elbow branch and wrist cancellation as island_v1/engine.js.
  function screen(arm, [x, z]) {
    const { L1, L2, jointRanges } = arm;
    const cos = (x * x + z * z - L1 * L1 - L2 * L2) / (2 * L1 * L2);
    if (Math.abs(cos) > 1) return { ok: false, angles: [] };
    const elbow = Math.acos(cos);
    const shoulder =
      Math.atan2(z, x) -
      (x < 0 && z >= 0 ? 2 * Math.PI : 0) -
      Math.atan2(L2 * Math.sin(elbow), L1 + L2 * cos);
    const angles = [shoulder, elbow, -shoulder - elbow];
    const ok = angles.every((q, i) => q >= jointRanges[i][0] && q <= jointRanges[i][1]);
    return { ok, angles };
  }
  return { room, docks, routes, vertices, metres, estimate, stations, screen };
})();
if (typeof module !== 'undefined') module.exports = roomPlan;

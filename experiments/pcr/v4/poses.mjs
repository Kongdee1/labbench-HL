// Apply the exported solver tree in its original Z-up frame. Only display units change.
import * as T from '../../t03_water/node_modules/three/build/three.module.js';
export function tree(model) {
  const nodes = { world: new T.Group() };
  const bodies = model.bodies.map((body) => ({
    ...body,
    joints: body.joints.map(([type, i, rest, axis]) => [type, i, rest, new T.Vector3().fromArray(axis)]),
  }));
  for (const body of bodies) {
    const group = (nodes[body.name] = new T.Group());
    nodes[body.parent].add(group);
    const q = body.quat;
    group.quaternion.set(q[1], q[2], q[3], q[0]);
  }
  const rotation = new T.Quaternion();
  function set(f, gain = 1) {
    for (const { name, home, joints, quat } of bodies) {
      const group = nodes[name];
      group.position.fromArray(home);
      group.quaternion.set(quat[1], quat[2], quat[3], quat[0]);
      for (const [type, i, rest, axis] of joints) {
        if (type === 'free') {
          group.position.fromArray(f, i).multiplyScalar(1000);
          group.quaternion.set(f[i + 4], f[i + 5], f[i + 6], f[i + 3]).normalize();
        } else if (type === 'hinge')
          group.quaternion.multiply(
            rotation.setFromAxisAngle(axis, (f[i] - rest) * (name === 'flex' ? gain : 1)),
          );
        else if (type === 'slide') group.position.addScaledVector(axis, (f[i] - rest) * 1000);
        else throw Error(type);
      }
    }
  }
  return { nodes, set };
}

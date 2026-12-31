// Z up in mm. Feed eight world points from kinematics.forward, never controller commands.
export function armModel(T, parent, side = false, flatTool = true) {
  const V = T.Vector3,
    up = new V(0, 1, 0);
  const root = new T.Group();
  parent.add(root);
  const silver = 0xcad4de,
    ink = 0x34465a,
    blue = 0x689abc;
  function part(geometry, color) {
    const mesh = new T.Mesh(
      geometry,
      new T.MeshStandardMaterial({ color, roughness: 0.48, metalness: 0.2 }),
    );
    root.add(mesh);
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  }
  function tube(a, b, r, color) {
    const mesh = part(new T.CylinderGeometry(r, r, 1, 32), color);
    return (points) => {
      const start = points[a],
        end = points[b];
      mesh.position.lerpVectors(start, end, 0.5);
      mesh.scale.y = start.distanceTo(end);
      mesh.quaternion.setFromUnitVectors(up, end.clone().sub(start).normalize());
    };
  }
  const moves = [86, 57, 49, 54, 48, 42].map((r, i) => tube(i, i + 1, r, i === 0 ? ink : silver));
  [90, 78, 63, 57, 51].forEach((r, i) => {
    const joint = part(new T.SphereGeometry(r, 32, 24), blue);
    const band = part(new T.CylinderGeometry(r * 1.015, r * 1.015, r * 0.48, 36), ink);
    moves.push((points) => {
      const p = points[i + 1];
      joint.position.copy(p);
      band.position.copy(p);
      const axis = i < 3 ? points[4].clone().sub(points[3]) : points[i + 2].clone().sub(p);
      band.quaternion.setFromUnitVectors(up, axis.normalize());
    });
  });
  function end(size, x, distance, color) {
    const mesh = part(new T.BoxGeometry(...size), color);
    if (side) mesh.rotation.x = Math.PI / 2;
    moves.push((points) => {
      const dir = points[6].clone().sub(points[7]).normalize();
      mesh.position.copy(points[7]).addScaledVector(dir, distance);
      mesh.position.x += x;
    });
  }
  if (flatTool) {
    end([100, 54, 20], 0, 140, silver);
    end([110, 46, 70], 0, 95, ink);
    for (const x of [-25, 25]) end([7, 20, 60], x, 30, 0xa6473b);
  }
  return (coords) => {
    const points = coords.map((p) => new V(...p));
    moves.forEach((move) => move(points));
  };
}

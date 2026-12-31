import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { models } from '../../../library/models/v1.js';
import { solids, solid } from './mechanics.js';
import issues from '../../../library/review-v3.json' with { type: 'json' };
import { xs, rack, Y, ab, tray, spec } from '../v1/engine.js';

const $ = (id) => document.getElementById(id);
let renderer,
  controls,
  camera,
  scene,
  run,
  chosen = 0;
const { bottle, box } = models(T);
function draw() {
  if (!$('parts').open) return;
  const node = $('partView');
  const w = node.clientWidth,
    h = node.clientHeight;
  renderer.setSize(w, h, false);
  const a = w / h,
    half = scene.userData.span / 2;
  camera.left = -half * Math.max(1, a);
  camera.right = -camera.left;
  camera.top = half * Math.max(1, 1 / a);
  camera.bottom = -camera.top;
  camera.updateProjectionMatrix();
  renderer.render(scene, camera);
}
function display(i) {
  chosen = i;
  const list = solids(0, run.id);
  const issue = issues[i];
  $('partText').textContent = issue.note;
  $('partTitle').textContent = issue.id + '　' + issue.type;
  [...$('partTabs').children].forEach((b, j) => b.classList.toggle('on', j === i));
  if (scene) {
    scene.traverse((m) => {
      if (m.isMesh && m.geometry.type !== 'BoxGeometry' && m.geometry.type !== 'CylinderGeometry')
        m.geometry.dispose();
    });
  }
  scene = new T.Scene();
  scene.background = new T.Color(0xe7eff3);
  scene.add(new T.HemisphereLight(0xffffff, 0xd7e4f7, 1.9));
  const light = new T.DirectionalLight(0xfff9ed, 2.1);
  light.position.set(150, 270, 220);
  scene.add(light);
  const group = new T.Group();
  scene.add(group);
  let pos;
  function add(test) {
    return list.filter((o) => test(o.name)).map((o) => solid(group, o));
  }
  if (i === 0) {
    add((n) => /\.hub|\.adapter|\.tine|\.post$/.test(n));
    for (const m of add((n) => /^tray\.(foot|plate)/.test(n))) {
      m.position.y -= tray.foot;
      if (m.name === 'tray.plate') {
        m.material = m.material.clone();
        m.material.transparent = true;
        m.material.opacity = 0.22;
        m.material.depthWrite = false;
      }
    }
    pos = [160, -84, 290];
  } else if (i === 1) {
    add((n) => /\.hub|\.adapter|\.cross|\.post$/.test(n));
    pos = [40, 36, 450];
  } else if (i === 2) {
    // A short slice through one side, preserving the actual cross-section.
    for (const m of add((n) => /\.tine\d\.1\./.test(n))) m.scale.z = 8;
    pos = [0, 0, 160];
  } else if (i === 3) {
    for (const m of add((n) => /^L1\.(rail1|rib1|jaw1|shoe1|link1)/.test(n))) {
      if (/rail|rib/.test(m.name)) {
        m.position.x -= xs[0];
        m.position.y = -53;
        m.position.z -= rack.front;
        m.scale.y = 65;
      }
    }
    pos = [0, 350, 0.1];
  } else {
    add((n) => n.startsWith('tray.'));
    const b = bottle(group, run.id);
    b.g.position.y = tray.height;
    for (const m of add((n) => n.startsWith('H12.guide'))) {
      m.position.sub(new T.Vector3((xs[0] + xs[1]) / 2, Y(ab), rack.front));
    }
    box(group, 0xc0d0db, 0, -11, 0, spec('bridge').width, 22, spec('bridge').width);
    pos = [190, 220, 270];
  }
  const bounds = new T.Box3().setFromObject(group);
  group.position.sub(bounds.getCenter(new T.Vector3()));
  scene.userData.span = bounds.getSize(new T.Vector3()).length() * 1.08;
  camera.zoom =
    i === 1 || i === 2
      ? Math.min(1.52, Math.max(1, $('partView').clientWidth / $('partView').clientHeight))
      : 1;
  camera.position.set(...pos);
  controls.target.set(0, 0, 0);
  controls.update();
  draw();
}
export function inspect(r) {
  run = r;
  $('parts').showModal();
  if (!renderer) {
    const canvas = $('partView');
    renderer = new T.WebGLRenderer({ canvas, antialias: true });
    renderer.setPixelRatio(Math.min(2, devicePixelRatio));
    camera = new T.OrthographicCamera(-100, 100, 100, -100, 0.1, 4000);
    controls = new OrbitControls(camera, canvas);
    controls.enablePan = false;
    controls.addEventListener('change', draw);
    new ResizeObserver(draw).observe(canvas);
    issues.forEach((issue, i) => {
      const b = document.createElement('button');
      b.textContent = ['支脚', '安装座', '叉截面', '滑块', '内衬'][i];
      b.onclick = () => display(i);
      $('partTabs').append(b);
    });
  }
  display(chosen);
}

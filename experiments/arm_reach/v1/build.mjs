import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
const modules = resolve(process.argv[2]),
  require = createRequire(import.meta.url);
const esbuild = require(resolve(modules, 'esbuild'));
const cwd = fileURLToPath(new URL('.', import.meta.url));
const data = execFileSync(
  process.env.PYTHON || 'python3',
  [
    '-c',
    `
import json
from experiments.arm_reach.v1.run import report,HERE,CELL
frames={}
r=report(frames)
old=json.loads((HERE/'checks.json').read_text())
for key in ('cases','side','sha256'):
    assert old[key]==r[key]
print(json.dumps(dict(frames=frames,layout=CELL['layout'],cases=CELL['cases'],metrics=r['cases'])))
`,
  ],
  { cwd: resolve(cwd, '../../..'), encoding: 'utf8' },
);
const result = await esbuild.build({
  absWorkingDir: cwd,
  entryPoints: ['view.js'],
  write: false,
  bundle: true,
  minify: true,
  target: 'es2020',
  nodePaths: [modules],
  format: 'iife',
});
const script = result.outputFiles[0].text.replace(/[ \t]+$/gm, '').replaceAll('</script', '<\\/script');
const license = readFileSync(resolve(modules, 'three/LICENSE'), 'utf8');
const html = readFileSync(resolve(cwd, 'layout.html'), 'utf8');
writeFileSync(
  resolve(cwd, 'index.html'),
  html.replace('/*APP*/', () => `/* Three.js\n${license}*/\nconst STUDY=${data};\n${script}`),
);

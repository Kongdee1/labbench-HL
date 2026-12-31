import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
const modules = resolve(process.argv[2]),
  require = createRequire(import.meta.url);
const esbuild = require(resolve(modules, 'esbuild'));
const cwd = fileURLToPath(new URL('.', import.meta.url));
const data = process.argv[3]
  ? readFileSync(process.argv[3], 'utf8').trim()
  : execFileSync(process.env.PYTHON || 'python3', ['-m', 'experiments.arm_metering.v1.replay.export'], {
      cwd: resolve(cwd, '../../../..'),
      encoding: 'utf8',
      maxBuffer: 4 * 1024 * 1024,
    }).trim();
const replay = JSON.stringify(JSON.parse(data)).replaceAll('<', '\\u003c');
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
  resolve(cwd, '../index.html'),
  html.replace('/*APP*/', () => `/* Three.js\n${license}*/\nconst STUDY=${replay};\n${script}`),
);

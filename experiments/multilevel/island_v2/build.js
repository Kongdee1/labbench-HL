import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { fleetArchives } from '../island_v1/fleet.js';

const local = (path) => new URL(path, import.meta.url);
const bundle = await build({
  absWorkingDir: fileURLToPath(local('.')),
  entryPoints: ['player.js'],
  plugins: [fleetArchives],
  bundle: true,
  write: false,
  minify: true,
  target: 'es2020',
  format: 'iife',
});
const script = bundle.outputFiles[0].text.replaceAll('</script', '<\\/script').replace(/[ \t]+$/gm, '');
const license = readFileSync(local('../node_modules/three/LICENSE'), 'utf8');
const template = readFileSync(local('layout.html'), 'utf8');
writeFileSync(
  local('index.html'),
  template.replace('/*APP*/', () => '/* Three.js\n' + license + '*/\n' + script),
);

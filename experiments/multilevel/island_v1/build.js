import { fleetArchives } from './fleet.js';
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
process.chdir(fileURLToPath(new URL('.', import.meta.url)));
const result = await build({
  absWorkingDir: process.cwd(),
  entryPoints: ['player.js'],
  write: false,
  plugins: [fleetArchives],
  bundle: true,
  minify: true,
  target: 'es2020',
  format: 'iife',
});
const script = result.outputFiles[0].text.replaceAll('</script', '<\\/script').replace(/[ \t]+$/gm, '');
const license = readFileSync('../node_modules/three/LICENSE', 'utf8');
writeFileSync(
  'index.html',
  readFileSync('layout.html', 'utf8').replace('/*APP*/', () => '/* Three.js\n' + license + '*/\n' + script),
);

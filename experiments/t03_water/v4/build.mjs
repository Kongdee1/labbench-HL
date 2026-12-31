import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
const bundle = await build({
  entryPoints: ['player.js'],
  bundle: true,
  minify: true,
  write: false,
  format: 'iife',
  target: 'es2020',
});
const script = bundle.outputFiles[0].text.replace(/[ \t]+$/gm, '').replaceAll('</script', '<\\/script');
const license = readFileSync('../node_modules/three/LICENSE', 'utf8');
const html = readFileSync('layout.html', 'utf8').replace(
  '/*APP*/',
  () => '/* Three.js\n' + license + '*/\n' + script,
);
writeFileSync('index.html', html);

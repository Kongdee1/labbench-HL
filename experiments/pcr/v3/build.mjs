import { build } from '../../t03_water/node_modules/esbuild/lib/main.js';
import { fileURLToPath } from 'node:url';
await build({
  absWorkingDir: fileURLToPath(new URL('.', import.meta.url)),
  entryPoints: ['view.mjs'],
  outfile: 'app.js',
  format: 'iife',
  bundle: true,
  minify: true,
  target: 'es2022',
  banner: { js: '/* Three.js MIT license · see THREE-LICENSE.txt */' },
});
// Normalize trailing indentation in bundled shader strings for source control.
import { readFileSync, writeFileSync } from 'node:fs';
const bundle = new URL('./app.js', import.meta.url);
writeFileSync(bundle, readFileSync(bundle, 'utf8').replace(/[ \t]+$/gm, ''));

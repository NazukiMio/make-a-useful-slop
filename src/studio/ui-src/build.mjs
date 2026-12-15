import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import esbuild from 'esbuild';

const here = dirname(fileURLToPath(import.meta.url));
const outHtml = resolve(here, '..', 'studio.html');

const minifyShellPlugin = {
  name: 'maus-minify-shell',
  setup(build) {
    build.onLoad({ filter: /kits[\\/]workshop[\\/]shell\.js$/ }, (args) => {
      const raw = readFileSync(args.path, 'utf8');
      const m = raw.match(/export const SHELL = (".*");\s*$/s);
      if (!m) return null;
      const htmlText = JSON.parse(m[1]);
      const compact = htmlText.replace(/<!--[\s\S]*?-->/g, '').replace(/\s*\n\s*/g, ' ').trim();
      return { contents: `export const SHELL = ${JSON.stringify(compact)};\n`, loader: 'js' };
    });
  },
};

const result = await esbuild.build({
  entryPoints: [resolve(here, 'main.js')],
  bundle: true,
  write: false,
  format: 'esm',
  platform: 'browser',
  target: ['es2022'],
  minify: true,
  legalComments: 'none',
  plugins: [minifyShellPlugin],
});

const jsBundle = result.outputFiles[0].text;
const cssRaw = readFileSync(resolve(here, 'kits', 'workshop', 'styles.css'), 'utf8');
// studio.html is marked linguist-generated in .gitattributes, so ui-check reads the CSS source, not this output.
const cssResult = await esbuild.transform(cssRaw, { loader: 'css', minify: true });

if (/<\/\s*style\b/i.test(cssResult.code) || /<\/\s*script\b/i.test(jsBundle)) {
  throw new Error('Refusing unsafe closing tag inside bundled CSS/JS.');
}

const template = readFileSync(resolve(here, 'template.html'), 'utf8');
const html = template
  .replace('/* __MAUS_INLINE_CSS__ */', () => cssResult.code.trim())
  .replace('/* __MAUS_INLINE_JS__ */', () => jsBundle.trim());

writeFileSync(outHtml, html, 'utf8');
const kb = (Buffer.byteLength(html, 'utf8') / 1024).toFixed(1);
console.log(`[maus-studio-ui] Built ${outHtml} (${kb} KiB)`);

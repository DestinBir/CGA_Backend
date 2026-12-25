// Copies browser libraries from node_modules into static/vendor so Django serves them itself.
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const from = (p) => path.join(root, 'node_modules', p);
const to = (p) => path.join(root, 'static', 'vendor', p);
const files = {
  'htmx.min.js': 'htmx.org/dist/htmx.min.js',
  'alpine.min.js': 'alpinejs/dist/cdn.min.js',
  'chart.umd.js': 'chart.js/dist/chart.umd.min.js',
  'fonts/outfit.woff2': '@fontsource-variable/outfit/files/outfit-latin-wght-normal.woff2',
  'fonts/plus-jakarta-sans.woff2': '@fontsource-variable/plus-jakarta-sans/files/plus-jakarta-sans-latin-wght-normal.woff2',
  'fontawesome/css/all.min.css': '@fortawesome/fontawesome-free/css/all.min.css',
};
for (const name of ['fa-brands-400', 'fa-regular-400', 'fa-solid-900', 'fa-v4compatibility']) {
  files[`fontawesome/webfonts/${name}.woff2`] = `@fortawesome/fontawesome-free/webfonts/${name}.woff2`;
}
for (const [target, source] of Object.entries(files)) {
  fs.mkdirSync(path.dirname(to(target)), { recursive: true });
  let data = fs.readFileSync(from(source));
  // The .ttf fallbacks and source maps are not vendored; drop references so collectstatic can hash the rest.
  if (target.endsWith('.css')) data = data.toString().replace(/,url\([^)]*\.ttf\) format\("truetype"\)/g, '');
  if (target.endsWith('.js')) data = data.toString().replace(/\n?\/\/# sourceMappingURL=.*$/m, '');
  fs.writeFileSync(to(target), data);
}
console.log(`${Object.keys(files).length} files copied to static/vendor`);

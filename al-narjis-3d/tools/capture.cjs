// Headless capture tool for the Al Narjis 3D model.
// Serves ../index.html locally, maps the jsDelivr CDN to a local node_modules folder,
// then takes screenshots, path-traced renders, and exports the model as GLB.
//
// Usage:
//   LIB_DIR=/path/to/node_modules node tools/capture.cjs shots      # real-time screenshots
//   LIB_DIR=... node tools/capture.cjs pt 256 [view] [light]         # path-traced render
//   LIB_DIR=... node tools/capture.cjs glb                           # export model.glb + scene.json
//   LIB_DIR=... node tools/capture.cjs ui                            # screenshot with the UI panel
// Output goes to OUT_DIR (default: ./out).
const { chromium } = require('playwright');
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const LIB = process.env.LIB_DIR;
const OUT = path.resolve(process.env.OUT_DIR || path.join(ROOT, 'out'));
const W = +(process.env.W || 1600), H = +(process.env.H || 900);
fs.mkdirSync(OUT, { recursive: true });
const MIME = { '.html': 'text/html', '.js': 'application/javascript', '.jpg': 'image/jpeg', '.png': 'image/png', '.json': 'application/json' };

(async () => {
  const [, , cmd = 'shots', ...args] = process.argv;
  const server = http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split('?')[0]); if (p === '/') p = '/index.html';
    fs.readFile(path.join(ROOT, p), (e, d) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' }); res.end(d); });
  }).listen(0);
  const port = server.address().port;
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await page.route('https://cdn.jsdelivr.net/npm/**', route => {
    const u = new URL(route.request().url());
    const m = u.pathname.match(/^\/npm\/((?:@[^/]+\/)?[^@/]+)@[^/]+\/(.*)$/);
    const f = m && path.join(LIB, m[1], m[2]);
    if (!f || !fs.existsSync(f)) { console.log('[missing]', u.pathname); return route.abort(); }
    route.fulfill({ path: f, contentType: 'application/javascript' });
  });
  await page.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  await page.route('https://fonts.gstatic.com/**', r => r.abort());
  page.on('console', m => { if (m.type() !== 'debug') console.log('[page]', m.type(), m.text().slice(0, 300)); });
  page.on('pageerror', e => console.log('[pageerror]', e.message));

  const t0 = Date.now();
  await page.goto(`http://localhost:${port}/index.html`);
  await page.waitForFunction(() => window.__app && window.__app.ready, null, { timeout: 300000 });
  console.log('ready in', ((Date.now() - t0) / 1000).toFixed(1), 's');
  const clean = () => page.addStyleTag({ content: '.panel,.titleblock{display:none!important}' });
  const settle = (ms = 2500) => page.waitForTimeout(ms);

  if (cmd === 'shots') {
    await clean(); await page.evaluate(() => window.__app.setDims(false));
    const list = (args[0] || 'hero:day,lounge:day,corner:day,hero:eve,plan:day').split(',');
    for (const item of list) {
      const [view, light] = item.split(':');
      await page.evaluate(([v, l]) => { window.__app.setLight(l); window.__app.setView(v); window.__app.setDims(v === 'plan'); }, [view, light]);
      await settle();
      const f = path.join(OUT, `rt-${view}-${light}.png`); await page.screenshot({ path: f, timeout: 300000 }); console.log('saved', f);
    }
  } else if (cmd === 'ui') {
    await settle(3000); await page.screenshot({ path: path.join(OUT, `ui-${W}.png`), timeout: 300000 }); console.log('saved ui');
  } else if (cmd === 'pt') {
    const n = +(args[0] || 64), view = args[1] || 'hero', light = args[2] || 'day';
    await clean(); await page.evaluate(([v, l, n]) => { window.__app.setDims(false); window.__app.setLight(l); window.__app.setView(v); window.__app.setMaxSamples(n); }, [view, light, n]);
    await page.evaluate(() => window.__app.setMode('pt'));
    let last = -1, t1 = Date.now();
    while (true) {
      const s = await page.evaluate(() => window.__app.samples());
      if (Math.floor(s) !== last && Math.floor(s) % 8 === 0) { console.log('samples', s.toFixed(1), ((Date.now() - t1) / 1000).toFixed(0) + 's'); last = Math.floor(s); }
      if (s >= n) break;
      if ((Date.now() - t1) % 20000 < 1000) console.log('status:', await page.evaluate(() => document.getElementById('status').textContent), ((Date.now() - t1) / 1000).toFixed(0) + 's');
      await page.waitForTimeout(1000);
      if (Date.now() - t1 > 40 * 60 * 1000) { console.log('timeout'); break; }
    }
    await settle(800);
    const f = path.join(OUT, `pt-${view}-${light}-${n}.png`); await page.screenshot({ path: f, timeout: 300000 }); console.log('saved', f, ((Date.now() - t1) / 1000).toFixed(0) + 's');
  } else if (cmd === 'diag') { // path tracer scene stats for a furniture set
    await page.evaluate(m => window.__app.setFurniture(m), args[0] || 'real');
    await page.evaluate(() => window.__app.setMode('pt'));
    console.log('diag', args[0] || 'real', JSON.stringify(await page.evaluate(() => {
      const { pathTracer: pt, sun, scene } = window.__app.debug(); const u = pt._pathTracer.material.uniforms;
      let meshes = 0, tris = 0; scene.traverse(o => { if (o.isMesh) { let v = true, q = o; while (q) { if (!q.visible) v = false; q = q.parent; } if (v) { meshes++; tris += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3; } } });
      return { lights: u.lights.value.count, envIntensity: u.environmentIntensity.value, textures: u.textures.value.image?.depth, visibleMeshes: meshes, tris: Math.round(tris), sun: { intensity: sun.intensity, visible: sun.visible } };
    })));
  } else if (cmd === 'glb') {
    const b64 = await page.evaluate(() => window.__app.exportGLB());
    fs.writeFileSync(path.join(OUT, 'living-area.glb'), Buffer.from(b64, 'base64'));
    fs.writeFileSync(path.join(OUT, 'scene.json'), JSON.stringify(await page.evaluate(() => window.__app.spec()), null, 2));
    console.log('saved glb', (Buffer.from(b64, 'base64').length / 1e6).toFixed(1), 'MB');
  }
  await browser.close(); server.close();
})().catch(e => { console.error(e); process.exit(1); });

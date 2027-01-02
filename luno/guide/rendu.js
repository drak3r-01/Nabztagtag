// Les images du livre, prises dans la vue 3D elle-même : node rendu.js [motif]
// Il faut Playwright. THREE=chemin/three.min.js si cdn.jsdelivr.net est inaccessible.
const {chromium} = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
const sim = path.join(__dirname, '../simulation/'), out = path.join(__dirname, 'images/'), only = new RegExp(process.argv[2] || '.');
fs.mkdirSync(out, {recursive: true});
const server = http.createServer((q, r) => { const f = sim + (q.url === '/' ? 'index.html' : path.basename(q.url)); fs.existsSync(f) ? r.end(fs.readFileSync(f)) : (r.writeHead(404), r.end()); }).listen(0);
(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']}), p = await b.newPage({viewport: {width: 800, height: 600}, deviceScaleFactor: 2, colorScheme: 'light'});
  p.on('pageerror', e => { console.error(e.message), process.exitCode = 1; });
  if (process.env.THREE) await p.route('**/three.min.js', r => r.fulfill({path: process.env.THREE, contentType: 'text/javascript'}));
  await p.route('**fonts.googleapis**', r => r.abort());
  await p.goto(`http://localhost:${server.address().port}/`), await p.waitForFunction(() => !document.getElementById('wait'));
  await p.addStyleTag({content: 'main{display:block!important}#stage{height:100vh!important;background:#f8eee6!important}.panel,header,#mute,#say{display:none!important}'});
  const shot = async (name, w, h, fn, arg) => {
    if (!only.test(name)) return;
    await p.setViewportSize({width: w, height: h}), await p.evaluate(fn, arg);
    await p.evaluate(() => { for (let i = 0; i < 3; i++) luno.step(0); luno.settle(); return new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))); });
    await p.screenshot({path: out + name + '.jpg', type: 'jpeg', quality: 84}), console.log(name);
  };
  const steps = await p.evaluate(() => luno.data.etapes.length), step = ([n, tau, eyes]) => { luno.o.yeux = eyes, luno.o.vue = 'montage', luno.goStep(n), luno.tau = tau; if (tau === n) luno.step(0), luno.frame(); };
  for (let n = 1; n <= steps; n++) await shot(`etape-${n}`, 800, 620, step, [n, n - 1, '2']), await shot(`etape-${n}-fini`, 400, 400, step, [n, n, '2']);
  for (const eyes of ['1', '0']) await shot(`etape-18-yeux-${eyes}`, 800, 620, step, [18, 17, eyes]);
  await p.evaluate(() => { luno.o.yeux = '2', luno.act('repos'); });
  const pins = {}, keys = await p.evaluate(() => Object.entries(luno.data.formes).map(([k, f]) => [k, !!f.taille]));
  for (const [k, part] of keys) if (!k.startsWith('collier') || k === 'collier-esp-31') {
    const name = (part ? 'composant-' : 'piece-') + k;
    for (const [end, w, h, view] of [['', 480, 400], ...(k === 'ecran' ? [['-dos', 480, 400, {yaw: Math.PI, pitch: -.8}]] : k === 'esp32' ? [['-plan', 480, 900, {yaw: 0, pitch: 1.55}]] : [])]) {
      await shot(name + end, w, h, ([k, view]) => { luno.o.vue = 'montage', luno.only(k), luno.cam.to = null, Object.assign(luno.cam, luno.angle(k), view); }, [k, view]);
      if (only.test(name) && part) pins[k + end] = await p.evaluate(([k, flat]) => luno.data.formes[k].broches.map(([n, x, y, z]) => [n, ...luno.project([x, y, flat ? 1.6 : z])]), [k, end === '-plan']);   // à plat : au ras du circuit, pas au bout des broches
    }
  }
  if (Object.keys(pins).length) fs.writeFileSync(out + 'broches.json', JSON.stringify({...(fs.existsSync(out + 'broches.json') ? JSON.parse(fs.readFileSync(out + 'broches.json')) : {}), ...pins}, (k, v) => typeof v === 'number' ? +v.toFixed(4) : v));
  await p.evaluate(() => luno.only());
  const pose = ([view, yaw, pitch, act]) => { luno.o.vue = view, luno.apply(), luno.act(act || 'repos'), Object.assign(luno.cam, {yaw, pitch, zoom: view === 'demonte' ? 1.5 : 1, to: null}), luno.tau = view === 'demonte' ? 0 : 25; for (let i = 0; i < (act ? 70 : 40); i++) luno.step(.05); };
  await shot('../../images/luno', 900, 700, pose, ['fini', .5, .16]), await shot('../../images/eclate', 1000, 680, pose, ['demonte', .5, .2]), await shot('../../images/dedans', 900, 700, pose, ['transparent', -.65, .16]), await shot('../../images/danse', 900, 700, pose, ['fini', -.4, .16, 'danse']), await shot('couverture', 800, 900, pose, ['fini', .5, .1, 'message']);
  await b.close(), server.close();
})();

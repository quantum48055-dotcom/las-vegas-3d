// UI check (loop 25): real clicks, keys and drags in headless Chrome. Prints UI_JSON {checks: {...}, ...}.
// Usage: node eval/ui_check.cjs <chrome-path> [outdir]
const fs = require('fs');
const path = require('path');
const { ROOT, openBrowser } = require('./browser.cjs');
const OUT = process.argv[3] || path.join(ROOT, 'state', 'previews', 'latest');

const dist = (a, b) => Math.hypot(...a.map((x, i) => x - b[i]));

(async () => {
  const b = await openBrowser(process.argv[2], { width: 800, height: 450 });
  const page = await b.newPage();
  page.setDefaultTimeout(150000);
  await page.goto(b.base + '/');
  await page.waitForFunction(() => window.__metrics && window.__metrics.done && window.__metrics.trafficLanes, null, { timeout: 120000 });
  const state = () => page.evaluate(() => ({ ...window.__lv.view(), tour: window.__lv.tour(), time: window.__lv.time(), flying: window.__lv.flying(), card: !document.getElementById('card').hidden,
    title: document.querySelector('#card .title').textContent, label: document.getElementById('todLabel').textContent }));
  const checks = {}, info = {};
  const start = await state();
  // Place marker: a visible one opens its card; Fly here glides there (in between at half time, there at the end).
  const spot = await page.evaluate(() => { const e = [...document.querySelectorAll('.spot')].find((x) => !x.hidden); const r = e.getBoundingClientRect(); return { id: e.dataset.id, x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
  await page.mouse.click(spot.x, spot.y);
  checks.marker_opens_card = (await state()).card;
  await page.click('#card .fly');
  const path3 = [];
  for (let k = 0; k < 500; k += 1) { const s = await state(); path3.push(s.pos); if (!s.flying) break; await page.waitForTimeout(150); }
  const want = await page.evaluate(async (id) => (await (await fetch('tiles/manifest.json')).json()).hotspots.find((h) => h.id === id).view, spot.id);
  const end = await state();
  checks.fly_arrives = dist(end.pos, want.pos) < 0.5 && dist(end.target, want.target) < 0.5;
  checks.fly_glides = path3.some((p) => dist(p, start.pos) > 30 && dist(p, want.pos) > 30);
  info.fly_samples = path3.length;
  await page.keyboard.press('Escape');
  checks.escape_closes_card = !(await state()).card;
  // Time of day: dragging the slider to its right end is night.
  const tod = await page.locator('#tod').boundingBox();
  await page.mouse.move(tod.x + 4, tod.y + tod.height / 2); await page.mouse.down(); await page.mouse.move(tod.x + tod.width - 2, tod.y + tod.height / 2, { steps: 5 }); await page.mouse.up();
  const night = await state();
  checks.time_slider = night.time > 0.97 && night.label === 'Night';
  // Tour: plays, moves, pauses in place, scrubs.
  await page.click('#tour');
  await page.waitForFunction(() => window.__lv.tour().u > 0.0002);
  const t1 = await state();
  await page.waitForFunction((u) => window.__lv.tour().u > u + 0.001, t1.tour.u);
  const t2 = await state();
  checks.tour_plays = t1.tour.on && t2.tour.u > t1.tour.u && dist(t1.pos, t2.pos) > 5;
  await page.click('#tour');
  const t3 = await state();
  await page.waitForTimeout(500);
  const t4 = await state();
  checks.tour_pauses = !t3.tour.on && dist(t3.pos, t4.pos) < 0.5;
  const bar = await page.locator('#tourpos').boundingBox();
  await page.mouse.click(bar.x + bar.width * 0.5, bar.y + bar.height / 2);
  const t5 = await state();
  checks.tour_scrubs = Math.abs(t5.tour.u - 0.5) < 0.04 && dist(t5.pos, t4.pos) > 100;
  // Keyboard: T toggles the tour, 1 flies to the first view.
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.press('t');
  checks.key_t = (await state()).tour.on;
  await page.keyboard.press('1');
  checks.key_1 = !(await state()).tour.on && (await state()).flying;
  await page.waitForFunction(() => !window.__lv.flying());
  // Dragging the city orbits it.
  const o1 = await state();
  await page.mouse.move(600, 150); await page.mouse.down(); await page.mouse.move(470, 140, { steps: 6 }); await page.mouse.up();
  await page.waitForTimeout(600);
  checks.drag_orbits = dist((await state()).pos, o1.pos) > 5;
  // Places list.
  await page.locator('#places button').nth(1).click();
  const p1 = await state();
  checks.places_list = p1.card && p1.title.length > 0 && p1.flying;
  await page.waitForFunction(() => !window.__lv.flying());
  await page.evaluate(() => window.__stream.settle());
  await page.screenshot({ path: path.join(OUT, 'ui_desktop.png') });
  // The water show moves while the page runs, and the lake mirrors it.
  await page.evaluate(() => window.__setCamera('lake_night'));
  await page.evaluate(() => window.__lv.resume());
  const jets = () => page.evaluate(() => [...window.__lv.scene.getObjectByName('fountain').geometry.attributes[window.__metrics.backend === 'WebGPU' ? 'aMove' : 'aHeight'].array]);
  const j0 = await jets();
  await page.waitForFunction((a) => { const h = window.__lv.scene.getObjectByName('fountain').geometry.attributes[window.__metrics.backend === 'WebGPU' ? 'aMove' : 'aHeight'].array; return a.some((x, i) => Math.abs(x - h[i]) > 1); }, j0, { timeout: 30000 }).catch(() => {});  // a few frames, however slow
  const j1 = await jets();
  info.jets_moved_m = +(j0.reduce((s, x, i) => s + Math.abs(x - j1[i]), 0) / j0.length).toFixed(2);
  checks.show_moves = info.jets_moved_m > 0.2 && await page.evaluate(() => window.__lv.scene.getObjectByName('lake').visible);
  // Links: the copied address brings back the same view, time and place after going elsewhere (loop 38).
  await page.evaluate(() => { document.getElementById('link').click(); });
  await page.waitForFunction(() => window.location.hash.startsWith('#at='));
  const l0 = await state(), hash = await page.evaluate(() => window.location.hash);
  await page.evaluate(() => { window.location.hash = 'view=day_aerial'; });
  await page.waitForFunction(() => window.__lv.time() === 0);
  const l1 = await state();
  await page.evaluate((h) => { window.location.hash = h; }, hash);
  await page.waitForFunction(() => window.__lv.time() > 0.9);
  const l2 = await state();
  checks.link_restores = dist(l1.pos, l0.pos) > 100 && dist(l2.pos, l0.pos) < 0.2 && Math.abs(l2.time - l0.time) < 0.001;
  // Keyboard on the picture: an arrow turns the view, the camera stays above the ground however far it is pushed down.
  await page.evaluate(() => { window.location.hash = 'view=golden_strip'; });
  await page.waitForFunction(() => Math.abs(window.__lv.time() - 0.5) < 0.01);
  await page.evaluate(() => window.__stream.settle());
  await page.focus('canvas');
  const k0 = await state();
  await page.keyboard.press('ArrowLeft');
  const k1 = await state();
  for (let k = 0; k < 40; k += 1) await page.keyboard.press('ArrowDown');
  await page.waitForTimeout(1500);
  const k2 = await state();
  info.lowest_camera_m = +k2.pos[1].toFixed(1);
  checks.key_arrows = dist(k0.pos, k1.pos) > 5 && k2.pos[1] < k0.pos[1] && k2.pos[1] > 0;
  await page.keyboard.press('+');
  const k3 = await state();
  checks.key_zoom = dist(k3.pos, k3.target) < 0.95 * dist(k2.pos, k2.target);
  // Reduced motion: a view button cuts straight to its view, no glide.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.locator('#cams button').first().click();
  const k4 = await state();
  checks.reduced_motion_cuts = !k4.flying && dist(k4.pos, k3.pos) > 100;
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.evaluate(() => { window.location.hash = 'view=night_high_aerial'; });
  checks.loading_gone = await page.evaluate(() => getComputedStyle(document.getElementById('loading')).visibility === 'hidden' && document.getElementById('loadbar').getAttribute('aria-valuenow') === '100');
  // Panorama (loop 39): opens from its place, shows the same scene in the same direction as the live city, and closes back to the earlier view.
  await page.waitForFunction(() => !window.__lv.flying() && Math.abs(window.__lv.view().pos[0] - 1490.6) < 1);  // the link has moved the camera to night_high_aerial
  const v0 = await state();
  await page.evaluate(() => { window.__hotspots.open('strat_tower'); document.querySelector('#card .pano').click(); });
  await page.waitForFunction(() => window.__lv.pano().id && window.__lv.pano().fade >= 1);
  await page.screenshot({ path: path.join(OUT, 'ui_pano.png') });
  await page.evaluate(() => window.__stream.settle());
  const look = (fade) => page.evaluate((v) => { window.__lv.renderer.setAnimationLoop(null); window.__lv.setPano(v); window.__lv.draw(); const c = window.__lv.renderer.domElement, k = document.createElement('canvas'); k.width = 48; k.height = 27; const g = k.getContext('2d'); g.drawImage(c, 0, 0, 48, 27); const d = g.getImageData(0, 0, 48, 27).data; return Array.from({ length: 48 * 27 }, (_, i) => d[i * 4] + d[i * 4 + 1] + d[i * 4 + 2]); }, fade);
  const still = await look(1), live = await look(0);
  const corr = (a, c) => { const m = (x) => x.reduce((s, v) => s + v, 0) / x.length, p = m(a), q = m(c); let u = 0, v = 0, w = 0; a.forEach((x, i) => { u += (x - p) * (c[i] - q); v += (x - p) ** 2; w += (c[i] - q) ** 2; }); return u / Math.sqrt(v * w); };
  const flipped = live.map((_, i) => live[Math.floor(i / 48) * 48 + 47 - (i % 48)]);
  info.pano = { like_live: +corr(still, live).toFixed(3), like_mirrored: +corr(still, flipped).toFixed(3) };
  checks.pano_opens = info.pano.like_live > 0.6 && info.pano.like_live > info.pano.like_mirrored;
  await page.evaluate(() => { window.__lv.setPano(1); window.__lv.resume(); document.querySelector('#card .pano').click(); });
  const v1 = await state();
  checks.pano_closes = await page.evaluate(() => window.__lv.pano().id === null) && dist(v1.pos, v0.pos) < 0.5;
  await page.keyboard.press('Escape');
  // The panel folds away and comes back.
  await page.click('#fold');
  const folded = await page.evaluate(() => document.getElementById('tod').offsetParent === null);
  await page.screenshot({ path: path.join(OUT, 'ui_folded.png') });
  await page.click('#fold');
  checks.panel_folds = folded && await page.evaluate(() => document.getElementById('tod').offsetParent !== null);
  // Crossfade: half faded lies between the far city and the detailed tiles, and differs from both.
  const shot = async (v) => { await page.evaluate((x) => { window.__lv.renderer.setAnimationLoop(null); window.__lv.setFade(x); }, v);
    return page.evaluate(() => { window.__lv.draw(); const c = window.__lv.renderer.domElement, k = document.createElement('canvas'); k.width = 240; k.height = 135; const g = k.getContext('2d'); g.drawImage(c, 0, 0, 240, 135); return [...g.getImageData(0, 0, 240, 135).data]; }); };
  const f0 = await shot(0), f5 = await shot(0.5), f1 = await shot(1);
  const diff = (a, c) => a.reduce((s, x, i) => s + Math.abs(x - c[i]), 0) / a.length;
  info.crossfade = { far_to_half: +diff(f0, f5).toFixed(2), half_to_tile: +diff(f5, f1).toFixed(2), far_to_tile: +diff(f0, f1).toFixed(2) };
  checks.lod_crossfade = info.crossfade.far_to_tile > 0.5 && info.crossfade.far_to_half < info.crossfade.far_to_tile && info.crossfade.half_to_tile < info.crossfade.far_to_tile;
  // Phone size: every control stays on screen.
  await page.evaluate(() => window.__lv.resume());
  await page.setViewportSize({ width: 390, height: 780 });
  await page.waitForTimeout(400);
  checks.phone_fits = await page.evaluate(() => ['ui', 'card', 'tour', 'tod', 'tourpos'].every((id) => { const r = document.getElementById(id).getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1 && r.top >= 0; }));
  await page.screenshot({ path: path.join(OUT, 'ui_phone.png') });
  info.cpu_ms_per_frame = +(await page.evaluate(() => window.__metrics.cpuMs)).toFixed(2);
  info.errors = [...b.errors];
  // Without the city's files the page says so and offers a second try (its own errors are the point here).
  const bare = await b.newPage();
  await bare.route('**/tiles/manifest.json', (r) => r.fulfill({ status: 404 }));
  await page.evaluate(() => window.__lv.renderer.setAnimationLoop(null));  // the first page rests meanwhile
  await bare.goto(b.base + '/', { timeout: 120000 });
  await bare.waitForFunction(() => !document.getElementById('retry').hidden, null, { timeout: 60000 }).catch(() => {});
  checks.error_offers_retry = await bare.evaluate(() => /did not load/.test(document.getElementById('loadtext').textContent) && document.getElementById('retry').offsetParent !== null);
  console.log('UI_JSON ' + JSON.stringify({ pass: Object.values(checks).every(Boolean) && !info.errors.length, checks, ...info }));
  await b.close();
})().catch((e) => { console.log('UI_JSON ' + JSON.stringify({ pass: false, error: String(e).slice(0, 300), at: (String(e.stack).match(/ui_check.cjs:\d+/) || [])[0] })); process.exit(1); });

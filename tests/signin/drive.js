const { chromium } = require('playwright');
(async () => {
  const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) process.exitCode = 1; };
  let browser;
  for (let i = 0; i < 40 && !browser; i++) { try { browser = await chromium.connectOverCDP('http://127.0.0.1:9333'); } catch (e) { await new Promise(r => setTimeout(r, 500)); } }
  ok(!!browser, 'the real sign-in window started (Electron)');
  const ctx = browser.contexts()[0];
  let page = ctx.pages()[0];
  for (let i = 0; i < 20 && !(page && page.url().includes('fake.html')); i++) { await new Promise(r => setTimeout(r, 300)); page = ctx.pages()[0]; }
  ok(page.url().includes('fake.html'), 'it opened the sign-in page: ' + page.url());
  await page.waitForFunction(() => window.__gfnOsk, null, { timeout: 8000 });
  ok(true, 'the controller and keyboard script is in the page');
  const ua = await page.evaluate(() => navigator.userAgent);
  ok(/^Mozilla\/5.0 \(X11; Linux x86_64\) AppleWebKit\/537.36 \(KHTML, like Gecko\) Chrome\/[0-9.]+ Safari\/537.36$/.test(ua), 'it looks like plain Chrome: ' + ua);
  const vp = await page.evaluate(() => [innerWidth, innerHeight]);
  ok(vp[0] >= 1900, 'fullscreen: ' + vp.join('x'));
  // a simulated controller
  await page.evaluate(() => {
    const pad = { id: 'fake', index: 0, connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })) };
    window.__pad = pad; navigator.getGamepads = () => [pad];
  });
  const tap = async (i) => { await page.evaluate((b) => { window.__pad.buttons[b].pressed = true; }, i); await page.waitForTimeout(80); try { await page.evaluate((b) => { window.__pad.buttons[b].pressed = false; }, i); } catch (e) { /* the page moved on */ } await page.waitForTimeout(80); };
  const st = () => page.evaluate(() => ({ open: window.__gfnOsk.isOpen, t: window.__gfnOsk.target && window.__gfnOsk.target.id, key: window.__gfnOsk.grid[window.__gfnOsk.r][window.__gfnOsk.c], email: document.getElementById('email').value, pw: document.getElementById('pw').value }));
  let s = await st();
  ok(s.open && s.t === 'email', 'the keyboard opened on the email box by itself');
  // type "me" : row1 'q w e r t y u i o p' -> e is col 2; m is row3 col6
  await tap(15); await tap(15); await tap(0);             // e (from q: w, e)
  await tap(13); await tap(13); for (let i = 0; i < 4; i++) await tap(15); await tap(0);  // row3: z..m
  s = await st(); ok(s.email === 'em' || s.email.length === 2, 'typed with the controller: ' + s.email);
  await page.screenshot({ path: 'signin-window-real.png' });
  await page.evaluate(() => { const e = document.getElementById('email'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, 'me@example.com'); });
  await tap(9);                                             // Done -> password
  s = await st(); ok(s.t === 'pw', 'Done moved to the password box');
  await tap(0); await tap(0);
  require('fs').rmSync('/tmp/callback-hit.txt', { force: true });
  await tap(9);                                             // Done -> sign in -> hand-back to "NVIDIA's app"
  await new Promise(r => setTimeout(r, 1500));
  ok(require('fs').existsSync('/tmp/callback-hit.txt'), 'the sign-in reached NVIDIA\'s app (localhost): ' + (require('fs').existsSync('/tmp/callback-hit.txt') ? require('fs').readFileSync('/tmp/callback-hit.txt', 'utf8').trim() : ''));
  await new Promise(r => setTimeout(r, 3500));
  let alive = true; try { await browser.contexts()[0].pages()[0].evaluate(() => 1); } catch (e) { alive = false; }
  ok(!alive, 'the window closed itself after the sign-in');
  try { await browser.close(); } catch (e) {}
})();

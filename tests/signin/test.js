const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  const logs = [];
  page.on('console', (m) => { logs.push(m.text()); if (m.text().startsWith('DONE')) console.log(m.text()); });
  // a fake controller the test presses
  await page.addInitScript(() => {
    const pad = { id: 'fake', index: 0, connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })) };
    window.__pad = pad;
    navigator.getGamepads = () => [pad];
  });
  await page.goto('file://' + path.resolve('page.html'));
  await page.addScriptTag({ path: '../../system/add-ons/gfn/signin-app/signin-page.js' });
  const tap = async (...btns) => {
    await page.evaluate((b) => b.forEach((i) => { window.__pad.buttons[i].pressed = true; }), btns);
    await page.waitForTimeout(60);
    await page.evaluate((b) => b.forEach((i) => { window.__pad.buttons[i].pressed = false; }), btns);
    await page.waitForTimeout(60);
  };
  const st = () => page.evaluate(() => ({ open: window.__gfnOsk.isOpen, key: window.__gfnOsk.grid[window.__gfnOsk.r] && window.__gfnOsk.grid[window.__gfnOsk.r][window.__gfnOsk.c], target: window.__gfnOsk.target && window.__gfnOsk.target.id, email: document.getElementById('email').value, pw: document.getElementById('pw').value, typed: window.typed, focus: document.activeElement && document.activeElement.id }));
  await page.waitForTimeout(300);
  const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) process.exitCode = 1; };
  let s = await st();
  ok(s.open && s.target === 'email', 'keyboard opens by itself on the email box');
  ok(s.key === 'q', 'starts on q (row 2)');
  // type "Ab": Y (capitals), right x? -> navigate to 'a' : row 2 col 0
  await tap(13); s = await st(); ok(s.key === 'a', 'D-pad down moves to a');
  await tap(3); await tap(0); s = await st(); ok(s.email === 'A', 'Y then A types a capital A');
  await tap(0); s = await st(); ok(s.email === 'Aa', 'capitals turn off after one letter');
  await tap(2); s = await st(); ok(s.email === 'A', 'X deletes');
  // to "@" : row 2 last key
  await tap(14); s = await st(); ok(s.key === '@', 'D-pad left wraps to @');
  await tap(0);
  // bottom row: .com
  await tap(13); await tap(13); s = await st(); ok(s.key && s.key.length, 'on the bottom row: ' + s.key);
  // find .com by moving right until it
  for (let i = 0; i < 6 && (await st()).key !== '.com'; i++) await tap(15);
  await tap(0); s = await st(); ok(s.email === 'A@.com', '.com key: ' + s.email);
  ok(s.typed.email === 'A@.com', 'the page saw the typing (input events): ' + s.typed.email);
  // symbols with RB
  await tap(5); s = await st(); ok(await page.evaluate(() => window.__gfnOsk.layout) === 'symbols', 'RB: symbols');
  await tap(5);
  // Menu: Done -> next box (password)
  await tap(9); s = await st(); ok(s.open && s.target === 'pw', 'Menu (Done) goes on to the password box with the keyboard');
  await tap(0); await tap(0); s = await st(); ok(s.pw === 'qq', 'types into the password: ' + s.pw);
  const peek = await page.evaluate(() => document.querySelector('[data-gfn=osk] .peek').textContent);
  ok(peek === '••', 'password shown as dots on the keyboard: ' + peek);
  await page.screenshot({ path: 'signin-keyboard.png' });
  // Done on the last box: submits the form
  await page.evaluate(() => { const e = document.getElementById('email'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, 'me@example.com'); });
  await tap(9); await page.waitForTimeout(100);
  ok(await page.evaluate(() => window.submitted === true), 'Menu (Done) on the last box signs in (submits)');
  s = await st(); ok(!s.open, 'the keyboard closed after submitting');
  // page navigation: D-pad down to the links, A presses
  await tap(13); await tap(13);
  const f1 = await page.evaluate(() => document.querySelector('[data-gfn-focus]') && document.querySelector('[data-gfn-focus]').id);
  ok(['forgot', 'google', 'next'].includes(f1), 'D-pad moves on the page: ' + f1);
  // go to google button
  for (let i = 0; i < 4 && (await page.evaluate(() => document.querySelector('[data-gfn-focus]').id)) !== 'google'; i++) await tap(15);
  await tap(0);
  ok(await page.evaluate(() => window.googleClicked === true), 'A presses a button (Continue with Google)');
  // B closes keyboard when open: open on email by D-pad up + A
  for (let i = 0; i < 6 && (await page.evaluate(() => document.querySelector('[data-gfn-focus]').id)) !== 'email'; i++) await tap(12);
  await tap(0); s = await st(); ok(s.open && s.target === 'email', 'A on a box opens the keyboard');
  await tap(1); s = await st(); ok(!s.open, 'B closes the keyboard');
  // hold View + Menu -> close message
  await page.evaluate(() => { window.__pad.buttons[8].pressed = true; window.__pad.buttons[9].pressed = true; });
  await page.waitForTimeout(1800);
  await page.evaluate(() => { window.__pad.buttons[8].pressed = false; window.__pad.buttons[9].pressed = false; });
  ok(logs.includes('GFN_SIGNIN:close'), 'holding View + Menu asks to close the window');
  // a short View+Menu press doesn't
  logs.length = 0; await tap(8, 9); await page.waitForTimeout(300);
  ok(!logs.includes('GFN_SIGNIN:close'), 'a short View + Menu press does not close');
  await browser.close();
})();

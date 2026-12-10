// Drives the app (app/) against a stand-in GeForce NOW site with a pretend controller.
// Run: python3 server.py 8765 /tmp/gfn-posts.log &  then  xvfb-run node test.js
// GFN_TEST_ELECTRON: an Electron whose resources/app is a link to system/add-ons/gfn/app.
const { _electron: electron } = require(process.env.PLAYWRIGHT || 'playwright');
const fs = require('fs');
const H = '/tmp/gfnhome';
fs.mkdirSync(H, { recursive: true });
fs.writeFileSync(H + '/config.json', JSON.stringify({ stream_resolution: '1440p', stream_fps: '120' }));
(async () => {
  const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) process.exitCode = 1; };
  const app = await electron.launch({
    executablePath: process.env.GFN_TEST_ELECTRON || '/tmp/rt/electron',
    args: ['--no-sandbox', ...(process.env.GAME ? ['--gfn-game=' + process.env.GAME] : [])],
    env: Object.assign({}, process.env, { GFN_HOME: H, GFN_APP_LOG: H + '/gfn.log', GFN_TEST_HOST: '127.0.0.1:8765', GFN_TEST_HOMEPAGE: 'http://127.0.0.1:8765/mall/', GFN_TEST_PAD: '1' }),
  });
  const page = await app.firstWindow();
  await page.waitForLoadState('domcontentloaded');
  await page.waitForTimeout(1200);
  const pad = async (...b) => { await page.evaluate(b => window.postMessage({ __gfnTestPad: b }, '*'), b); await page.waitForTimeout(90); await page.evaluate(() => window.postMessage({ __gfnTestPad: [] }, '*')); await page.waitForTimeout(150); };
  const focused = () => page.evaluate(() => { const e = document.querySelector('[data-gfn-focus]'); return e ? (e.innerText || e.id || e.tagName).trim() : null; });
  if (process.env.GAME === '100777') {
    // GeForce NOW sends both ways straight back home (what happened with Enlisted)
    let closed = false; app.on('close', () => { closed = true; }); await page.waitForTimeout(20000).catch(() => {}); const alive = !closed;
    const l = fs.readFileSync(H + '/gfn.log', 'utf8');
    ok(alive, 'bounced back home: the app does not close by itself');
    ok(/starting game 100777: NVIDIA's launch link/.test(l) && /starting game 100777: the stream page/.test(l), 'both ways tried');
    ok(/wouldn't start game 100777 directly/.test(l), 'then says so and leaves you in GeForce NOW');
    if (alive) await app.close();
    console.log(l);
    return;
  }
  if (process.env.GAME === '100099') {
    await page.waitForTimeout(6000);
    const log1 = fs.readFileSync(H + '/gfn.log', 'utf8');
    ok(/couldn't start game 100099.*Close goes back to the list/.test(log1) && !/trying once more/.test(log1), 'a game GeForce NOW can\'t start: no retry loop');
    ok(await focused() === 'CLOSE', 'its message\'s Close is highlighted');
    await pad(0).catch(() => {});
    const gone = await Promise.race([app.waitForEvent('close').then(() => true), new Promise(r => setTimeout(() => r(false), 4000))]);
    ok(gone, 'Close goes back to the list (the app closes)');
    if (!gone) await app.close();
    console.log(fs.readFileSync(H + '/gfn.log', 'utf8'));
    return;
  }
  if (process.env.GAME) {
    await page.waitForTimeout(1500);
    ok(await page.evaluate(() => !!document.querySelector('[data-gfn=cover]')) || /starting screen off: a question for you/.test(fs.readFileSync(H + '/gfn.log', 'utf8')),
       'a "Starting ..." screen covers GeForce NOW while the game starts (stepping aside for the first-time Agree question)');
    await page.waitForTimeout(4500);
    ok(await page.evaluate(() => !document.querySelector('[data-gfn=cover]')), 'and is gone once the game shows');
    ok(/streamer\?.*cmsId=100003/.test(page.url()), 'GeForce NOW starts the game (launch link, Play pressed): ' + page.url());
    ok(/game 100003 started/.test(fs.readFileSync(H + '/gfn.log', 'utf8')), 'the game\'s picture showed');
    // the game ends: GeForce NOW goes back to its home page; the app closes instead
    await page.evaluate(() => { location.hash = '#/'; });
    const gone = await Promise.race([app.waitForEvent('close').then(() => true), new Promise(r => setTimeout(() => r(false), 4000))]);
    ok(gone, 'a game from the list: when it ends, the app closes (no GeForce NOW menus)');
    if (!gone) await app.close();
    console.log(fs.readFileSync(H + '/gfn.log', 'utf8'));
    return;
  }
  ok(await page.evaluate(() => navigator.userAgent.includes(' Edg/')), 'introduced as Edge');
  ok(await focused() === 'AGREE & CONTINUE', 'the consent popup\'s Agree & Continue is highlighted by itself: ' + await focused());
  await pad(15); await pad(14); await pad(13);
  ok(await focused() !== null && await page.evaluate(() => !!document.querySelector('#consent [data-gfn-focus]')), 'the highlight stays in the popup');
  await pad(0);
  ok((await page.evaluate(() => window.clicks)).includes('agree'), 'A agrees');
  await pad(13);
  ok(await focused() === 'Home', 'first press highlights the first thing: ' + await focused());
  await pad(13); ok(await focused() === 'Cyberpunk 2077', 'down: first game tile: ' + await focused());
  await pad(15); ok(await focused() === 'Fortnite', 'right: next tile: ' + await focused());
  await pad(13); ok(await focused() === 'Dota 2', 'down: tile below: ' + await focused());
  await pad(14); await pad(12); ok(await focused() === 'Cyberpunk 2077', 'left, up: ' + await focused());
  ok(Math.max(...await page.evaluate(() => window.pageSawPads)) === 0, 'the page doesn\'t see the controller in the menus');
  // pick: the highlighted game (known from the library page)
  await pad(4, 5, 6, 7);
  await page.waitForTimeout(300);
  let picked = []; //(fs.readFileSync(H + '/picked-games.json', 'utf8'));
  ok(!fs.existsSync(H + '/picked-games.json'), 'a game NVIDIA hasn\'t listed yet isn\'t picked by mistake');
  await pad(15); await pad(15);
  ok(await focused() === 'Hades', 'on Hades');
  await pad(4, 5, 6, 7); await page.waitForTimeout(300);
  picked = JSON.parse(fs.readFileSync(H + '/picked-games.json', 'utf8'));
  ok(picked.some(g => g.title === 'Hades' && g.cms === '100003' && g.store === 'STEAM'), 'Hades picked with its ID from the library page');
  await pad(4, 5, 6, 7); await page.waitForTimeout(300);
  picked = JSON.parse(fs.readFileSync(H + '/picked-games.json', 'utf8'));
  ok(!picked.some(g => g.title === 'Hades'), 'again: taken off');
  const toast = await page.evaluate(() => (document.querySelector('[data-gfn=toast]') || {}).textContent);
  ok(/Removed from your game list: Hades/.test(toast || ''), 'message on screen: ' + toast);
  // A opens the game's popup; the highlight stays in it; B closes it
  await pad(0);
  ok((await page.evaluate(() => window.clicks)).includes('Hades'), 'A clicks the tile');
  await pad(13); const inDlg = await focused(); ok(['Play', 'Close'].includes(inDlg), 'highlight stays in the popup: ' + inDlg);
  await pad(1); ok((await page.evaluate(() => window.clicks)).includes('esc'), 'B closes the popup (Escape)');
  // Y: search with the keyboard
  await pad(3); await page.waitForTimeout(700);
  ok(await page.evaluate(() => !!document.querySelector('[data-gfn=osk]') && document.querySelector('[data-gfn=osk]').style.display !== 'none'), 'Y: search box with the on-screen keyboard');
  await pad(0); await pad(0);
  ok(await page.evaluate(() => document.getElementById('q').value) === 'qq', 'typing into search');
  await page.screenshot({ path: '/tmp/gfn-app-menus.png' });
  await pad(1);
  // a card of two clickable parts (picture and name) is one stop
  for (let i = 0; i < 6; i++) { if (await page.evaluate(() => { const e = document.querySelector('[data-gfn-focus]'); return !!e && e.className === 'card'; })) break; await pad(13); }
  const card = await page.evaluate(() => { const e = document.querySelector('[data-gfn-focus]'); return e ? e.className + '|' + (e.innerText || '').trim() : null; });
  ok(/^card\|/.test(card || ''), 'a game card (picture + name) is highlighted as one: ' + card);
  await pad(15);
  const card2 = await page.evaluate(() => { const e = document.querySelector('[data-gfn-focus]'); return e ? e.className + '|' + (e.innerText || '').trim() : null; });
  ok(card2 === 'card|Just Cause 3', 'right: the next card, not the same card\'s name: ' + card2);
  await pad(0);
  ok((await page.evaluate(() => window.clicks)).includes('card:Just Cause 3'), 'A presses the card\'s picture');
  await page.evaluate(() => window.scrollTo(0, 0));
  // a panel with an X drawn as a picture (GeForce NOW's game banner): reachable, and B presses it
  await page.evaluate(() => { document.getElementById('hero').style.display = 'block'; window.scrollTo(0, 0); });
  await page.waitForTimeout(300);
  ok(await page.evaluate(() => { const el = document.getElementById('heroX'); el.setAttribute('data-probe', '1'); return true; }), 'banner shown');
  let reached = false;
  for (let i = 0; i < 12 && !reached; i++) { await pad(i < 6 ? 12 : 15); reached = await page.evaluate(() => document.getElementById('heroX').hasAttribute('data-gfn-focus')); }
  ok(reached, 'the X (a picture) can be highlighted');
  await pad(1);
  ok((await page.evaluate(() => window.clicks)).includes('heroX'), 'B presses the panel\'s X');
  // GeForce NOW's server location: a list box (left/right change it) and its own drop-down list
  let onRegion = false;
  for (let i = 0; i < 14 && !onRegion; i++) { await pad(13); onRegion = await page.evaluate(() => document.getElementById('region').hasAttribute('data-gfn-focus')); }
  ok(onRegion, 'the server location list box can be highlighted');
  await pad(15); await pad(15);
  ok(await page.evaluate(() => document.getElementById('region').value) === 'US Central', 'right, right: picks the next regions: ' + await page.evaluate(() => document.getElementById('region').value));
  await pad(14);
  ok(await page.evaluate(() => document.getElementById('region').value) === 'US East', 'left: back one');
  await pad(13);
  ok(await page.evaluate(() => document.getElementById('combo').hasAttribute('data-gfn-focus')), 'down: the drop-down (role=combobox)');
  await pad(0); await page.waitForTimeout(600);
  const optOn = await page.evaluate(() => { const e = document.querySelector('[data-gfn-focus]'); return e ? e.textContent : null; });
  ok(optOn === 'US East', 'A opens it and the highlight goes to the chosen region: ' + optOn);
  await pad(13); await pad(0);
  ok((await page.evaluate(() => window.clicks)).includes('server:EU West'), 'down, A: picks EU West');
  await page.evaluate(() => window.scrollTo(0, 0));
  // into a game: open Hades again, Play
  await pad(12); await pad(12); 
  await page.evaluate(() => { document.querySelectorAll('.tile')[2].click(); document.getElementById('play').click(); });
  await page.waitForTimeout(1200);
  ok(await page.evaluate(() => document.documentElement.getAttribute('data-gfn-pads')) === 'on', 'in a game the page gets the controller');
  const posts = fs.readFileSync('/tmp/gfn-posts.log', 'utf8').trim().split('\n').map(JSON.parse);
  const sess = JSON.parse(posts[posts.length - 1].body).sessionRequestData;
  ok(sess.clientRequestMonitorSettings[0].widthInPixels === 2560 && sess.clientRequestMonitorSettings[0].framesPerSecond === 120, 'session asks for 1440p 120: ' + JSON.stringify(sess.clientRequestMonitorSettings[0]));
  ok(/Microsoft Edge/.test(posts[posts.length - 1].chua || ''), 'client hints say Edge: ' + posts[posts.length - 1].chua);
  const pages = fs.readdirSync(H + '/library-pages');
  ok(pages.some(n => n.startsWith('lib-')), 'library page kept: ' + pages.join(','));
  // Google's sign-in (in a window of its own) meets Firefox; NVIDIA's pages still meet Edge
  const [signin] = await Promise.all([app.waitForEvent('window'), page.evaluate(() => { window.open('/google-signin/'); })]);
  await signin.waitForFunction(() => window.seen && window.got, null, { timeout: 8000 }).catch(() => {});
  const got = await signin.evaluate(() => window.got).catch(() => null), seen = await signin.evaluate(() => window.seen).catch(() => null);
  ok(got && /Firefox\/\d+/.test(got['user-agent'] || '') && !/Chrome|Edg/.test(got['user-agent']) && !Object.keys(got).some(k => k.startsWith('sec-ch-ua')), 'the sign-in page is asked for as Firefox, with no Chromium hints: ' + JSON.stringify(got));
  ok(seen && /Firefox\/\d+/.test(seen.ua) && !/Chrome/.test(seen.ua) && !seen.uad && !seen.chrome && seen.vendor === '', 'the sign-in page\'s scripts see Firefox: ' + JSON.stringify(seen));
  await signin.close().catch(() => {});
  ok(/Edg\//.test(await page.evaluate(() => navigator.userAgent)), 'GeForce NOW itself still sees Edge');
  // hold View + Menu: closes
  await page.evaluate(() => window.postMessage({ __gfnTestPad: [8, 9] }, '*'));
  const closed = await Promise.race([app.waitForEvent('close').then(() => true), new Promise(r => setTimeout(() => r(false), 4500))]);
  ok(closed, 'hold View + Menu closes the app');
  if (!closed) await app.close();
  console.log(fs.readFileSync(H + '/gfn.log', 'utf8'));
})().catch(e => { console.error(e); process.exit(1); });

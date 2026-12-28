'use strict';
// GeForce NOW for Batocera and HippOS: NVIDIA's GeForce NOW web player
// (play.geforcenow.com) in a fullscreen window of its own, made for a
// controller. No web browser, no Flatpak.
//
//   electron <this folder> [--gfn-game=<GeForce NOW game ID>]
//
// What it adds to NVIDIA's player (preload.js does the controller side):
//  - controller navigation of every menu, sign-in included, with an
//    on-screen keyboard; in a game, the controller goes straight to the game
//  - hold View + Menu to close; LB + RB + LT + RT (or F8) adds the game
//    you're on to EmulationStation's list ("Games I pick"), again takes it off
//  - the stream's resolution and frame rate (Settings), up to what your
//    GeForce NOW membership allows
//  - straight into a game from EmulationStation's list (--gfn-game)
//  - the games your library shows are noted (library-pages/), so the game
//    list can list them
// Only NVIDIA's own sites and the sign-in services NVIDIA offers open here;
// every other link and popup is blocked.
//
// Thanks to the GeForce NOW Electron (hmlendea/gfn-electron) and GeForce
// Infinity (astralvixen/geforce-infinity) projects, whose findings (the
// player's addresses, the browser it expects, the session request that
// carries the resolution) this app builds on. Its code is its own.
const { app, BrowserWindow, session, screen, ipcMain, globalShortcut } = require('electron');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const HOME = process.env.GFN_HOME || '/userdata/system/add-ons/gfn';
const LOG = process.env.GFN_APP_LOG || '/userdata/system/logs/gfn.log';
const VERSION = require('./package.json').version;
const PAGES = path.join(HOME, 'library-pages');
const PICKED = path.join(HOME, 'picked-games.json');
const GPU_STATE = path.join(HOME, 'gpu-state.json');
const HOMEPAGE = process.env.GFN_TEST_HOMEPAGE || 'https://play.geforcenow.com/mall/';
const TEST_HOST = process.env.GFN_TEST_HOST || '';   // tests only: a local stand-in for NVIDIA's site

function log(msg) {
  const t = new Date(), p = n => String(n).padStart(2, '0');
  const when = `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())} ${p(t.getHours())}:${p(t.getMinutes())}:${p(t.getSeconds())}`;
  try { fs.appendFileSync(LOG, `${when}  app: ${msg}\n`); } catch (e) { /* ignore */ }
}
function readJson(f, dflt) { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { return dflt; } }
function writeJson(f, v) {
  const tmp = f + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(v, null, 2) + '\n');
  fs.renameSync(tmp, f);
}

if (!app.requestSingleInstanceLock()) { app.quit(); process.exit(0); }

// ---------- settings (config.json; F1 > Applications > GeForce NOW Settings) ----------
const cfg = Object.assign({
  stream_resolution: 'auto', stream_fps: 'auto', controller_nav: true,
  exit_combo: true, exit_hold_seconds: 2, pick_combo: true, report_windows: false,
  gpu_acceleration: true,
}, readJson(path.join(HOME, 'config.json'), {}));
const RES = { '720p': [1280, 720], '1080p': [1920, 1080], '1440p': [2560, 1440], '1600p': [2560, 1600], '4k': [3840, 2160] };

// ---------- the graphics chip ----------
// Hardware video decoding where the system has it. A graphics crash twice
// in a row turns graphics acceleration off for the next start (it's tried
// again after a start that ran fine for a minute).
const gpu = readJson(GPU_STATE, { crashes: 0 });
const isWayland = !!process.env.WAYLAND_DISPLAY;
const enable = ['VaapiVideoDecoder', 'VaapiIgnoreDriverChecks', 'AcceleratedVideoDecodeLinuxGL', 'AcceleratedVideoDecodeLinuxZeroCopyGL'];
const disable = ['UseChromeOSDirectVideoDecoder', 'MediaSessionService', 'HardwareMediaKeyHandling'];
if (isWayland) { enable.push('WaylandWindowDecorations'); disable.push('Vulkan'); app.commandLine.appendSwitch('ozone-platform', 'wayland'); }
app.commandLine.appendSwitch('enable-features', enable.join(','));
app.commandLine.appendSwitch('disable-features', disable.join(','));
app.commandLine.appendSwitch('ignore-gpu-blocklist');
app.commandLine.appendSwitch('enable-accelerated-video-decode');
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
const gpuOff = cfg.gpu_acceleration === false || gpu.crashes >= 2 || process.argv.includes('--safe');
if (gpuOff) app.disableHardwareAcceleration();

// ---------- which sites may open ----------
const ALLOWED = [
  /(^|\.)nvidia\.com$/i, /(^|\.)nvidiagrid\.net$/i, /(^|\.)geforcenow\.com$/i, /(^|\.)geforce\.com$/i, /(^|\.)nvidia\.cn$/i,
  // the sign-in services NVIDIA offers, and what their pages need
  /(^|\.)google\.com$/i, /(^|\.)gstatic\.com$/i, /(^|\.)googleusercontent\.com$/i, /(^|\.)recaptcha\.net$/i,
  /(^|\.)apple\.com$/i, /(^|\.)discord\.com$/i, /(^|\.)discordapp\.com$/i,
  /(^|\.)live\.com$/i, /(^|\.)microsoftonline\.com$/i, /(^|\.)microsoft\.com$/i, /(^|\.)xbox\.com$/i,
  /(^|\.)battle\.net$/i, /(^|\.)blizzard\.com$/i, /(^|\.)facebook\.com$/i, /(^|\.)fbcdn\.net$/i,
  /(^|\.)epicgames\.com$/i, /(^|\.)steampowered\.com$/i, /(^|\.)steamcommunity\.com$/i,
  /(^|\.)ubisoft\.com$/i, /(^|\.)ubi\.com$/i, /(^|\.)ea\.com$/i, /(^|\.)gog\.com$/i,
  /(^|\.)hcaptcha\.com$/i, /(^|\.)arkoselabs\.com$/i, /(^|\.)cloudflare\.com$/i,
];
// ---------- Report a problem: a GitHub issue with the logs attached ----------
// Settings > Add-on > Report a problem saves the logs (gfn-support-logs.py)
// and opens the app with --gfn-report=<the zip>: a new issue on the
// project's GitHub, filled in, with the zip attached once it's open. The
// user signs in to GitHub if needed and presses Submit; then the app
// closes. Settings reads how it went from REPORT_RESULT.
const REPORT_ZIP = (process.argv.find(a => a.startsWith('--gfn-report=')) || '').slice('--gfn-report='.length);
const FOR_REPORT = !!REPORT_ZIP && /\.zip$/i.test(REPORT_ZIP) && fs.existsSync(REPORT_ZIP);
const REPORT_REPO = process.env.GFN_REPORT_REPO || 'rmach89/gfn-bato-hipp';
const REPORT_ABOUT = process.env.GFN_REPORT_ABOUT || '/tmp/gfn-report-about.txt';
const REPORT_RESULT = process.env.GFN_REPORT_RESULT || '/tmp/gfn-report-result';
const REPORT_HOSTS = [/(^|\.)github\.com$/i, /(^|\.)githubassets\.com$/i, /(^|\.)githubusercontent\.com$/i];
function reportUrl() {
  if (process.env.GFN_REPORT_URL) return process.env.GFN_REPORT_URL;   // tests: a stand-in
  let about = '';
  try { about = fs.readFileSync(REPORT_ABOUT, 'utf8').trim(); } catch (e) { /* none */ }
  const first = (about.split('\n')[0] || 'GeForce NOW add-on').trim();
  const sys_ = (about.split('\n').find(l => l.startsWith('System: ')) || '').slice(8).split(',')[0];
  const body = ['**What happened?**', '', '<!-- Describe the problem here: what you did, what you expected, what you saw. -->', '', '',
    '**This machine**', '', '```', about.slice(0, 1500), '```', '',
    `The logs are attached (${path.basename(REPORT_ZIP)}). Sign-in details were removed from them.`].join('\n');
  return `https://github.com/${REPORT_REPO}/issues/new?title=${encodeURIComponent(`Problem report: ${first}${sys_ ? ` on ${sys_}` : ''}`)}&body=${encodeURIComponent(body)}`;
}
function allowed(url) {
  let u;
  try { u = new URL(url); } catch (e) { return false; }
  if (TEST_HOST && u.host === TEST_HOST) return true;
  if (FOR_REPORT && u.protocol === 'https:' && REPORT_HOSTS.some(re => re.test(u.hostname))) return true;
  if (u.protocol === 'about:' || u.protocol === 'data:' || u.protocol === 'blob:') return true;
  return u.protocol === 'https:' && ALLOWED.some(re => re.test(u.hostname));
}
function where(url) { try { const u = new URL(url); if (u.protocol === 'data:') return 'the "can\'t connect" page'; return `${u.host}${u.pathname}${u.hash ? u.hash.split('?')[0] : ''}`; } catch (e) { return '?'; } }

// ---------- the browser NVIDIA's player expects ----------
// The player accepts Chrome and Edge on Linux; Electron is Chromium, but
// says so. It's introduced as Edge of the same version (as GeForce NOW
// Electron does), with matching "client hints".
const CHROME = process.versions.chrome, MAJOR = CHROME.split('.')[0];
const UA = `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${CHROME} Safari/537.36 Edg/${CHROME}`;
// ---------- Google's sign-in: Firefox ----------
// Google turns away sign-ins from apps built on Chromium, Electron included
// ("Couldn't sign you in. This browser or app may not be secure"). It lets
// Firefox in, so its sign-in pages meet Firefox: in what each request says
// (no Chromium "client hints") and in what the page's scripts can see
// (page-hooks.js). NVIDIA's pages still meet Edge.
// Firefox's version now (a new one every four weeks: 145 on 11 Nov 2025),
// one behind to be safe
const FIREFOX = String(Math.max(140, 145 + Math.floor((Date.now() - Date.UTC(2025, 10, 11)) / (28 * 864e5)) - 1)) + '.0';
const FIREFOX_UA = `Mozilla/5.0 (X11; Linux ${process.arch === 'arm64' ? 'aarch64' : 'x86_64'}; rv:${FIREFOX}) Gecko/20100101 Firefox/${FIREFOX}`;
const SIGNIN_HOSTS = /(^|\.)google\.com$/i;
const isSignIn = url => {
  try {
    const u = new URL(url);
    return (u.protocol === 'https:' && SIGNIN_HOSTS.test(u.hostname)) || (!!TEST_HOST && u.host === TEST_HOST && u.pathname.startsWith('/google-signin'));
  } catch (e) { return false; }
};
// a window turns Firefox before it opens one of those pages, and back after
function signInIdentity(wc, url) {
  try { if (!wc.isDestroyed()) wc.setUserAgent(isSignIn(url) ? FIREFOX_UA : UA); } catch (e) { /* ignore */ }
}

function setupSession(ses) {
  ses.setUserAgent(UA);
  ses.webRequest.onBeforeSendHeaders((d, cb) => {
    const h = d.requestHeaders;
    let host = '';
    try { host = new URL(d.url).hostname; } catch (e) { /* ignore */ }
    // a sign-in page, or anything it loads
    let page = '';
    try { page = d.webContents && !d.webContents.isDestroyed() ? d.webContents.getURL() : ''; } catch (e) { /* ignore */ }
    if ((d.resourceType === 'mainFrame' && isSignIn(d.url)) || (d.resourceType !== 'mainFrame' && isSignIn(page))) {
      for (const k of Object.keys(h)) if (/^(user-agent|sec-ch-ua.*)$/i.test(k)) delete h[k];
      h['User-Agent'] = FIREFOX_UA;
      return cb({ requestHeaders: h });
    }
    if (/(^|\.)(nvidia\.com|nvidiagrid\.net|geforcenow\.com|geforce\.com)$/i.test(host) || (TEST_HOST && d.url.includes('//' + TEST_HOST + '/'))) {
      h['sec-ch-ua'] = `"Microsoft Edge";v="${MAJOR}", "Chromium";v="${MAJOR}", "Not_A Brand";v="24"`;
      h['sec-ch-ua-mobile'] = '?0';
      h['sec-ch-ua-platform'] = '"Linux"';
      // (Settings: "Report Windows to the stream servers", off by default;
      // GeForce Infinity found some stream options only offered to Windows)
      if (cfg.report_windows && /(^|\.)nvidiagrid\.net$/i.test(host) && /\/v2\//.test(d.url)) {
        h['nv-device-os'] = 'WINDOWS';
        h['sec-ch-ua-platform'] = '"Windows"';
      }
    }
    cb({ requestHeaders: h });
  });
  const ok = new Set(['fullscreen', 'pointerLock', 'keyboardLock', 'media', 'clipboard-sanitized-write']);
  ses.setPermissionRequestHandler((wc, perm, cb, details) => cb(ok.has(perm) && allowed((details && details.requestingUrl) || wc.getURL())));
  ses.setPermissionCheckHandler((wc, perm, origin) => ok.has(perm) && allowed(origin || ''));
}

// ---------- what the page gets at its very start (page-hooks.js) ----------
function hookConfig() {
  let size = null;
  const r = String(cfg.stream_resolution || 'auto').toLowerCase();
  if (RES[r]) size = RES[r];
  else if (r === 'screen') {
    const d = screen.getPrimaryDisplay();
    size = [Math.round(d.size.width * d.scaleFactor), Math.round(d.size.height * d.scaleFactor)];
  }
  const fps = /^\d+$/.test(String(cfg.stream_fps)) ? Number(cfg.stream_fps) : 0;
  return { width: size ? size[0] : 0, height: size ? size[1] : 0, fps, nav: cfg.controller_nav !== false };
}
const HOOKS_SRC = fs.readFileSync(path.join(__dirname, 'page-hooks.js'), 'utf8');
ipcMain.on('gfn-boot', e => {
  e.returnValue = {
    // (reporting a problem: GitHub's pages get none of GeForce NOW's hooks)
    hooks: FOR_REPORT ? '' : `(${HOOKS_SRC})(${JSON.stringify(Object.assign(hookConfig(), { firefox: isSignIn((e.senderFrame && e.senderFrame.url) || e.sender.getURL()) ? FIREFOX_UA : '' }))});`,
    cfg: { nav: cfg.controller_nav !== false, exit: cfg.exit_combo !== false, exitMs: Math.max(1, Number(cfg.exit_hold_seconds) || 2) * 1000, pick: cfg.pick_combo !== false, version: VERSION, testPad: !!process.env.GFN_TEST_PAD, game: FOR_GAME ? GAME_ARG : '', gameTitle: FOR_GAME ? String(process.env.GFN_GAME_TITLE || '').slice(0, 120) : '' },
  };
});
ipcMain.on('gfn-log', (e, msg) => log(String(msg).slice(0, 500)));
// GeForce NOW said it couldn't start the game from the list: its message
// stays, and Close (A or B) takes you straight back to the list (no retry)
ipcMain.on('gfn-launch-error', (e, text) => {
  log(`GeForce NOW couldn't start game ${GAME_ARG}${GAME_SHORT ? ` (${GAME_SHORT})` : ''} (${way >= 0 && LAUNCH_WAYS[way] ? LAUNCH_WAYS[way].name : '?'}): "${String(text).slice(0, 160)}"; Close goes back to the list`);
  gameGaveUp = true; closeAfterError = true; clearTimeout(wayTimer);
});

// ---------- the games your library shows (for the game list) ----------
// The player asks NVIDIA for its pages of games (GraphQL); the answers with
// games in them are kept, newest 80, for Sync-GameList.py. Titles seen are
// also remembered for "Games I pick".
const known = new Map();   // lower-case title -> { cms, title, short, parent, store }
function noteGames(obj, depth) {
  if (!obj || depth > 40) return;
  if (Array.isArray(obj)) { for (const x of obj) noteGames(x, depth + 1); return; }
  if (typeof obj !== 'object') return;
  if (Array.isArray(obj.variants) && obj.title) {
    const vs = obj.variants.filter(v => v && /^\d+$/.test(String(v.id || '')));
    const sel = vs.find(v => JSON.stringify(v).includes('"selected":true')) || vs[0];
    if (sel) {
      known.set(String(obj.title).toLowerCase().trim(), {
        cms: String(sel.id), title: String(obj.title).trim(), short: String(sel.shortName || ''),
        parent: String(obj.id || ''), store: String(sel.appStore || ''),
      });
    }
  }
  for (const k in obj) if (obj[k] && typeof obj[k] === 'object') noteGames(obj[k], depth + 1);
}
let pagesSaved = 0;
ipcMain.on('gfn-games-page', (e, m) => {
  if (!m || typeof m.text !== 'string' || m.text.length > 8e6) return;
  let doc;
  try { doc = JSON.parse(m.text); } catch (err) { return; }
  noteGames(doc, 0);
  try {
    fs.mkdirSync(PAGES, { recursive: true });
    const name = (m.library ? 'lib-' : 'page-') + crypto.createHash('sha1').update(String(m.key || m.url)).digest('hex').slice(0, 16) + '.json';
    fs.writeFileSync(path.join(PAGES, name), m.text);
    pagesSaved++;
    if (pagesSaved === 1 || pagesSaved % 20 === 0) log(`noted ${pagesSaved} page(s) of games${m.library ? ' (your library)' : ''}; ${known.size} games known`);
    const files = fs.readdirSync(PAGES).map(n => ({ n, t: fs.statSync(path.join(PAGES, n)).mtimeMs })).sort((a, b) => b.t - a.t);
    for (const f of files.slice(80)) fs.rmSync(path.join(PAGES, f.n), { force: true });
  } catch (err) { /* ignore */ }
});

// ---------- Games I pick (LB + RB + LT + RT, or F8) ----------
function picked() { const v = readJson(PICKED, []); return Array.isArray(v) ? v : []; }
ipcMain.on('gfn-pick', (e, m) => {
  m = m || {};
  let game = null;
  if (/^\d+$/.test(String(m.cms || ''))) {
    const byCms = [...known.values()].find(g => g.cms === String(m.cms));
    game = byCms || { cms: String(m.cms), title: String(m.title || '').trim() || `Game ${m.cms}` };
  }
  if (!game) {
    for (const t of (Array.isArray(m.titles) ? m.titles : [])) {
      const g = known.get(String(t).toLowerCase().trim());
      if (g) { game = g; break; }
    }
  }
  if (!game) {
    log(`pick: no game found here (${(m.titles || []).slice(0, 3).join(' | ') || 'nothing selected'})`);
    e.sender.send('gfn-toast', 'Select a game first (or open its page), then press LB + RB + LT + RT');
    return;
  }
  const list = picked();
  const i = list.findIndex(g => String(g.cms) === game.cms);
  if (i >= 0) {
    list.splice(i, 1);
    e.sender.send('gfn-toast', `Removed from your game list: ${game.title}`);
    log(`pick: removed ${game.title} (${game.cms})`);
  } else {
    list.push(Object.assign({ added: new Date().toISOString() }, game));
    e.sender.send('gfn-toast', `Added to your game list: ${game.title}`);
    log(`pick: added ${game.title} (${game.cms})`);
  }
  try { writeJson(PICKED, list); fs.writeFileSync('/tmp/gfn-picked-changed', ''); } catch (err) { log(`pick: couldn't save (${err.message})`); }
});

// ---------- Report a problem: attach the logs, notice when it's sent ----------
let reportAttached = false, reportBusy = false, reportDone = false;
function reportResult(text) { try { fs.writeFileSync(REPORT_RESULT, text + '\n'); } catch (e) { /* ignore */ } }
async function reportPage(wc) {
  if (!FOR_REPORT || reportDone || wc.isDestroyed()) return;
  let u;
  try { u = new URL(wc.getURL()); } catch (e) { return; }
  // sent: GitHub shows the new issue (…/issues/123)
  const sent = u.pathname.match(/\/issues\/(\d+)\/?$/);
  if (sent && reportAttached) {
    reportDone = true;
    log(`report sent: ${u.origin}${u.pathname}`);
    reportResult(`sent ${u.origin}${u.pathname}`);
    wc.send('gfn-toast', `Sent as issue #${sent[1]}. Thank you! Closing…`, 4000);
    setTimeout(() => quit('report sent'), 4000);
    return;
  }
  if (/^\/(login|session|sessions)/.test(u.pathname)) {
    wc.send('gfn-toast', 'Sign in to GitHub to send the report. The logs are attached after that.', 7000);
    return;
  }
  if (!/\/issues\/new/.test(u.pathname) || reportAttached || reportBusy) return;
  reportBusy = true;
  // GitHub's issue form has a hidden file box for attachments: the zip goes in it
  // (as if picked), and GitHub uploads it into the description
  const dbg = wc.debugger;
  try {
    if (!dbg.isAttached()) dbg.attach('1.3');
    for (let i = 0; i < 40 && !reportAttached && !wc.isDestroyed(); i++) {
      try {
        const { root } = await dbg.sendCommand('DOM.getDocument', { depth: -1, pierce: true });
        const { nodeIds } = await dbg.sendCommand('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'input[type=file]' });
        let pick = null;
        for (const id of nodeIds || []) {
          const { attributes } = await dbg.sendCommand('DOM.getAttributes', { nodeId: id });
          const a = {};
          for (let k = 0; k + 1 < attributes.length; k += 2) a[attributes[k]] = attributes[k + 1];
          const accept = (a.accept || '').toLowerCase();
          if (!accept || accept.includes('zip') || accept.includes('*')) { pick = id; if (!accept || accept.includes('zip')) break; }
        }
        if (pick) {
          await dbg.sendCommand('DOM.setFileInputFiles', { files: [REPORT_ZIP], nodeId: pick });
          reportAttached = true;
          log(`report: ${path.basename(REPORT_ZIP)} attached`);
          wc.send('gfn-toast', 'The logs are attached. Write what happened, then press Submit.', 8000);
          break;
        }
      } catch (e) { /* the form isn't ready yet */ }
      await new Promise(r => setTimeout(r, 500));
    }
  } catch (e) {
    log(`report: couldn't attach the logs (${e.message})`);
  } finally {
    reportBusy = false;
    try { if (dbg.isAttached()) dbg.detach(); } catch (e) { /* ignore */ }
  }
  if (!reportAttached && !wc.isDestroyed()) {
    log('report: the issue form had no place for the logs');
    wc.send('gfn-toast', `Couldn't attach the logs: add ${path.basename(REPORT_ZIP)} from the share folder yourself.`, 9000);
  }
}

// ---------- closing ----------
let quitting = false;
function quit(why) {
  if (quitting) return;
  quitting = true;
  log(`closing (${why})`);
  if (FOR_REPORT && !reportDone) reportResult(reportAttached ? 'not sent (attached, closed before Submit)' : 'not sent');
  setTimeout(() => app.exit(0), 50);
}
ipcMain.on('gfn-quit', (e, why) => quit(String(why || 'controller')));

// ---------- the window ----------
let win = null;
function guard(wc, isPopup) {
  const check = (e, url) => {
    if (!allowed(url)) { e.preventDefault(); log(`blocked: ${where(url)}`); wc.send('gfn-toast', 'That page isn\'t available in GeForce NOW here'); return; }
    signInIdentity(wc, url);
  };
  wc.on('will-navigate', check);
  wc.on('will-redirect', check);
  wc.setWindowOpenHandler(({ url }) => {
    if (url !== 'about:blank' && !allowed(url)) {
      log(`popup blocked: ${where(url)}`);
      wc.send('gfn-toast', 'That page isn\'t available in GeForce NOW here');
      return { action: 'deny' };
    }
    // NVIDIA's sign-in (and the services it offers) can open in a window
    // of its own: fullscreen over the player, with the controller too
    log(`opening a sign-in window: ${where(url)}`);
    return { action: 'allow', overrideBrowserWindowOptions: windowOptions() };
  });
  wc.on('did-create-window', (child, details) => {
    if (details && details.url) signInIdentity(child.webContents, details.url);
    guard(child.webContents, true);
    child.setAlwaysOnTop(true, 'screen-saver');
    child.on('closed', () => { if (win && !win.isDestroyed()) win.focus(); });
  });
  wc.on('did-start-navigation', (e, u, inPlace, main) => {
    const url = e && e.url !== undefined ? e.url : u;
    const isMain = e && e.isMainFrame !== undefined ? e.isMainFrame : main;
    if (isMain && url && !(e && e.isSameDocument)) {
      log(`page: ${where(url)}${isSignIn(url) ? ' (as Firefox, for Google\'s sign-in)' : ''}`);
      signInIdentity(wc, url);
    }
  });
  // GeForce NOW moves between its pages without loading (#/...): noted too
  let lastRoute = '';
  wc.on('did-navigate-in-page', (e, url, isMain) => {
    if (!isMain) return;
    const route = where(url);
    if (route !== lastRoute) { lastRoute = route; log(`page: ${route}`); }
    if (!isPopup) gameRoute(wc, url);
  });
  wc.on('did-navigate', (e, url) => { if (!isPopup) gameRoute(wc, url); });
  if (FOR_REPORT && !isPopup) {
    wc.on('did-finish-load', () => reportPage(wc));
    wc.on('did-navigate-in-page', (e, url, isMain) => { if (isMain) reportPage(wc); });
  }
  wc.on('did-fail-load', (e, code, desc, url, isMain) => {
    if (isMain && code !== -3) { log(`couldn't open ${where(url)} (${desc})`); if (!isPopup) showOffline(wc, desc); }
  });
  wc.on('render-process-gone', (e, d) => log(`the page stopped (${d.reason})`));
  wc.on('before-input-event', (e, input) => {
    if (input.type !== 'keyDown') return;
    if (input.key === 'F8') { e.preventDefault(); wc.send('gfn-pick-now'); }
    else if (input.key === 'F5' && !input.control) { e.preventDefault(); wc.reload(); }
  });
}
function windowOptions() {
  const area = screen.getPrimaryDisplay().bounds;
  return {
    x: area.x, y: area.y, width: area.width, height: area.height, frame: false,
    fullscreen: true, kiosk: true, backgroundColor: '#0b0d09', autoHideMenuBar: true, show: true,
    title: 'GeForce NOW',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true,
      backgroundThrottling: false, autoplayPolicy: 'no-user-gesture-required' },
  };
}
function showOffline(wc, why) {
  const html = `<html><body style="margin:0;background:#0b0d09;color:#eee;font:600 30px system-ui;display:flex;align-items:center;justify-content:center;height:100vh">
<div style="text-align:center"><div style="color:#76b900;font-size:44px;margin-bottom:18px">GeForce NOW can't be reached</div>
<div style="font-weight:400;font-size:22px;color:#bbb">${String(why).replace(/[<&]/g, '')}<br><br>Check the internet connection.<br>A: try again &nbsp;·&nbsp; hold View + Menu: close</div></div></body></html>`;
  wc.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html)).catch(() => {});
}
ipcMain.on('gfn-retry', () => { if (win) { way = -1; win.loadURL(startUrl()).catch(() => {}); } });

const argOf = name => ((process.argv.find(a => a.startsWith(`--${name}=`)) || '').split('=')[1] || '').replace(/[^A-Za-z0-9._-]/g, '');
const GAME_ARG = argOf('gfn-game');
let GAME_SHORT = argOf('gfn-short');
let GAME_PARENT = argOf('gfn-parent');
const FOR_GAME = /^\d+$/.test(GAME_ARG);
// the game's own ID and short name, which GeForce NOW's launch link needs
// ("invalidParams" without them): from the pages of games the app noted, when
// the game list's file didn't have them
if (FOR_GAME && (!GAME_SHORT || !GAME_PARENT)) {
  try {
    for (const n of fs.readdirSync(PAGES)) {
      const text = fs.readFileSync(path.join(PAGES, n), 'utf8');
      if (!text.includes(`"${GAME_ARG}"`)) continue;
      const find = o => {
        if (!o || typeof o !== 'object') return null;
        if (Array.isArray(o)) { for (const x of o) { const r = find(x); if (r) return r; } return null; }
        if (Array.isArray(o.variants) && o.title) {
          const v = o.variants.find(x => x && String(x.id) === GAME_ARG);
          if (v) return { parent: String(o.id || ''), short: String(v.shortName || '') };
        }
        for (const k in o) { const r = find(o[k]); if (r) return r; }
        return null;
      };
      const hit = find(JSON.parse(text));
      if (hit) {
        if (!GAME_PARENT && /^[\w-]+$/.test(hit.parent)) GAME_PARENT = hit.parent;
        if (!GAME_SHORT && /^[\w.-]+$/.test(hit.short)) GAME_SHORT = hit.short;
        if (GAME_PARENT) break;
      }
    }
  } catch (e) { /* none noted yet */ }
}

// ---------- a game from EmulationStation's list ----------
// GeForce NOW opens on its home page; once it's ready, it's asked to start
// the game the way NVIDIA's own app does (its "launch this game" link), else
// through its stream page. A game page with a Play button gets Play pressed
// (preload.js). The game has started when its picture shows; when it ends
// (GeForce NOW leaves its stream page), the app closes and you're back in
// EmulationStation, never in GeForce NOW's menus. If GeForce NOW won't start
// it at all, you're told, and left in GeForce NOW to pick it yourself.
const base = () => HOMEPAGE.replace(/#.*$/, '');
const q = v => encodeURIComponent(v || '');
const LAUNCH_WAYS = FOR_GAME ? [
  { name: "NVIDIA's launch link", hash: `#?cmsId=${GAME_ARG}&launchSource=External` + (GAME_SHORT ? `&shortName=${q(GAME_SHORT)}` : '') + (GAME_PARENT ? `&parentGameId=${q(GAME_PARENT)}` : '') },
  { name: 'the stream page', hash: `#/streamer?launchSource=GeForceNOW&cmsId=${GAME_ARG}` },
] : [];
let streamStarted = false, way = -1, wayAt = 0, wayTimer = null, gameGaveUp = false, closeAfterError = false;
function onGfn(url) { try { const u = new URL(url); return u.protocol.startsWith('http') && (/(^|\.)geforcenow\.com$/i.test(u.hostname) || (TEST_HOST && u.host === TEST_HOST)); } catch (e) { return false; } }
function tryLaunch(wc) {
  if (streamStarted || quitting || gameGaveUp) return;
  way++;
  if (way >= LAUNCH_WAYS.length) {
    gameGaveUp = true;
    log(`GeForce NOW wouldn't start game ${GAME_ARG} directly (tried ${LAUNCH_WAYS.map(w => w.name).join(', ')}): left on GeForce NOW to pick it`);
    wc.send('gfn-cover-off');
    wc.send('gfn-toast', "GeForce NOW wouldn't open this game directly. Find it here and press Play, or hold View + Menu to go back.", 9000);
    return;
  }
  wayAt = Date.now();
  log(`starting game ${GAME_ARG}: ${LAUNCH_WAYS[way].name}`);
  wc.executeJavaScript(`location.hash = ${JSON.stringify(LAUNCH_WAYS[way].hash)};`).catch(() => {});
  // no stream after a while, and not waiting on anything (a queue, a message): the next way
  clearTimeout(wayTimer);
  wayTimer = setTimeout(() => checkLaunch(wc), 20000);
}
function checkLaunch(wc) {
  if (streamStarted || quitting || gameGaveUp) return;
  const url = wc.getURL();
  if (/#\/?streamer/i.test(url)) { wayTimer = setTimeout(() => checkLaunch(wc), 20000); return; }   // still starting (a queue)
  tryLaunch(wc);
}
let homeReadyTimer = null;
function gameRoute(wc, url) {
  if (!FOR_GAME || quitting || !onGfn(url)) return;
  const streaming = /#\/?streamer/i.test(url);
  if (streamStarted || closeAfterError) {
    if (!streaming) quit(streamStarted ? 'the game ended (opened from the game list)' : "GeForce NOW couldn't start the game: back to the list");
    return;
  }
  if (gameGaveUp || streaming) return;
  if (way < 0) {
    // GeForce NOW's home page: once it has settled (signed in, loaded), start the game
    clearTimeout(homeReadyTimer);
    homeReadyTimer = setTimeout(() => tryLaunch(wc), 3000);
  } else if (!/[?&]cmsId=/i.test(url)) {
    // sent back to GeForce NOW's own pages without the game starting: the next way
    clearTimeout(wayTimer);
    wayTimer = setTimeout(() => checkLaunch(wc), 4000);
  }
}
ipcMain.on('gfn-stream-started', () => {
  if (!streamStarted) log(`the game's picture is showing${FOR_GAME ? `: game ${GAME_ARG} started` : ''}`);
  streamStarted = true;
  clearTimeout(wayTimer);
});
function startUrl() { return FOR_REPORT ? reportUrl() : HOMEPAGE; }

app.whenReady().then(() => {
  const ses = session.defaultSession;
  setupSession(ses);
  log(`GeForce NOW app ${VERSION} on Electron ${process.versions.electron} (Chromium ${CHROME}), ${isWayland ? 'Wayland' : 'X11'}` +
      `${gpuOff ? ', graphics acceleration off' : ''}; stream: ${cfg.stream_resolution || 'auto'} @ ${cfg.stream_fps || 'auto'} fps` +
      `; controller navigation ${cfg.controller_nav === false ? 'off' : 'on'}`);
  win = new BrowserWindow(windowOptions());
  guard(win.webContents, false);
  win.on('closed', () => quit('window closed'));
  const url = startUrl();
  log(FOR_GAME ? `opening GeForce NOW for game ${GAME_ARG} (short name: ${GAME_SHORT || 'none'}, game ID: ${GAME_PARENT || 'none'})` : `opening ${where(url)}`);
  win.loadURL(url).catch(() => {});
  // the graphics settled: a crash count left from before is cleared
  setTimeout(() => { if (gpu.crashes) { try { writeJson(GPU_STATE, { crashes: 0 }); } catch (e) { /* ignore */ } } }, 60000);
});
app.on('child-process-gone', (e, d) => {
  if (d.type !== 'GPU' || d.reason === 'clean-exit') return;
  const n = (gpu.crashes || 0) + 1;
  log(`the graphics process stopped (${d.reason}); ${n >= 2 ? 'graphics acceleration will be off next time' : 'noted'}`);
  try { writeJson(GPU_STATE, { crashes: n }); } catch (err) { /* ignore */ }
});
app.on('window-all-closed', () => quit('window closed'));
app.on('will-quit', () => { try { globalShortcut.unregisterAll(); } catch (e) { /* ignore */ } });

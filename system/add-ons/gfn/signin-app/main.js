'use strict';
// GeForce NOW sign-in window: opens NVIDIA's sign-in page fullscreen so you
// can sign in to NVIDIA's GeForce NOW app without installing a web browser.
//   electron <this folder> <sign-in address>
// It runs on its own copy of the browser engine (Electron) that Xbox Cloud
// Gaming and Amazon Luna use, set up by Signin-Engine.py. Only NVIDIA's sign-in pages (and the sign-in services
// NVIDIA offers: Google, Apple, Discord, Microsoft, Battle.net, Facebook, Epic,
// Steam) open in it. When the sign-in hands back to NVIDIA's app (a page on
// this machine, "localhost"), that page is opened so the app gets it, and the
// window closes by itself a moment later.
const { app, BrowserWindow, session, screen } = require('electron');
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const http = require('http');

const LOG = process.env.GFN_SIGNIN_LOG || '/userdata/system/logs/gfn.log';   // with the rest of the launch
function log(msg) {
  const t = new Date(), p = (n) => String(n).padStart(2, '0');
  const when = `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())} ${p(t.getHours())}:${p(t.getMinutes())}:${p(t.getSeconds())}`;
  try { fs.appendFileSync(LOG, `${when}  sign-in window: ${msg}\n`); } catch (e) { /* ignore */ }
}

const START = process.argv.find((a) => /^https:\/\//i.test(a) || (process.env.GFN_SIGNIN_TEST_HOST && a.startsWith('http://' + process.env.GFN_SIGNIN_TEST_HOST)));
const ALLOWED = [
  /(^|\.)nvidia\.com$/i, /(^|\.)nvidiagrid\.net$/i, /(^|\.)geforcenow\.com$/i, /(^|\.)geforce\.com$/i,
  /(^|\.)google\.com$/i, /(^|\.)gstatic\.com$/i, /(^|\.)googleusercontent\.com$/i, /(^|\.)recaptcha\.net$/i,
  /(^|\.)apple\.com$/i, /(^|\.)discord\.com$/i, /(^|\.)discordapp\.com$/i,
  /(^|\.)live\.com$/i, /(^|\.)microsoftonline\.com$/i, /(^|\.)microsoft\.com$/i, /(^|\.)xbox\.com$/i,
  /(^|\.)battle\.net$/i, /(^|\.)blizzard\.com$/i, /(^|\.)facebook\.com$/i, /(^|\.)fbcdn\.net$/i,
  /(^|\.)epicgames\.com$/i, /(^|\.)steampowered\.com$/i, /(^|\.)steamcommunity\.com$/i,
  /(^|\.)hcaptcha\.com$/i, /(^|\.)arkoselabs\.com$/i, /(^|\.)cloudflare\.com$/i,
];
function isLocal(u) { return (u.protocol === 'http:' || u.protocol === 'https:') && /^(localhost|127\.0\.0\.1|\[::1\])$/i.test(u.hostname); }
// for the tests only: one more host (a local fake sign-in page)
const TEST_HOST = process.env.GFN_SIGNIN_TEST_HOST || '';
function allowed(url) {
  let u;
  try { u = new URL(url); } catch (e) { return false; }
  if (TEST_HOST && u.host === TEST_HOST) return true;
  if (isLocal(u)) return true;
  if (u.protocol === 'about:' || u.protocol === 'data:') return true;
  return u.protocol === 'https:' && ALLOWED.some((re) => re.test(u.hostname));
}

let win = null;
let closing = false;
function closeSoon(ms, why) {
  if (closing) return;
  closing = true;
  log(`closing (${why})`);
  setTimeout(() => { try { app.quit(); } catch (e) { process.exit(0); } }, ms);
}

// where a page is, for the log: never its query (sign-in codes live there)
function where(url) { try { const u = new URL(url); return `${u.protocol}//${u.host}${u.pathname}`; } catch (e) { return '?'; } }

// the sign-in going back to NVIDIA's app (a page on this machine): done as
// soon as it's sent, whatever the app answers (a page, a redirect, nothing)
let handedBack = false;
function handedBackToApp(url, how) {
  if (handedBack) return;
  handedBack = true;
  log(`signed in: the sign-in is going back to NVIDIA's app (${where(url)}, ${how})`);
  closeSoon(3000, 'signed in, back to the app');
}
// if the window couldn't deliver it, delivered from here (same address, once)
function deliver(url) {
  try {
    http.get(url, { timeout: 5000 }, (res) => { log(`delivered to NVIDIA's app directly (${res.statusCode})`); res.resume(); })
      .on('error', (e) => log(`couldn't reach NVIDIA's app at ${where(url)}: ${e.message}`))
      .on('timeout', function () { this.destroy(); });
  } catch (e) { log(`couldn't reach NVIDIA's app: ${e.message}`); }
}

// the sign-in comes back as an address only NVIDIA's app understands (not a
// web page): hand it to the system, which passes it to the app
function handOff(url) {
  log(`handing the sign-in back to NVIDIA's app: ${url.split('?')[0]}…`);
  try { fs.writeFileSync(LOG.replace(/\.log$/, '-handoff.txt'), url + '\n'); } catch (e) { /* ignore */ }
  execFile('xdg-open', [url], () => {});
  closeSoon(2500, 'handed back to the app');
}

function guard(contents) {
  const check = (e, url) => {
    let u;
    try { u = new URL(url); } catch (err) { e.preventDefault(); return; }
    if (!/^(https?|about|data|blob):$/.test(u.protocol)) { e.preventDefault(); handOff(url); return; }
    if (!allowed(url)) { e.preventDefault(); log(`blocked: ${u.hostname}`); }
  };
  contents.on('will-navigate', check);
  contents.on('will-redirect', check);
  contents.setWindowOpenHandler(({ url }) => {
    // popups (Google's or Apple's sign-in window): opened in this window instead
    if (allowed(url)) { setImmediate(() => contents.loadURL(url)); }
    else log(`popup blocked: ${url.split('?')[0]}`);
    return { action: 'deny' };
  });
}

app.commandLine.appendSwitch('enable-features', 'OverlayScrollbar');
app.whenReady().then(() => {
  if (!START) { log('no sign-in address given'); app.quit(); return; }
  // a plain Chrome on Linux: Google turns away sign-ins from "embedded" browsers
  const ua = `Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${process.versions.chrome} Safari/537.36`;
  session.defaultSession.setUserAgent(ua);
  session.defaultSession.setPermissionRequestHandler((wc, perm, cb) => cb(false));

  // the whole screen, also where there's no window manager to make it
  // fullscreen (Batocera's bare X11 screen)
  const area = screen.getPrimaryDisplay().bounds;
  win = new BrowserWindow({
    x: area.x, y: area.y, width: area.width, height: area.height, frame: false,
    fullscreen: true, kiosk: true, backgroundColor: '#0b0d09', autoHideMenuBar: true, show: true,
    alwaysOnTop: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  // in front of NVIDIA's app (which is open and waiting behind it), with the
  // controller's and keyboard's input
  const toFront = () => {
    if (!win || win.isDestroyed()) return;
    win.setAlwaysOnTop(true, 'screen-saver');
    win.show(); win.moveTop(); win.focus();
  };
  toFront();
  win.once('ready-to-show', toFront);
  win.webContents.once('did-finish-load', toFront);
  guard(win.webContents);
  const local = ['*://localhost/*', '*://127.0.0.1/*', '*://[::1]/*'];
  session.defaultSession.webRequest.onBeforeRequest({ urls: local }, (d, cb) => {
    if (d.resourceType === 'mainFrame') handedBackToApp(d.url, 'sent');
    cb({});
  });
  session.defaultSession.webRequest.onCompleted({ urls: local }, (d) => {
    if (d.resourceType === 'mainFrame') log(`NVIDIA's app answered ${d.statusCode}`);
  });
  session.defaultSession.webRequest.onErrorOccurred({ urls: local }, (d) => {
    if (d.resourceType !== 'mainFrame' || d.error === 'net::ERR_ABORTED') return;
    log(`the window couldn't reach NVIDIA's app (${d.error}); delivering it directly`);
    deliver(d.url);
  });
  win.webContents.on('did-start-navigation', (e, oldUrl, inPlace, oldMain) => {
    // newer Electron: the details are on the event; older: arguments
    const url = e && e.url !== undefined ? e.url : oldUrl;
    const isMain = e && e.isMainFrame !== undefined ? e.isMainFrame : oldMain;
    if (isMain && url) log(`page: ${where(url)}`);
  });
  const page = fs.readFileSync(path.join(__dirname, 'signin-page.js'), 'utf8');
  win.webContents.on('dom-ready', () => {
    const url = win.webContents.getURL();
    let u = null;
    try { u = new URL(url); } catch (e) { /* ignore */ }
    if (u && isLocal(u)) {
      // NVIDIA's app has the sign-in now
      handedBackToApp(url, 'page shown');
      win.webContents.executeJavaScript(`document.body.insertAdjacentHTML('afterbegin','<div style="position:fixed;inset:0;z-index:2147483647;background:#0b0d09;color:#eee;display:flex;align-items:center;justify-content:center;font:600 34px system-ui"><div style="text-align:center"><div style="color:#76b900;font-size:60px">✓</div>Signed in. Back to GeForce NOW…</div></div>')`).catch(() => {});
      return;
    }
    win.webContents.executeJavaScript(page).catch((e) => log(`page script: ${e.message}`));
  });
  win.webContents.on('console-message', (...args) => {
    const msg = typeof args[1] === 'object' && args[1] ? args[1].message : args[2] !== undefined ? args[2] : (args[0] && args[0].message);
    if (msg === 'GFN_SIGNIN:close') closeSoon(0, 'View + Menu held');
  });
  win.webContents.on('did-fail-load', (e, code, desc, url, isMain) => { if (isMain && code !== -3) log(`couldn't open ${String(url).split('?')[0]} (${desc})`); });
  log(`opening NVIDIA's sign-in page: ${START.split('?')[0]}`);
  win.loadURL(START);
  // a window left open: closed after 15 minutes
  setTimeout(() => closeSoon(0, 'open for 15 minutes'), 15 * 60 * 1000);
});
app.on('window-all-closed', () => app.quit());

'use strict';
// GeForce NOW app: the controller (and on-screen keyboard) on NVIDIA's pages.
// Runs next to each page, in a world of its own; page-hooks.js runs in the
// page itself.
//
// In the menus (and on the sign-in pages):
//   D-pad / left stick   move the green highlight to the next thing that way
//   A                    select it (a text box opens the on-screen keyboard)
//   B                    back (closes a popup first)
//   Y                    search
//   LB / RB              scroll up / down a screen
//   LB + RB + LT + RT    add the highlighted game (or the game whose page is
//                        open) to EmulationStation's list; again takes it off
//                        (F8 on a keyboard does the same)
// In a game the controller goes to the game; nothing here gets in the way.
// Everywhere: hold View + Menu to close GeForce NOW.
// On-screen keyboard: D-pad move, A type, X delete, Y capitals, LB/RB
// symbols, Menu done, B close.
// A real keyboard and mouse work as usual.
const { ipcRenderer, webFrame } = require('electron');

const boot = ipcRenderer.sendSync('gfn-boot') || {};
const CFG = boot.cfg || { nav: true, exit: true, exitMs: 2000, pick: true };
if (boot.hooks) { try { webFrame.executeJavaScript(boot.hooks); } catch (e) { /* ignore */ } }
const log = msg => { try { ipcRenderer.send('gfn-log', String(msg)); } catch (e) { /* ignore */ } };

// pages of games, from page-hooks.js, on to the app
window.addEventListener('message', e => {
  const d = e.data;
  if (e.source !== window || !d || d.__gfnGames !== true || typeof d.text !== 'string') return;
  ipcRenderer.send('gfn-games-page', { url: d.url, key: d.key, library: !!d.library, text: d.text });
});

const ON_GFN = /(^|\.)(geforcenow\.com)$/i.test(location.hostname) || (!!location.port && /^(127\.0\.0\.1|localhost)$/.test(location.hostname));
const ON_OFFLINE = location.protocol === 'data:';
const GREEN = '#76b900';

// ---------- looks ----------
const CSS = `
[data-gfn-focus]{outline:4px solid ${GREEN} !important;outline-offset:3px !important;box-shadow:0 0 0 7px rgba(118,185,0,.25) !important;border-radius:8px}
[data-gfn=bar]{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:2147483646;background:rgba(10,12,8,.9);color:#eee;
  font:600 16px/1.2 system-ui,sans-serif;padding:8px 18px;display:flex;gap:22px;justify-content:center;border:2px solid ${GREEN};
  border-radius:10px;pointer-events:none;transition:opacity .4s;white-space:nowrap}
[data-gfn=bar] b{color:${GREEN}}
[data-gfn=toast]{position:fixed;left:50%;top:6%;transform:translateX(-50%);z-index:2147483647;background:rgba(16,16,16,.94);color:#fff;
  border:2px solid ${GREEN};border-radius:10px;padding:14px 26px;font:600 22px system-ui,sans-serif;pointer-events:none;transition:opacity .25s}
[data-gfn=osk]{position:fixed;left:50%;bottom:60px;transform:translateX(-50%);z-index:2147483647;background:#14170f;
  border:3px solid ${GREEN};border-radius:14px;padding:12px;box-shadow:0 10px 40px rgba(0,0,0,.6);font:600 22px system-ui,sans-serif}
[data-gfn=osk] .row{display:flex;gap:6px;justify-content:center;margin:6px 0}
[data-gfn=osk] .k{min-width:52px;height:52px;padding:0 10px;border-radius:8px;background:#2a2f22;color:#eee;display:flex;
  align-items:center;justify-content:center;cursor:pointer;user-select:none}
[data-gfn=osk] .k.wide{min-width:120px}[data-gfn=osk] .k.space{min-width:300px}
[data-gfn=osk] .k.on{background:${GREEN};color:#111}
[data-gfn=osk] .k.lit{background:#cfe9a0;color:#111}
[data-gfn=osk] .peek{color:#cfe9a0;font:500 18px system-ui;text-align:center;margin-bottom:4px;min-height:22px;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:780px}`;
function addStyle() {
  if (document.querySelector('style[data-gfn]')) return;
  const st = document.createElement('style');
  st.setAttribute('data-gfn', 'style');
  st.textContent = CSS;
  (document.head || document.documentElement).appendChild(st);
}
// above the game when something is full screen (only that shows then)
function host() { const f = document.fullscreenElement; return f && f.tagName !== 'VIDEO' ? f : document.body; }

let toastEl = null, toastTimer = null;
function toast(msg, ms) {
  if (!document.body) return;
  addStyle();
  if (!toastEl) { toastEl = document.createElement('div'); toastEl.setAttribute('data-gfn', 'toast'); }
  if (toastEl.parentNode !== host()) host().appendChild(toastEl);
  toastEl.textContent = msg;
  toastEl.style.opacity = '1';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { if (toastEl) toastEl.style.opacity = '0'; }, ms || 3000);
}
ipcRenderer.on('gfn-toast', (e, msg, ms) => toast(msg, ms));

// ---------- the hint bar (shown for a while after the controller is used) ----------
let bar = null, barTimer = null;
const PAGE_HINT = '<span><b>A</b> select</span><span><b>B</b> back</span><span><b>Y</b> search</span>' +
  '<span><b>LB+RB+LT+RT</b> add to game list</span><span><b>hold View+Menu</b> close</span>';
const SIGNIN_HINT = '<span><b>A</b> select</span><span><b>B</b> back</span><span><b>D-pad</b> move</span><span><b>hold View+Menu</b> close</span>';
const OSK_HINT = '<span><b>A</b> type</span><span><b>X</b> delete</span><span><b>Y</b> capitals</span>' +
  '<span><b>LB / RB</b> symbols</span><span><b>Menu</b> done</span><span><b>B</b> close keyboard</span>';
function showBar(html, stay) {
  if (!document.body || inGame) return;
  addStyle();
  if (!bar || !bar.isConnected) { bar = document.createElement('div'); bar.setAttribute('data-gfn', 'bar'); document.body.appendChild(bar); }
  if (html) bar.innerHTML = html;
  bar.style.opacity = '1';
  clearTimeout(barTimer);
  if (!stay) barTimer = setTimeout(() => { if (bar && !osk.isOpen) bar.style.opacity = '0'; }, 6000);
}
function hideBar() { if (bar) bar.style.opacity = '0'; }
const pageHint = () => (ON_GFN ? PAGE_HINT : SIGNIN_HINT);

// ---------- in a game? ----------
// The stream is its own page of the player (#/streamer); a big video
// playing full screen counts too.
let inGame = false, streamTold = false;
function checkGame() {
  // in a game = the game's picture is playing (on the stream page, or a big
  // video in full screen). Before that (loading, a queue, an error message
  // like "There was a problem starting your game"), the stream page is a
  // menu: the highlight works there and A presses its buttons.
  const playing = Array.from(document.querySelectorAll('video')).filter(x => !x.paused && x.readyState >= 2 && x.videoWidth > 0);
  let now = false;
  if (playing.length) {
    if (/streamer/i.test(location.hash)) now = true;
    else if (document.fullscreenElement) {
      const r = playing[0].getBoundingClientRect();
      now = r.width * r.height > window.innerWidth * window.innerHeight * 0.5;
    }
  }
  // a message over the paused picture (the stream ended, an error): the highlight again
  if (now && scope() !== document.body && !playing.some(v => !v.paused)) now = false;
  // the game's picture showing: the game has started (told to the app once)
  if (now && !streamTold) {
    const v = Array.from(document.querySelectorAll('video')).find(x => !x.paused && x.readyState >= 2 && x.videoWidth > 0);
    if (v) { streamTold = true; ipcRenderer.send('gfn-stream-started'); }
  }
  if (now !== inGame) {
    inGame = now;
    log(inGame ? 'in a game: the controller goes to the game' : 'back in the menus: the controller moves the highlight');
    if (inGame) { hideBar(); osk.isOpen && osk.close(); mark(null); }
  }
  const want = inGame || !CFG.nav ? 'on' : 'off';
  if (document.documentElement.getAttribute('data-gfn-pads') !== want) document.documentElement.setAttribute('data-gfn-pads', want);
}

// ---------- what can be selected ----------
const SELECTABLE = 'a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=link],[role=tab],[role=menuitem],' +
  '[role=option],[role=checkbox],[role=switch],[role=radio],[role=gridcell],[role=combobox],[role=menuitemradio],[role=menuitemcheckbox],' +
  '[aria-haspopup]:not([aria-haspopup=false]),mat-select,mat-option,[tabindex]:not([tabindex="-1"])';
function visible(el) {
  if (!el || el.disabled || el.getAttribute('aria-hidden') === 'true') return false;
  const r = el.getBoundingClientRect();
  if (r.width < 8 || r.height < 8) return false;
  const s = getComputedStyle(el);
  return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0.05;
}
// what's on top: a popup (dialog) has the selection to itself
const DIALOGS = '[role=dialog],[role=alertdialog],[aria-modal=true],dialog[open],.cdk-overlay-pane,.mat-dialog-container,.mat-mdc-dialog-container,' +
  '[class*=dialog i],[class*=modal i],[class*=consent i],[class*=popup i]';
function scope() {
  const big = innerWidth * innerHeight;
  const dialogs = Array.from(document.querySelectorAll(DIALOGS)).filter(el => {
    if (el.closest('[data-gfn]') || !visible(el)) return false;
    const r = el.getBoundingClientRect();
    const a = r.width * r.height;
    // a box over the page (not the page itself, not a tiny bit of it) with something to press
    return a > big * 0.04 && a < big * 0.97 && !!el.querySelector(SELECTABLE);
  });
  // the outermost of nested ones; the last (topmost) of those
  const outer = dialogs.filter(el => !dialogs.some(o => o !== el && o.contains(el)));
  return outer.length ? outer[outer.length - 1] : document.body;
}

// ---------- a popup's main button gets the highlight by itself ----------
// (GeForce NOW's "Agree & Continue", Accept, Continue, OK...), so A answers it
const PRIMARY = [/agree\s*(&|and)?\s*continue/i, /^\s*(i\s*)?(agree|accept)( all)?\s*$/i, /^\s*(continue|got it|ok|okay|confirm|yes)\s*$/i,
  /^\s*(try again|retry|close|dismiss)\s*$/i];
const autoDone = new WeakSet();
function primaryButton() {
  const sc = scope();
  const btns = Array.from(sc.querySelectorAll('button,a[href],[role=button],input[type=submit],input[type=button]'))
    .filter(el => !el.closest('[data-gfn]') && visible(el));
  const text = el => (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
  for (const re of PRIMARY) {
    const b = btns.find(el => re.test(text(el)));
    if (b) return b;
  }
  return null;
}
// a game from the list that GeForce NOW couldn't start: told to the app (once a page)
let launchErrorSent = false, closeOnError = false;
const LAUNCH_ERROR = /problem starting your game|couldn.t start (the|your) game|unable to (start|launch)|failed to (start|launch)/i;
function checkLaunchError() {
  if (!CFG.game || launchErrorSent || !/streamer/i.test(location.hash) || !document.body || inGame) return;
  let box = Array.from(document.querySelectorAll(DIALOGS)).find(el => visible(el) && LAUNCH_ERROR.test(el.innerText || ''));
  if (!box && LAUNCH_ERROR.test(document.body.innerText || '')) box = document.body;
  if (!box) return;
  launchErrorSent = true;
  // its button (Close / OK / Try again) gets the highlight, so A presses it
  const near = el => { let p = el; for (let i = 0; i < 5 && p; i++, p = p.parentElement) if (LAUNCH_ERROR.test(p.innerText || '')) return true; return false; };
  const btn = Array.from(document.querySelectorAll('button,[role=button],a')).find(el => visible(el) && !el.closest('[data-gfn]')
    && /^\s*(close|ok|okay|try again|retry|dismiss)\s*$/i.test(el.innerText || el.getAttribute('aria-label') || '') && near(el));
  if (btn) {
    cache = null; mark(btn); autoDone.add(btn); showBar(pageHint());
    // pressing it (A, B, the mouse) closes GeForce NOW: back to the list
    btn.addEventListener('click', () => setTimeout(() => ipcRenderer.send('gfn-quit', "Close on GeForce NOW's error: back to the list"), 150), { once: true });
  }
  closeOnError = true;
  const line = (box.innerText || '').split('\n').map(t => t.trim()).find(t => LAUNCH_ERROR.test(t)) || '';
  ipcRenderer.send('gfn-launch-error', line);
}
// opened for a game from the list and GeForce NOW shows its page: Play is
// pressed (once a page, in the first minute)
let playPressed = false;
const PAGE_START = Date.now();
function pressPlay() {
  if (!CFG.game || playPressed || inGame || Date.now() - PAGE_START > 60000) return;
  const b = Array.from(document.querySelectorAll('button,[role=button],a'))
    .find(el => !el.closest('[data-gfn]') && visible(el) && /^\s*(play|play now|launch|start)\s*$/i.test(el.innerText || el.getAttribute('aria-label') || ''));
  if (!b) return;
  playPressed = true;
  log(`game from the list: pressed "${(b.innerText || '').trim()}" on its page`);
  click(b);
}
// a drop-down list that just opened (GeForce NOW's own, not the browser's):
// the highlight goes onto its chosen choice, or its first
const listDone = new WeakSet();
let lastPress = 0;
function listOpened() {
  if (Date.now() - lastPress > 2500) return;   // only a list A just opened
  const lists = Array.from(document.querySelectorAll('[role=listbox],[role=menu],.mat-select-panel,.mat-mdc-select-panel,.cdk-overlay-pane'))
    .filter(el => visible(el) && !listDone.has(el) && el.querySelector('[role=option],mat-option,[role=menuitem],[role=menuitemradio]'));
  const list = lists[lists.length - 1];
  if (!list) return;
  listDone.add(list);
  const opts = Array.from(list.querySelectorAll('[role=option],mat-option,[role=menuitem],[role=menuitemradio]')).filter(visible);
  const pick = opts.find(o => o.getAttribute('aria-selected') === 'true' || o.getAttribute('aria-checked') === 'true' || /selected|active/.test(o.className)) || opts[0];
  if (pick) { cache = null; mark(pick); }
}
function autoHighlight() {
  checkLaunchError();
  pressPlay();
  if (!inGame && CFG.nav && !osk.isOpen) listOpened();
  if (inGame || !CFG.nav || osk.isOpen || ON_OFFLINE) return;
  const b = primaryButton();
  if (!b || autoDone.has(b)) return;
  autoDone.add(b);
  cache = null;
  mark(b);
  showBar(pageHint());
  log(`popup: highlighted "${(b.innerText || b.value || '').trim().slice(0, 40)}"`);
}
let cache = null, cacheAt = 0;
function selectables() {
  const now = Date.now();
  if (cache && now - cacheAt < 250) return cache;
  const root = scope();
  const set = new Set(Array.from(root.querySelectorAll(SELECTABLE)));
  // NVIDIA's game tiles and menu items are often plain boxes you click:
  // anything with a pointer cursor counts (the outermost of a stack)
  if (ON_GFN) {
    // every element (icons too: an X drawn as a picture, <svg> or an icon tag), or
    // on a very big page the usual boxes
    const all = root.querySelectorAll('*');
    const pool = all.length < 8000 ? all : root.querySelectorAll('div,li,span,img,svg,i,section,article,figure,[class*=tile],[class*=card],[class*=icon],[class*=close],[class*=btn],[class*=button]');
    for (const el of pool) {
      if (set.has(el) || (el.ownerSVGElement && el.tagName.toLowerCase() !== 'svg')) continue;
      const cs = getComputedStyle(el);
      if (cs.cursor !== 'pointer') continue;
      const p = el.parentElement;
      if (p && getComputedStyle(p).cursor === 'pointer') continue;
      set.add(el);
    }
  }
  let list = Array.from(set).filter(el => !el.closest('[data-gfn]') && visible(el))
    // the outermost of nested selectables (a tile, not the picture in it)
    .filter((el, i, all) => !all.some(o => o !== el && o.contains(el) && o.matches(SELECTABLE + ',div,li,section,article,figure') && rectNear(o, el)));
  // a box holding several things to select (a whole row of games, a
  // section) is a container, not a stop for the highlight
  list = list.filter(el => list.filter(o => o !== el && el.contains(o)).length < 2);
  cache = mergeCards(list, root);
  cacheAt = now;
  return cache;
}
// One game card that GeForce NOW makes of two clickable parts (its picture
// and, under it, its name) is one stop for the highlight: the card is
// highlighted, and A presses its picture.
const pressTarget = new WeakMap();
const REAL_CONTROLS = 'a[href],button,input,select,textarea,[role=option],[role=menuitem],[role=menuitemradio],[role=tab],[role=radio],[role=checkbox],[role=switch],mat-option';
function mergeCards(list, root) {
  const area = el => { const r = el.getBoundingClientRect(); return r.width * r.height; };
  const used = new Set(), out = [];
  for (const el of list) {
    if (used.has(el)) continue;
    let p = el.parentElement, card = null, parts = null;
    for (let i = 0; i < 3 && p && p !== root && p !== document.body; i++, p = p.parentElement) {
      const inside = list.filter(o => p.contains(o));
      if (inside.length < 2) continue;
      // the card: only these few parts, wrapped closely round them
      // (real controls side by side, like a list's choices or two buttons, stay apart)
      const controls = inside.filter(o => o.matches(REAL_CONTROLS)).length;
      if (inside.length <= 3 && controls < 2 && area(p) <= inside.reduce((t, o) => t + area(o), 0) * 1.9) { card = p; parts = inside; }
      break;
    }
    if (card) {
      parts.forEach(o => used.add(o));
      // A presses the biggest part (the picture)
      pressTarget.set(card, parts.slice().sort((a, b) => area(b) - area(a))[0]);
      if (!out.includes(card)) out.push(card);
    } else out.push(el);
  }
  return out;
}
function rectNear(a, b) {
  const r = a.getBoundingClientRect(), s = b.getBoundingClientRect();
  return r.width * r.height < s.width * s.height * 2.2;
}
function isTextBox(el) {
  if (!el) return false;
  if (el.tagName === 'TEXTAREA') return true;
  if (el.isContentEditable) return true;
  if (el.tagName !== 'INPUT') return false;
  const t = (el.getAttribute('type') || 'text').toLowerCase();
  return ['text', 'email', 'password', 'search', 'tel', 'number', 'url', ''].includes(t);
}

let cur = null;
function mark(el) {
  if (cur && cur !== el) cur.removeAttribute('data-gfn-focus');
  cur = el;
  if (!el) return;
  el.setAttribute('data-gfn-focus', '');
  try { el.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
  el.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
  // (a row scrolls sideways to show it; the page itself never does)
  setTimeout(() => { if (window.scrollX) window.scrollTo({ left: 0, top: window.scrollY }); if (document.body.scrollLeft) document.body.scrollLeft = 0; }, 350);
}
function centre(el) { const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, r }; }
function firstOnScreen(all) {
  const onScreen = all.filter(el => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth; });
  const list = onScreen.length ? onScreen : all;
  return list.slice().sort((a, b) => { const x = centre(a), y = centre(b); return (x.y - y.y) || (x.x - y.x); })[0];
}
// the nearest thing that way (dx, dy), favouring ones in line with this one
function move(dx, dy) {
  cache = null;
  const all = selectables();
  if (!all.length) return;
  if (!cur || !cur.isConnected || !visible(cur) || !all.includes(cur)) { mark(firstOnScreen(all)); return; }
  const a = centre(cur);
  let best = null, bestScore = Infinity;
  for (const el of all) {
    if (el === cur) continue;
    const b = centre(el);
    const ax = b.x - a.x, ay = b.y - a.y;
    const along = ax * dx + ay * dy;
    if (along <= 6) continue;
    // overlapping in the other direction (same row / column) is best
    const overlap = dx ? Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top) : Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
    const across = Math.abs(ax * dy - ay * dx);
    const score = along + (overlap > 0 ? across * 0.3 : across * 3 + 400);
    if (score < bestScore) { bestScore = score; best = el; }
  }
  if (best) mark(best);
  else if (dy) window.scrollBy({ top: dy * innerHeight * 0.6, behavior: 'smooth' });
}

function click(el) {
  const r = el.getBoundingClientRect();
  const o = { bubbles: true, cancelable: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, view: window };
  try {
    el.dispatchEvent(new PointerEvent('pointerdown', Object.assign({ pointerType: 'mouse', isPrimary: true }, o)));
    el.dispatchEvent(new MouseEvent('mousedown', o));
    el.dispatchEvent(new PointerEvent('pointerup', Object.assign({ pointerType: 'mouse', isPrimary: true }, o)));
    el.dispatchEvent(new MouseEvent('mouseup', o));
  } catch (e) { /* ignore */ }
  // (a picture drawn as <svg> has no click() of its own)
  if (typeof el.click === 'function') el.click();
  else el.dispatchEvent(new MouseEvent('click', o));
}
function press(el) {
  if (!el) return;
  if (isTextBox(el)) { osk.open(el); return; }
  if (el.tagName === 'SELECT') { stepSelect(el, 1); return; }
  click(pressTarget.get(el) || el);
  lastPress = Date.now();
  cache = null;
}
function key(name, code, target) {
  const o = { key: name, code: code || name, keyCode: { Escape: 27, Enter: 13, Backspace: 8 }[name] || 0, bubbles: true, cancelable: true };
  const t = target || document.activeElement || document.body;
  t.dispatchEvent(new KeyboardEvent('keydown', o));
  t.dispatchEvent(new KeyboardEvent('keyup', o));
}
// a panel's close button (an X): its label, its name or just the X sign
const CLOSE_SEL = '[aria-label*="close" i],[title*="close" i],[class*="close" i],[data-testid*="close" i],[aria-label*="dismiss" i]';
function closeButton() {
  const sc = scope();
  const found = Array.from(sc.querySelectorAll(CLOSE_SEL)).concat(
    Array.from(sc.querySelectorAll('button,span,div,i,a')).filter(el => /^\s*[×✕✖xX]\s*$/.test(el.textContent || '') && !el.children.length))
    .filter(el => !el.closest('[data-gfn]') && visible(el));
  // the one most in front: the last on the page
  return found.length ? found[found.length - 1] : null;
}
function back() {
  if (closeOnError) { ipcRenderer.send('gfn-quit', "B on GeForce NOW's error: back to the list"); return; }
  const x = closeButton();
  if (x) { click(x); cache = null; log('B: pressed the panel\'s close button'); return; }
  if (scope() !== document.body) { key('Escape'); setTimeout(() => { cache = null; }, 200); return; }
  const atHome = ON_GFN && /#\/?(layout\/)?(games)?\/?$/i.test(location.hash || '#/');
  if (!atHome && history.length > 1) history.back();
}
function search() {
  const box = Array.from(document.querySelectorAll('input[type=search],input[placeholder*="earch" i],input[aria-label*="earch" i]')).find(visible);
  if (box) { mark(box); osk.open(box); return; }
  const btn = Array.from(document.querySelectorAll('[aria-label*="earch" i],[title*="earch" i],[class*=search i]')).find(el => visible(el) && !isTextBox(el));
  if (btn) { click(btn); setTimeout(() => { const b = Array.from(document.querySelectorAll('input')).find(i => visible(i) && isTextBox(i)); if (b) { mark(b); osk.open(b); } }, 500); }
}

// ---------- typing into the page's boxes (so the page's own code sees it) ----------
function setValue(el, v) {
  if (el.isContentEditable) { el.textContent = v; el.dispatchEvent(new Event('input', { bubbles: true })); return; }
  const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
}
const valueOf = el => (el.isContentEditable ? el.textContent : el.value) || '';
function typeChar(el, ch) {
  const o = { key: ch, bubbles: true, cancelable: true };
  el.dispatchEvent(new KeyboardEvent('keydown', o));
  setValue(el, valueOf(el) + ch);
  el.dispatchEvent(new KeyboardEvent('keyup', o));
}
function deleteChar(el) {
  const o = { key: 'Backspace', code: 'Backspace', keyCode: 8, bubbles: true, cancelable: true };
  el.dispatchEvent(new KeyboardEvent('keydown', o));
  setValue(el, valueOf(el).slice(0, -1));
  el.dispatchEvent(new KeyboardEvent('keyup', o));
}

// ---------- the on-screen keyboard ----------
const LAYOUTS = {
  letters: ['1234567890', 'qwertyuiop', 'asdfghjkl@', 'zxcvbnm.-_'],
  symbols: ['1234567890', '!#$%&*+=?/', '\'"()[]{}<>', '~^`|\\:;,.@'],
};
const SHIFT = '⇧', DEL = '⌫', SPACE = 'space', DONE = 'Done', DOTCOM = '.com', SYM = '#+=', ABC = 'abc';
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const osk = {
  el: null, target: null, isOpen: false, upper: false, layout: 'letters', r: 1, c: 0, grid: [],
  open(target) {
    this.target = target;
    this.isOpen = true;
    addStyle();
    if (!this.el || !this.el.isConnected) {
      this.el = document.createElement('div');
      this.el.setAttribute('data-gfn', 'osk');
      this.el.addEventListener('mousedown', e => e.preventDefault());   // the box keeps its focus
      this.el.addEventListener('click', e => {
        const k = e.target.closest('.k');
        if (k) { this.r = +k.dataset.r; this.c = +k.dataset.c; this.pressKey(this.grid[this.r][this.c]); }
      });
      document.body.appendChild(this.el);
    }
    this.el.style.display = '';
    this.r = 1; this.c = 0;
    this.render();
    try { target.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    target.scrollIntoView({ block: 'center' });
    showBar(OSK_HINT, true);
  },
  close() {
    this.isOpen = false;
    if (this.el) this.el.style.display = 'none';
    showBar(pageHint());
  },
  render() {
    const rows = LAYOUTS[this.layout].map(row => row.split('').map(ch => (this.upper && this.layout === 'letters' ? ch.toUpperCase() : ch)));
    rows.push([SHIFT, this.layout === 'letters' ? SYM : ABC, SPACE, DOTCOM, DEL, DONE]);
    this.grid = rows;
    this.r = Math.min(this.r, rows.length - 1);
    this.c = Math.min(this.c, rows[this.r].length - 1);
    const t = this.target;
    const v = t ? valueOf(t) : '';
    const shown = t && t.type === 'password' ? '•'.repeat(v.length) : v;
    let h = `<div class="peek">${esc(shown) || '&nbsp;'}</div>`;
    rows.forEach((row, r) => {
      h += '<div class="row">' + row.map((k, c) => {
        const cls = ['k'];
        if ([SHIFT, SYM, ABC, DEL, DONE, DOTCOM].includes(k)) cls.push('wide');
        if (k === SPACE) cls.push('space');
        if (r === this.r && c === this.c) cls.push('on');
        if (k === SHIFT && this.upper) cls.push('lit');
        return `<div class="${cls.join(' ')}" data-r="${r}" data-c="${c}">${esc(k)}</div>`;
      }).join('') + '</div>';
    });
    this.el.innerHTML = h;
  },
  move(dr, dc) {
    if (dr) {
      const from = this.grid[this.r].length;
      this.r = (this.r + dr + this.grid.length) % this.grid.length;
      this.c = Math.min(this.grid[this.r].length - 1, Math.round(this.c * this.grid[this.r].length / from));
    }
    if (dc) this.c = (this.c + dc + this.grid[this.r].length) % this.grid[this.r].length;
    this.render();
  },
  pressKey(k) {
    const t = this.target;
    if (!t || !t.isConnected) { this.close(); return; }
    if (k === SHIFT) this.upper = !this.upper;
    else if (k === SYM) this.layout = 'symbols';
    else if (k === ABC) this.layout = 'letters';
    else if (k === DEL) deleteChar(t);
    else if (k === DONE) { this.done(); return; }
    else if (k === SPACE) typeChar(t, ' ');
    else if (k === DOTCOM) { for (const ch of '.com') typeChar(t, ch); }
    else { typeChar(t, k); if (this.upper && this.layout === 'letters') this.upper = false; }
    this.render();
  },
  // Done: the next box, or (the last one) send the form / press Enter
  done() {
    const t = this.target;
    this.close();
    if (!t || !t.isConnected) return;
    cache = null;
    const boxes = selectables().filter(isTextBox);
    const next = boxes[boxes.indexOf(t) + 1];
    if (next && t.type !== 'search') { mark(next); osk.open(next); return; }
    const form = t.form;
    const submit = form ? form.querySelector('button[type=submit],input[type=submit],button:not([type])') : null;
    if (submit && visible(submit)) { mark(submit); click(submit); }
    else { key('Enter', 'Enter', t); if (form && form.requestSubmit) { try { form.requestSubmit(); } catch (e) { /* ignore */ } } }
  },
};

// ---------- Games I pick ----------
function pickNow() {
  if (!CFG.pick) return;
  const m = /[?&]cmsId=(\d+)/.exec(location.hash + location.search);
  const titles = [];
  const add = s => { s = String(s || '').replace(/\s+/g, ' ').trim(); if (s && s.length < 150 && !titles.includes(s)) titles.push(s); };
  const fromEl = el => {
    // the highlighted thing and what's wrapped closely round it (not the whole row)
    const area = r => r.width * r.height;
    const own = area(el.getBoundingClientRect()) || 1;
    for (let e = el, n = 0; e && n < 4 && area(e.getBoundingClientRect()) <= own * 2.5; e = e.parentElement, n++) {
      add(e.getAttribute && e.getAttribute('aria-label'));
      add(e.getAttribute && e.getAttribute('title'));
      for (const img of e.querySelectorAll ? e.querySelectorAll('img[alt]') : []) add(img.alt);
      const firstLine = (e.innerText || '').split('\n').map(s => s.trim()).filter(Boolean)[0];
      add(firstLine);
    }
  };
  if (cur && cur.isConnected) fromEl(cur);
  // a game's page (or details popup) open: its heading
  const sc = scope();
  for (const h of sc.querySelectorAll('h1,h2,[class*=title i]')) { if (visible(h)) { add(h.innerText); if (titles.length > 12) break; } }
  ipcRenderer.send('gfn-pick', { cms: m ? m[1] : '', title: document.title.replace(/\s*[|–-]\s*GeForce NOW.*$/i, ''), titles });
}
ipcRenderer.on('gfn-pick-now', pickNow);

// tests only: a stand-in controller the test presses (window.postMessage)
let testPad = null;
if (CFG.testPad) {
  testPad = { id: 'test', index: 0, connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })) };
  window.addEventListener('message', e => {
    const d = e.data;
    if (e.source === window && d && Array.isArray(d.__gfnTestPad)) testPad.buttons.forEach((x, i) => { x.pressed = d.__gfnTestPad.includes(i); x.value = x.pressed ? 1 : 0; });
  });
}

// ---------- the controller ----------
// standard mapping: 0 A, 1 B, 2 X, 3 Y, 4 LB, 5 RB, 6 LT, 7 RT, 8 View, 9 Menu, 12-15 D-pad
const held = {};
let exitSince = 0, exitSent = false, comboUsed = false, lastMove = 0, firstAt = 0, lastDir = '', pickDone = false;
function edge(i, on) { const was = held[i]; held[i] = on; return on && !was; }
function button(i) {
  if (ON_OFFLINE) { if (i === 0) ipcRenderer.send('gfn-retry'); return; }
  if (osk.isOpen) {
    if (i === 0) osk.pressKey(osk.grid[osk.r][osk.c]);
    else if (i === 1) osk.close();
    else if (i === 2) osk.pressKey(DEL);
    else if (i === 3) osk.pressKey(SHIFT);
    else if (i === 4 || i === 5) osk.pressKey(osk.layout === 'letters' ? SYM : ABC);
    else if (i === 9) osk.done();
    return;
  }
  showBar(pageHint());
  if (i === 0) { if (cur && cur.isConnected && visible(cur)) press(cur); else move(0, 1); }
  else if (i === 1) back();
  else if (i === 3 && ON_GFN) search();
  else if (i === 4) window.scrollBy({ top: -innerHeight * 0.8, behavior: 'smooth' });
  else if (i === 5) window.scrollBy({ top: innerHeight * 0.8, behavior: 'smooth' });
}
function direction(d) {
  showBar(osk.isOpen ? OSK_HINT : pageHint(), osk.isOpen);
  const [dx, dy] = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] }[d];
  if (osk.isOpen) osk.move(dy, dx);
  else if (dx && cur && cur.isConnected && cur.tagName === 'SELECT') stepSelect(cur, dx);
  else move(dx, dy);
}
// a list box (GeForce NOW's Server Location, say): left / right pick the
// previous / next choice, A the next one (the browser's own drop-down
// can't be reached with a controller)
function stepSelect(el, dir) {
  const n = el.options.length;
  if (!n) return;
  let i = el.selectedIndex;
  for (let k = 0; k < n; k++) {
    i = (i + dir + n) % n;
    if (!el.options[i].disabled) break;
  }
  el.selectedIndex = i;
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  toast(el.options[i].text.trim(), 1500);
}
function poll() {
  checkGame();
  let pads = [];
  try { pads = testPad ? [testPad] : (navigator.getGamepads ? Array.from(navigator.getGamepads()) : []).filter(Boolean); } catch (e) { pads = []; }
  const b = i => pads.some(p => p.buttons[i] && (p.buttons[i].pressed || p.buttons[i].value > 0.5));
  const ax = i => pads.reduce((m, p) => (Math.abs(p.axes[i] || 0) > Math.abs(m) ? p.axes[i] : m), 0);
  // hold View + Menu: close GeForce NOW (in a game too)
  if (CFG.exit && b(8) && b(9)) {
    comboUsed = true;
    exitSince = exitSince || Date.now();
    if (!exitSent && Date.now() - exitSince > 400 && Date.now() - exitSince < 500) toast('Keep holding View + Menu to close GeForce NOW', CFG.exitMs);
    if (!exitSent && Date.now() - exitSince >= CFG.exitMs) { exitSent = true; ipcRenderer.send('gfn-quit', 'View + Menu held'); }
  } else exitSince = 0;
  // LB + RB + LT + RT: add / take off this game (in the menus)
  const four = b(4) && b(5) && b(6) && b(7);
  if (four && !pickDone && !inGame) { pickDone = true; comboUsed = true; pickNow(); }
  if (!b(4) && !b(5) && !b(6) && !b(7)) pickDone = false;
  if (!inGame && CFG.nav) {
    for (const i of [0, 1, 2, 3, 4, 5, 9]) {
      const down = edge(i, b(i));
      if (down && !(b(8) && b(9)) && !(b(4) && b(5))) button(i);
    }
    let dir = '';
    if (b(12) || ax(1) < -0.6) dir = 'up';
    else if (b(13) || ax(1) > 0.6) dir = 'down';
    else if (b(14) || ax(0) < -0.6) dir = 'left';
    else if (b(15) || ax(0) > 0.6) dir = 'right';
    const now = Date.now();
    if (dir && dir !== lastDir) { direction(dir); firstAt = lastMove = now; }
    else if (dir && now - firstAt > 400 && now - lastMove > 110) { direction(dir); lastMove = now; }
    lastDir = dir;
  } else {
    for (let i = 0; i < 16; i++) held[i] = b(i);
  }
  setTimeout(() => requestAnimationFrame(poll), 16);
}

// ---------- a real keyboard and the mouse ----------
document.addEventListener('keydown', e => {
  if (!e.isTrusted || !osk.isOpen) return;
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); osk.close(); }
  else if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); osk.done(); }
}, true);
document.addEventListener('mousemove', e => { if (e.isTrusted && (e.movementX || e.movementY) && cur && !osk.isOpen) mark(null); }, { passive: true });
// sign-in pages: a text box the page puts you in gets the keyboard
document.addEventListener('focusin', e => {
  if (ON_GFN || inGame || !CFG.nav) return;
  if (e.target.closest && e.target.closest('[data-gfn=osk]')) return;
  if (isTextBox(e.target) && !osk.isOpen && e.target !== osk.target) { mark(e.target); osk.open(e.target); }
});

// ---------- a game from the list: a "Starting ..." screen over GeForce NOW ----------
// GeForce NOW's home page shows while it gets the game going; this covers it
// until the game's picture appears. It steps aside for anything that needs
// you: an error, a question (Agree & Continue...), a sign-in page.
let cover = null;
const COVER_START = Date.now();
function coverOn() {
  if (!CFG.game || !ON_GFN || cover || !document.body) return;
  addStyle();
  cover = document.createElement('div');
  cover.setAttribute('data-gfn', 'cover');
  Object.assign(cover.style, { position: 'fixed', inset: '0', zIndex: '2147483640', background: 'radial-gradient(circle at 50% 40%, #1b2412, #0b0d09 70%)',
    display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '28px', color: '#eee',
    font: '600 34px system-ui,sans-serif', pointerEvents: 'none', transition: 'opacity .4s' });
  const name = (CFG.gameTitle || '').replace(/[<&]/g, '');
  cover.innerHTML = `<div style="color:${GREEN};font-size:22px;letter-spacing:.2em">GEFORCE NOW</div>` +
    `<div style="max-width:80vw;text-align:center">${name ? 'Starting ' + name : 'Starting your game'}…</div>` +
    `<div data-spin style="width:54px;height:54px;border-radius:50%;border:6px solid #2a3320;border-top-color:${GREEN}"></div>` +
    `<div style="font:400 18px system-ui;color:#999">hold View + Menu to go back</div>`;
  document.body.appendChild(cover);
  let a = 0;
  const spin = cover.querySelector('[data-spin]');
  const t = setInterval(() => { if (!cover) { clearInterval(t); return; } a = (a + 12) % 360; spin.style.transform = `rotate(${a}deg)`; }, 30);
}
function coverOff(why) {
  if (!cover) return;
  const c = cover; cover = null;
  c.style.opacity = '0';
  setTimeout(() => c.remove(), 450);
  if (why) log(`starting screen off: ${why}`);
}
ipcRenderer.on('gfn-cover-off', () => coverOff('GeForce NOW would not start the game'));
function coverCheck() {
  if (!cover) return;
  if (inGame) return coverOff('the game is showing');
  if (launchErrorSent) return coverOff("GeForce NOW's message");
  if (Date.now() - COVER_START > 60000) return coverOff('taking long: GeForce NOW shown');
  // a question that needs you (not the game's own Play, which is pressed for you)
  // (the game's own page, with its Play button pressed for you, isn't one)
  const sc = scope();
  const play = Array.from(sc.querySelectorAll('button,[role=button],a')).some(el => visible(el) && /^\s*(play|play now|launch|start)\s*$/i.test(el.innerText || ''));
  const b = primaryButton();
  if (b && !play) coverOff('a question for you');
}

// ---------- start ----------
function start() {
  addStyle();
  if (CFG.nav && !ON_OFFLINE) showBar(pageHint());
  requestAnimationFrame(poll);
  setInterval(autoHighlight, 400);
  coverOn();
  setInterval(coverCheck, 300);
  if (!ON_GFN && CFG.nav && !ON_OFFLINE) {
    // a sign-in page: its first box gets the keyboard (also when it's built after loading)
    let tries = 0;
    const t = setInterval(() => {
      tries++;
      if (osk.isOpen || tries > 40) { clearInterval(t); return; }
      cache = null;
      const box = selectables().find(isTextBox);
      if (box) { mark(box); osk.open(box); clearInterval(t); }
    }, 500);
  }
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
window.addEventListener('hashchange', () => { cache = null; });

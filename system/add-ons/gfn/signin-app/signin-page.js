// GeForce NOW sign-in window: controller support on NVIDIA's sign-in pages.
// Put into each page by main.js (and by the tests). Nothing here talks to
// NVIDIA; it only moves the focus, clicks, and types into the page's boxes.
//
//   D-pad / left stick   move between the page's buttons, links and boxes
//   A                    press the button, or open the keyboard on a text box
//   B                    back (the browser's back), or close the keyboard
//   hold View + Menu     close this window (1.5 s)
// On-screen keyboard (opens by itself on the sign-in boxes):
//   D-pad move   A type   X delete   Y capitals   LB/RB symbols   Menu done
// A real keyboard and mouse work as usual at the same time.
(function () {
  if (window.__gfnSignin) return;
  window.__gfnSignin = true;
  const send = (what) => console.log('GFN_SIGNIN:' + what);

  // ---------- looks ----------
  const css = `
  [data-gfn-focus]{outline:4px solid #76b900 !important;outline-offset:3px !important;border-radius:6px}
  [data-gfn=bar]{position:fixed;left:0;right:0;bottom:0;z-index:2147483646;background:rgba(10,12,8,.92);color:#eee;
    font:600 18px/1.2 system-ui,sans-serif;padding:10px 18px;display:flex;gap:26px;justify-content:center;border-top:3px solid #76b900}
  [data-gfn=bar] b{color:#76b900}
  [data-gfn=osk]{position:fixed;left:50%;bottom:52px;transform:translateX(-50%);z-index:2147483647;background:#14170f;
    border:3px solid #76b900;border-radius:14px;padding:12px;box-shadow:0 10px 40px rgba(0,0,0,.6);font:600 22px system-ui,sans-serif}
  [data-gfn=osk] .row{display:flex;gap:6px;justify-content:center;margin:6px 0}
  [data-gfn=osk] .k{min-width:52px;height:52px;padding:0 10px;border-radius:8px;background:#2a2f22;color:#eee;display:flex;
    align-items:center;justify-content:center;cursor:pointer;user-select:none}
  [data-gfn=osk] .k.wide{min-width:120px}[data-gfn=osk] .k.space{min-width:300px}
  [data-gfn=osk] .k.on{background:#76b900;color:#111}
  [data-gfn=osk] .k.lit{background:#cfe9a0;color:#111}
  [data-gfn=osk] .peek{color:#cfe9a0;font:500 18px system-ui;text-align:center;margin-bottom:4px;min-height:22px;
    white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:780px}`;
  function addStyle() {
    if (document.querySelector('style[data-gfn]')) return;
    const st = document.createElement('style');
    st.setAttribute('data-gfn', 'style');
    st.textContent = css;
    (document.head || document.documentElement).appendChild(st);
  }

  // ---------- the hint bar ----------
  let bar;
  function showBar(text) {
    if (!document.body) return;
    if (!bar || !bar.isConnected) {
      bar = document.createElement('div');
      bar.setAttribute('data-gfn', 'bar');
      document.body.appendChild(bar);
    }
    bar.innerHTML = text;
  }
  const PAGE_HINT = '<span><b>A</b> select</span><span><b>B</b> back</span><span><b>D-pad</b> move</span>' +
    '<span><b>hold View + Menu</b> close</span>';
  const OSK_HINT = '<span><b>A</b> type</span><span><b>X</b> delete</span><span><b>Y</b> capitals</span>' +
    '<span><b>LB / RB</b> symbols</span><span><b>Menu</b> done</span><span><b>B</b> close keyboard</span>';

  // ---------- what can be selected on the page ----------
  const SELECTABLE = 'a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=link],[role=checkbox],[tabindex]:not([tabindex="-1"])';
  function visible(el) {
    if (!el || el.disabled) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const s = getComputedStyle(el);
    return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0.05;
  }
  function selectables() {
    return Array.from(document.querySelectorAll(SELECTABLE))
      .filter((el) => !el.closest('[data-gfn=osk],[data-gfn=bar]') && visible(el));
  }
  function isTextBox(el) {
    if (!el) return false;
    if (el.tagName === 'TEXTAREA') return true;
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
    el.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  function centre(el) { const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }

  // the nearest selectable thing in a direction (dx, dy), favouring ones straight ahead
  function move(dx, dy) {
    const all = selectables();
    if (!all.length) return;
    if (!cur || !cur.isConnected || !visible(cur)) {
      mark(all.find(isTextBox) || all[0]);
      return;
    }
    const a = centre(cur);
    let best = null, bestScore = Infinity;
    for (const el of all) {
      if (el === cur) continue;
      const b = centre(el);
      const ax = b.x - a.x, ay = b.y - a.y;
      const along = ax * dx + ay * dy;
      if (along <= 4) continue;
      const across = Math.abs(ax * dy - ay * dx);
      const score = along + across * 2.5;
      if (score < bestScore) { bestScore = score; best = el; }
    }
    if (best) mark(best);
  }

  function press(el) {
    if (!el) return;
    if (isTextBox(el)) { osk.open(el); return; }
    el.click();
  }

  // ---------- typing into the page's boxes (so the page's own code sees it) ----------
  function setValue(el, v) {
    const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
    setter.call(el, v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function typeChar(el, ch) {
    const opts = { key: ch, bubbles: true, cancelable: true };
    el.dispatchEvent(new KeyboardEvent('keydown', opts));
    setValue(el, el.value + ch);
    el.dispatchEvent(new KeyboardEvent('keyup', opts));
  }
  function deleteChar(el) {
    const opts = { key: 'Backspace', bubbles: true, cancelable: true };
    el.dispatchEvent(new KeyboardEvent('keydown', opts));
    setValue(el, el.value.slice(0, -1));
    el.dispatchEvent(new KeyboardEvent('keyup', opts));
  }

  // ---------- the on-screen keyboard ----------
  const LAYOUTS = {
    letters: ['1234567890', 'qwertyuiop', 'asdfghjkl@', 'zxcvbnm.-_'],
    symbols: ['1234567890', '!#$%&*+=?/', '\'"()[]{}<>', '~^`|\\:;,.@'],
  };
  const SHIFT = '⇧', DEL = '⌫', SPACE = 'space', DONE = 'Done', DOTCOM = '.com', HIDE = 'Hide', SYM = '#+=', ABC = 'abc';
  const osk = {
    el: null, target: null, isOpen: false, upper: false, layout: 'letters', r: 0, c: 0, grid: [],
    open(target) {
      this.target = target;
      this.isOpen = true;
      if (!this.el || !this.el.isConnected) {
        this.el = document.createElement('div');
        this.el.setAttribute('data-gfn', 'osk');
        this.el.addEventListener('mousedown', (e) => e.preventDefault());   // keep the box's focus
        this.el.addEventListener('click', (e) => {
          const k = e.target.closest('.k');
          if (k) { this.r = +k.dataset.r; this.c = +k.dataset.c; this.pressKey(this.grid[this.r][this.c]); }
        });
        document.body.appendChild(this.el);
      }
      this.el.style.display = '';
      this.r = 1; this.c = 0;
      this.render();
      target.scrollIntoView({ block: 'center' });
      showBar(OSK_HINT);
      send('osk-open');
    },
    close() {
      this.isOpen = false;
      if (this.el) this.el.style.display = 'none';
      showBar(PAGE_HINT);
      send('osk-close');
    },
    render() {
      const rows = LAYOUTS[this.layout].map((row) => row.split('').map((ch) => this.upper && this.layout === 'letters' ? ch.toUpperCase() : ch));
      rows.push([SHIFT, this.layout === 'letters' ? SYM : ABC, SPACE, DOTCOM, DEL, DONE]);
      this.grid = rows;
      this.r = Math.min(this.r, rows.length - 1);
      this.c = Math.min(this.c, rows[this.r].length - 1);
      const t = this.target;
      const shown = t ? (t.type === 'password' ? '•'.repeat(t.value.length) : t.value) : '';
      let h = `<div class="peek">${shown.replace(/&/g, '&amp;').replace(/</g, '&lt;') || '&nbsp;'}</div>`;
      rows.forEach((row, r) => {
        h += '<div class="row">' + row.map((k, c) => {
          const cls = ['k'];
          if ([SHIFT, SYM, ABC, DEL, DONE, DOTCOM].includes(k)) cls.push('wide');
          if (k === SPACE) cls.push('space');
          if (r === this.r && c === this.c) cls.push('on');
          if (k === SHIFT && this.upper) cls.push('lit');
          return `<div class="${cls.join(' ')}" data-r="${r}" data-c="${c}">${k.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</div>`;
        }).join('') + '</div>';
      });
      this.el.innerHTML = h;
    },
    move(dr, dc) {
      if (dr) {
        const from = this.grid[this.r].length;
        this.r = (this.r + dr + this.grid.length) % this.grid.length;
        // keep roughly the same place across rows of different lengths
        this.c = Math.min(this.grid[this.r].length - 1, Math.round(this.c * this.grid[this.r].length / from));
      }
      if (dc) this.c = (this.c + dc + this.grid[this.r].length) % this.grid[this.r].length;
      this.render();
    },
    pressKey(k) {
      const t = this.target;
      if (!t) return;
      if (k === SHIFT) { this.upper = !this.upper; }
      else if (k === SYM) { this.layout = 'symbols'; }
      else if (k === ABC) { this.layout = 'letters'; }
      else if (k === DEL) { deleteChar(t); }
      else if (k === DONE) { this.done(); return; }
      else if (k === HIDE) { this.close(); return; }
      else if (k === SPACE) { typeChar(t, ' '); }
      else if (k === DOTCOM) { for (const ch of '.com') typeChar(t, ch); }
      else { typeChar(t, k); if (this.upper && this.layout === 'letters') this.upper = false; }
      this.render();
    },
    done() {
      // Done: on to the next box, or (the last box) submit the form
      const t = this.target;
      this.close();
      const boxes = selectables().filter(isTextBox);
      const next = boxes[boxes.indexOf(t) + 1];
      if (next) { mark(next); osk.open(next); return; }
      const form = t.form;
      const submit = form ? form.querySelector('button[type=submit],input[type=submit],button:not([type])') : null;
      if (submit && visible(submit)) { mark(submit); submit.click(); }
      else if (form && form.requestSubmit) { try { form.requestSubmit(); } catch (e) { /* ignore */ } }
      else { const opts = { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true, cancelable: true }; t.dispatchEvent(new KeyboardEvent('keydown', opts)); t.dispatchEvent(new KeyboardEvent('keyup', opts)); }
    },
  };
  window.__gfnOsk = osk;

  // ---------- the controller ----------
  // standard mapping: 0 A, 1 B, 2 X, 3 Y, 4 LB, 5 RB, 8 View, 9 Menu, 12-15 D-pad
  const held = {};
  let exitSince = 0, lastMove = 0, firstAt = 0, lastDir = '';
  function edge(i, on) { const was = held[i]; held[i] = on; return on && !was; }
  function button(i) {
    if (osk.isOpen) {
      if (i === 0) osk.pressKey(osk.grid[osk.r][osk.c]);
      else if (i === 1) osk.close();
      else if (i === 2) osk.pressKey(DEL);
      else if (i === 3) osk.pressKey(SHIFT);
      else if (i === 4 || i === 5) osk.pressKey(osk.layout === 'letters' ? SYM : ABC);
      else if (i === 9) osk.done();
      return;
    }
    if (i === 0) { if (cur && cur.isConnected) press(cur); else move(0, 1); }
    else if (i === 1) history.back();
  }
  function direction(d) {
    const [dx, dy] = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] }[d];
    if (osk.isOpen) osk.move(dy, dx);
    else move(dx, dy);
  }
  function poll() {
    const pads = (navigator.getGamepads ? Array.from(navigator.getGamepads()) : []).filter(Boolean);
    const b = (i) => pads.some((p) => p.buttons[i] && p.buttons[i].pressed);
    const ax = (i) => pads.reduce((m, p) => (Math.abs(p.axes[i] || 0) > Math.abs(m) ? p.axes[i] : m), 0);
    // hold View + Menu: close the window
    if (b(8) && b(9)) {
      exitSince = exitSince || Date.now();
      if (Date.now() - exitSince > 1500) { exitSince = Infinity; send('close'); }
    } else exitSince = 0;
    for (const i of [0, 1, 2, 3, 4, 5, 9]) if (edge(i, b(i)) && !(b(8) && b(9))) button(i);
    let dir = '';
    if (b(12) || ax(1) < -0.6) dir = 'up';
    else if (b(13) || ax(1) > 0.6) dir = 'down';
    else if (b(14) || ax(0) < -0.6) dir = 'left';
    else if (b(15) || ax(0) > 0.6) dir = 'right';
    const now = Date.now();
    // one step per press; held, it repeats after a short pause
    if (dir && dir !== lastDir) { direction(dir); firstAt = lastMove = now; }
    else if (dir && now - firstAt > 400 && now - lastMove > 120) { direction(dir); lastMove = now; }
    lastDir = dir;
    requestAnimationFrame(poll);
  }
  window.__gfnPoll = poll;

  // ---------- a real keyboard and the mouse ----------
  document.addEventListener('keydown', (e) => {
    if (!e.isTrusted || !osk.isOpen) return;
    if (e.key === 'Escape') { e.preventDefault(); osk.close(); }
    else if (e.key === 'Enter') { e.preventDefault(); osk.done(); }
  }, true);
  document.addEventListener('focusin', (e) => {
    if (e.target.closest && e.target.closest('[data-gfn=osk]')) return;
    if (isTextBox(e.target) && !osk.isOpen && e.target !== osk.target) { mark(e.target); osk.open(e.target); }
  });

  // ---------- start ----------
  function start() {
    addStyle();
    showBar(PAGE_HINT);
    // the first sign-in box gets the focus and the keyboard
    const first = selectables().find(isTextBox);
    if (first) { mark(first); osk.open(first); } else { const all = selectables(); if (all.length) mark(all[0]); }
    requestAnimationFrame(poll);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  // pages that build their boxes after loading: give them the keyboard when they appear
  let tries = 0;
  const later = setInterval(() => {
    tries++;
    if (osk.isOpen || tries > 40) { if (tries > 40) clearInterval(later); return; }
    const box = selectables().find(isTextBox);
    if (box && document.activeElement !== box && (!cur || !cur.isConnected)) { mark(box); osk.open(box); clearInterval(later); }
  }, 500);
})();

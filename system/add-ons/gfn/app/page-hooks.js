function (cfg) {
  // Runs in NVIDIA's page itself, before its own scripts (preload.js puts it
  // there). Three things:
  //  1. the controller: while the app's own navigation is moving around the
  //     menus, the page doesn't see the controller (so a press isn't done
  //     twice); in a game (and with navigation off) it sees it as usual.
  //     preload.js decides, through <html data-gfn-pads="on">.
  //  2. the stream's resolution and frame rate: the request that starts a
  //     stream (".../v2/session") asks for the ones chosen in Settings.
  //     NVIDIA still only gives what the membership allows.
  //  3. the pages of games the player loads are passed on (to preload.js, then
  //     the app), so the game list knows your library.
  if (window.__gfnHooks) return;
  window.__gfnHooks = true;

  // ---------- Google's sign-in: what its scripts see is Firefox ----------
  // (main.js: Google turns away Chromium-based apps, but lets Firefox in)
  if (cfg.firefox) {
    const N = Navigator.prototype;
    const set = (k, v) => { try { Object.defineProperty(N, k, { configurable: true, enumerable: true, get: () => v }); } catch (e) { /* ignore */ } };
    const linux = /aarch64/.test(cfg.firefox) ? 'Linux aarch64' : 'Linux x86_64';
    set('userAgent', cfg.firefox);
    set('appVersion', '5.0 (X11)');
    set('platform', linux);
    set('oscpu', linux);
    set('vendor', '');
    set('vendorSub', '');
    set('productSub', '20100101');
    set('buildID', '20181001000000');
    // Chromium-only things Firefox doesn't have
    try { delete N.userAgentData; } catch (e) { /* ignore */ }
    try { delete window.chrome; } catch (e) { /* ignore */ }
    try { if ('chrome' in window) Object.defineProperty(window, 'chrome', { configurable: true, value: undefined }); } catch (e) { /* ignore */ }
  }

  // ---------- 1. the controller ----------
  const realGet = Navigator.prototype.getGamepads;
  const NONE = [null, null, null, null];
  const padsOn = () => !cfg.nav || document.documentElement.getAttribute('data-gfn-pads') === 'on';
  try {
    Object.defineProperty(Navigator.prototype, 'getGamepads', {
      configurable: true, writable: true,
      value: function getGamepads() { return padsOn() ? realGet.call(this) : NONE; },
    });
  } catch (e) { /* left as it is */ }

  // ---------- 2. resolution and frame rate ----------
  function patchSession(text) {
    if (!cfg.width && !cfg.fps) return text;
    let body;
    try { body = JSON.parse(text); } catch (e) { return text; }
    const srd = body && body.sessionRequestData;
    if (!srd) return text;
    const mons = Array.isArray(srd.clientRequestMonitorSettings) && srd.clientRequestMonitorSettings.length
      ? srd.clientRequestMonitorSettings : [{ monitorId: 0, positionX: 0, positionY: 0, dpi: 0, sdrHdrMode: 0, displayData: null, hdr10PlusGamingData: null }];
    for (const m of mons) {
      if (cfg.width) { m.widthInPixels = cfg.width; m.heightInPixels = cfg.height; }
      if (cfg.fps) m.framesPerSecond = cfg.fps;
    }
    srd.clientRequestMonitorSettings = mons;
    if (cfg.width && Array.isArray(srd.metaData)) {
      const phys = srd.metaData.find(x => x && x.key === 'clientPhysicalResolution');
      if (phys) phys.value = JSON.stringify({ horizontalPixels: cfg.width, verticalPixels: cfg.height });
    }
    return JSON.stringify(body);
  }
  const isSession = (url, method) => {
    if (String(method || 'GET').toUpperCase() !== 'POST') return false;
    try { return /\/v2\/session\/?$/.test(new URL(String(url), location.href).pathname); } catch (e) { return false; }
  };

  // ---------- 3. pages of games ----------
  function maybeGames(url, reqBody, text) {
    if (typeof text !== 'string' || text.length < 20 || text.indexOf('"variants"') < 0) return;
    const u = String(url);
    if (!/graphql|games\.geforce\.com|\/gfngames\//i.test(u)) return;
    const library = /LIBRARY|"library"|library/i.test(u + ' ' + (typeof reqBody === 'string' ? reqBody : ''));
    try { window.postMessage({ __gfnGames: true, url: u.slice(0, 2000), key: u.slice(0, 2000) + '|' + String(reqBody || '').slice(0, 500), library, text }, location.origin); } catch (e) { /* ignore */ }
  }

  const origFetch = window.fetch;
  window.fetch = async function (input, init) {
    const req = input instanceof Request ? input : null;
    const url = req ? req.url : String(input instanceof URL ? input.href : input);
    const method = (init && init.method) || (req && req.method) || 'GET';
    let body = init && init.body !== undefined ? init.body : undefined;
    if (isSession(url, method)) {
      try {
        if (body === undefined && req) body = await req.clone().text();
        if (typeof body === 'string') {
          const patched = patchSession(body);
          if (patched !== body) {
            input = req ? new Request(req, Object.assign({}, init || {}, { body: patched })) : input;
            init = req ? undefined : Object.assign({}, init || {}, { body: patched });
          }
        }
      } catch (e) { /* sent as it was */ }
    }
    const res = await origFetch.call(this, input, init);
    try {
      if (/graphql|games\.geforce\.com|\/gfngames\//i.test(url)) {
        res.clone().text().then(t => maybeGames(url, typeof body === 'string' ? body : '', t)).catch(() => {});
      }
    } catch (e) { /* ignore */ }
    return res;
  };

  const xo = XMLHttpRequest.prototype.open, xs = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (method, url) {
    this.__gfnM = method; this.__gfnU = String(url);
    return xo.apply(this, arguments);
  };
  XMLHttpRequest.prototype.send = function (body) {
    if (isSession(this.__gfnU, this.__gfnM) && typeof body === 'string') body = patchSession(body);
    if (/graphql|games\.geforce\.com|\/gfngames\//i.test(this.__gfnU || '')) {
      const url = this.__gfnU, sent = typeof body === 'string' ? body : '';
      this.addEventListener('load', () => {
        try { if (this.responseType === '' || this.responseType === 'text') maybeGames(url, sent, this.responseText); } catch (e) { /* ignore */ }
      });
    }
    return xs.call(this, body);
  };
}

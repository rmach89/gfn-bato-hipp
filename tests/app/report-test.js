// Report a problem: the app opens the issue page, attaches the zip to its
// file box, notices it was sent, writes the result and closes.
// Run: env -u NODE_OPTIONS xvfb-run -a node report-test.js
const { _electron: electron } = require(process.env.PLAYWRIGHT || 'playwright');
const fs = require('fs'), http = require('http'), path = require('path'), os = require('os');
let fails = 0;
const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
const H = fs.mkdtempSync(path.join(os.tmpdir(), 'gfnrep-'));
const ZIP = path.join(H, 'gfn-logs-test.zip');
fs.writeFileSync(ZIP, 'PK\x05\x06' + '\0'.repeat(18));          // an empty zip
fs.writeFileSync(path.join(H, 'about.txt'), 'GeForce NOW add-on 9.9.9\nSystem: Batocera 41, x86_64, X11\n');
const RESULT = path.join(H, 'result');
let got = null;
// a stand-in for GitHub's new-issue page: a hidden image-only box and the
// real attachment box, which reports what it was given
const page = `<!doctype html><title>New issue</title><h1>New issue</h1>
<input type="file" accept="image/*" id="img" hidden>
<textarea id="body"></textarea>
<input type="file" multiple id="att" style="display:none">
<button id="submit" onclick="location.href='/rmach89/gfn-bato-hipp/issues/42'">Submit new issue</button>
<script>
setTimeout(()=>{ /* GitHub builds its form after loading */ }, 300);
document.getElementById('att').addEventListener('change', e => {
  const f = e.target.files[0];
  fetch('/got?name=' + encodeURIComponent(f.name) + '&size=' + f.size);
  document.getElementById('body').value += '[' + f.name + '](uploaded)';
});
</script>`;
const srv = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/got') { got = { name: u.searchParams.get('name'), size: +u.searchParams.get('size') }; res.end('ok'); return; }
  if (u.pathname.endsWith('/issues/new')) { res.setHeader('Content-Type', 'text/html'); res.end(page); return; }
  if (/\/issues\/\d+$/.test(u.pathname)) { res.setHeader('Content-Type', 'text/html'); res.end('<h1>Issue #42</h1>'); return; }
  res.statusCode = 404; res.end();
}).listen(8766, async () => {
  const app = await electron.launch({
    executablePath: process.env.GFN_TEST_ELECTRON || '/tmp/rt/electron',
    args: ['--no-sandbox', '--gfn-report=' + ZIP],
    env: Object.assign({}, process.env, { GFN_HOME: H, GFN_APP_LOG: H + '/gfn.log', GFN_TEST_HOST: '127.0.0.1:8766',
      GFN_REPORT_URL: 'http://127.0.0.1:8766/rmach89/gfn-bato-hipp/issues/new', GFN_REPORT_ABOUT: path.join(H, 'about.txt'),
      GFN_REPORT_RESULT: RESULT }),
  });
  const win = await app.firstWindow();
  for (let i = 0; i < 40 && !got; i++) await new Promise(r => setTimeout(r, 250));
  ok(got && got.name === 'gfn-logs-test.zip' && got.size === 22, 'the zip is attached to the attachment box (not the image-only one): ' + JSON.stringify(got));
  const closed = new Promise(r => app.process().on('exit', r));
  await win.click('#submit').catch(() => {});
  const t = Date.now();
  await Promise.race([closed, new Promise(r => setTimeout(r, 15000))]);
  ok(Date.now() - t < 14000, 'the app closes after the report is sent');
  const result = fs.existsSync(RESULT) ? fs.readFileSync(RESULT, 'utf8').trim() : '';
  ok(/^sent http:\/\/127\.0\.0\.1:8766\/rmach89\/gfn-bato-hipp\/issues\/42$/.test(result), 'the result says sent, with the issue: ' + result);
  const logText = fs.readFileSync(H + '/gfn.log', 'utf8');
  ok(/report: gfn-logs-test\.zip attached/.test(logText) && /report sent/.test(logText), 'the log notes the attach and the send');
  // closing before Submit
  fs.rmSync(RESULT, { force: true }); got = null;
  const app2 = await electron.launch({
    executablePath: process.env.GFN_TEST_ELECTRON || '/tmp/rt/electron',
    args: ['--no-sandbox', '--gfn-report=' + ZIP],
    env: Object.assign({}, process.env, { GFN_HOME: H, GFN_APP_LOG: H + '/gfn2.log', GFN_TEST_HOST: '127.0.0.1:8766',
      GFN_REPORT_URL: 'http://127.0.0.1:8766/rmach89/gfn-bato-hipp/issues/new', GFN_REPORT_RESULT: RESULT }),
  });
  await app2.firstWindow();
  for (let i = 0; i < 40 && !got; i++) await new Promise(r => setTimeout(r, 250));
  await app2.evaluate(({ ipcMain }) => { ipcMain.emit('gfn-quit', {}, 'test: closed'); });
  await new Promise(r => setTimeout(r, 1500));
  const r2 = fs.existsSync(RESULT) ? fs.readFileSync(RESULT, 'utf8').trim() : '';
  ok(/^not sent/.test(r2), 'closing before Submit says not sent: ' + r2);
  await app2.close().catch(() => {});
  srv.close();
  console.log(fails ? `${fails} failed` : 'all passed');
  process.exit(fails ? 1 : 0);
});

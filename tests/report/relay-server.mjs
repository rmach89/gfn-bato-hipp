// The real relay (rmach89/ps5bato relay/worker.js) in Node, with a stand-in
// for GitHub that keeps the issues it's sent. Prints its port, then each issue
// GitHub got as one JSON line. GFN_RELAY_WORKER: where worker.js is
// (../../../ps5bato/relay/worker.js by default). GFN_RELAY_TOKEN="" turns the relay off.
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const WORKER = process.env.GFN_RELAY_WORKER || path.join(here, '..', '..', '..', 'ps5bato', 'relay', 'worker.js');
const worker = (await import(pathToFileURL(WORKER).href)).default;
const realFetch = globalThis.fetch;
let n = 40;
globalThis.fetch = async (input, init) => {
  const u = String(input instanceof Request ? input.url : input);
  const m = /^https:\/\/api\.github\.com\/repos\/([^/]+\/[^/]+)\/issues$/.exec(u);
  if (m) {
    const body = JSON.parse(init.body);
    console.log(JSON.stringify({ repository: m[1], auth: init.headers.Authorization, ...body }));
    n += 1;
    return new Response(JSON.stringify({ number: n, html_url: `https://github.com/${m[1]}/issues/${n}` }), { status: 201 });
  }
  return realFetch(input, init);
};
const kv = new Map();
const env = { GITHUB_TOKEN: process.env.GFN_RELAY_TOKEN ?? 'test-token', REPOSITORY: 'rmach89/ps5bato',
  LIMITS: { get: async k => kv.get(k) || null, put: async (k, v) => { kv.set(k, v); } } };
const server = http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) headers.set(k, Array.isArray(v) ? v.join(', ') : v);
  headers.set('CF-Connecting-IP', '203.0.113.7');
  const request = new Request(`http://127.0.0.1${req.url}`, { method: req.method, headers,
    body: ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(chunks) });
  const reply = await worker.fetch(request, env, { waitUntil() {} });
  res.writeHead(reply.status, Object.fromEntries(reply.headers));
  res.end(Buffer.from(await reply.arrayBuffer()));
});
server.listen(0, '127.0.0.1', () => console.log('PORT ' + server.address().port));

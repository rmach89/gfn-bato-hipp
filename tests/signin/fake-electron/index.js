const EventEmitter = require('events');
const calls = global.__calls = [];
class WC extends EventEmitter { constructor(){ super(); this.url='about:blank'; } loadURL(u){ this.url=u; calls.push('load '+u); } getURL(){ return this.url; } executeJavaScript(js){ calls.push('js '+js.slice(0,40).replace(/\n/g,' ')); return Promise.resolve(); } setWindowOpenHandler(f){ this.openHandler=f; } }
class BrowserWindow { constructor(o){ this.opts=o; this.webContents=new WC(); global.__win=this; } loadURL(u){ return this.webContents.loadURL(u); } }
const ses = { getUserAgent: () => 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) gfn-signin/1.0.0 Chrome/140.0.0.0 Electron/38.2.0 Safari/537.36', setUserAgent(u){ calls.push('ua '+u); }, setPermissionRequestHandler(){} };
module.exports = { app: { commandLine: { appendSwitch(){} }, whenReady: () => Promise.resolve(), on(){}, quit(){ calls.push('quit'); } }, BrowserWindow, session: { defaultSession: ses }, shell: {} };

# Sign-in window tests

- `test.js`: the on-screen keyboard and controller on a fake sign-in page (`page.html`), in Chrome with a simulated controller. Needs Playwright: `node test.js`.
- `rules-test.js`: which pages the window opens, and the hand-back to NVIDIA's app, with a stand-in for Electron: `mkdir -p /tmp/fe/node_modules && cp -r fake-electron /tmp/fe/node_modules/electron && NODE_PATH=/tmp/fe/node_modules node rules-test.js`.
- `drive.js`: the real sign-in window on a real Electron engine, on a virtual screen. Get the engine with `Signin-Engine.py`, start `servers.py <this folder>` (the fake sign-in page on 127.0.0.2:8800 and a stand-in for NVIDIA's app on localhost:8801), run the engine with `GFN_SIGNIN_TEST_HOST=127.0.0.2:8800 xvfb-run electron --no-sandbox --remote-debugging-port=9333 http://127.0.0.2:8800/fake.html`, then `node drive.js`.

# Sign-in window tests

- `test.js`: the on-screen keyboard and controller on a fake sign-in page (`page.html`), in Chrome with a simulated controller. Needs Playwright: `node test.js`.
- `rules-test.js`: which pages the window opens, and the hand-back to NVIDIA's app, with a stand-in for Electron: `mkdir -p /tmp/fe/node_modules && cp -r fake-electron /tmp/fe/node_modules/electron && NODE_PATH=/tmp/fe/node_modules node rules-test.js`.

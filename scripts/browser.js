// Starts a headless browser for check_pages.js and render_page.js, on Linux, Windows or macOS.
// playwright-core: `npm install playwright-core` in this folder or any folder above it, or set PLAYWRIGHT.
// Browser: an installed Chrome, Chromium or Edge is found by itself, or set CHROMIUM to its program file.
const fs = require('fs'), path = require('path');

function playwright() {
  for (const m of [process.env.PLAYWRIGHT, 'playwright-core', 'playwright', '/home/manolo/jade-glade-v2/src/node_modules/playwright-core']) {
    if (!m) continue;
    try { return require(m); } catch (e) { if (e.code !== 'MODULE_NOT_FOUND') throw e; }
  }
  throw new Error('playwright-core not found: run "npm install playwright-core" in the folder above the clone');
}

function browser() {
  const e = process.env, win = [e.PROGRAMFILES, e['PROGRAMFILES(X86)'], e.LOCALAPPDATA].filter(Boolean);
  const all = [e.CHROMIUM, '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    ...win.map(d => path.join(d, 'Google', 'Chrome', 'Application', 'chrome.exe')),
    ...win.map(d => path.join(d, 'Microsoft', 'Edge', 'Application', 'msedge.exe'))];
  const exe = all.find(f => f && fs.existsSync(f));
  if (!exe) throw new Error('no Chrome, Chromium or Edge found: set CHROMIUM to its program file');
  return exe;
}

exports.launch = async () => playwright().chromium.launch({ executablePath: browser(), args: ['--no-sandbox'] });

// Interactive demo video recorder for Recall (ContextCon).
// Run: node demo/web/record.mjs   (from ~/workspace/contextcon)
// Drives the live demo web page (demo/web/index.html) with REAL mouse
// clicks + REAL typed commands; every command runs the actual Recall
// CLI (fresh process) against the live Meko server. Output:
// demo-video.mp4 (H.264, 1280x720, < 5 min).
import { createRequire } from 'module';
import { spawn } from 'child_process';
import { fileURLToPath } from 'url';
import path from 'path';
import fs from 'fs';

const require = createRequire('/home/hatch/.npm-global/lib/node_modules/@playwright/mcp/node_modules/playwright-core/package.json');
const { chromium } = require('playwright-core');

const DIR = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(DIR, '..', '..');
const VIDEO_DIR = path.join(ROOT, 'tmp-video');
const SERVER_URL = 'http://127.0.0.1:8931/';

const COMMANDS = [
  // [command, hold-after-ms]
  ['init', 900],
  ['session-start s1-add-cart', 1800],
  ['remember decision "Cart totals are computed server-side, never trust the client total" --tags cart,security,pricing', 1800],
  ['bug "checkout 500 when cart has 0 items" "guard empty cart before calling the payment API" --files shop/checkout.py', 1800],
  ['remember preference "Fadli prefers Indonesian in user-facing messages, English in code comments" --tags language,ux', 1400],
  ['decide "Use SQLite for the demo shop database" --why "single file, zero setup, enough for <10k rows" --alternatives "Postgres (overkill for the demo)"', 1800],
  ['promote 1', 1400],
  ['session-end "cart rules + checkout bug documented"', 1200],
];

async function waitServer(timeoutMs = 20000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    try {
      const r = await fetch(SERVER_URL + 'api/health');
      if (r.ok) return true;
    } catch { /* not up yet */ }
    await new Promise(r => setTimeout(r, 500));
  }
  return false;
}

const server = spawn('python3', [path.join(DIR, 'server.py')], { cwd: ROOT, stdio: 'ignore' });
console.log('server pid', server.pid);
if (!(await waitServer())) {
  console.log('server did not come up'); server.kill(); process.exit(1);
}

const browser = await chromium.launch({
  executablePath: '/home/hatch/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required']
});
fs.mkdirSync(VIDEO_DIR, { recursive: true });
const context = await browser.newContext({
  viewport: { width: 1280, height: 720 },
  recordVideo: { dir: VIDEO_DIR, size: { width: 1280, height: 720 } }
});
const page = await context.newPage();
const errors = [];
page.on('pageerror', (e) => errors.push(String(e)));
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });

await page.goto(SERVER_URL);
await page.waitForTimeout(1200);
console.log('meko badge:', await page.locator('#meko-badge').textContent());

// Title hold so the viewer reads the header + verified panel.
await page.waitForTimeout(3000);

// --- Reset to a fresh state (wipes local store + Meko datapack) ---
await page.click('#reset-btn');
await page.waitForFunction(() => document.body.innerText.includes('fresh state ready'), null, { timeout: 15000 });
await page.waitForTimeout(1200);

// --- Session 1: teach ---
for (const [cmd, hold] of COMMANDS) {
  await page.click('#prompt');
  await page.keyboard.type(cmd, { delay: 28 });
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.__termIdle === true, null, { timeout: 90000 });
  await page.waitForTimeout(hold);
  console.log('ran:', cmd.slice(0, 60));
}

// --- Session 2: a FRESH process remembers everything ---
await page.evaluate(() => window.__divider('NEW PROCESS · SESSION 2 — nothing re-pasted'));
await page.waitForTimeout(900);
await page.click('#prompt');
await page.keyboard.type('session-start s2-fix-checkout-again', { delay: 28 });
await page.keyboard.press('Enter');
await page.waitForFunction(() => window.__termIdle === true, null, { timeout: 90000 });
await page.waitForTimeout(7000); // money shot: the brief
console.log('session 2 brief shown');

await page.click('#prompt');
await page.keyboard.type('ask "how do we handle checkout errors and cart totals?"', { delay: 28 });
await page.keyboard.press('Enter');
await page.waitForFunction(() => window.__termIdle === true, null, { timeout: 90000 });
await page.waitForTimeout(7000);
console.log('ask answered, footer shown:', await page.evaluate(() => document.getElementById('win').classList.contains('show')));

// --- Meko mirror proof ---
await page.click('#meko-btn');
await page.waitForTimeout(3000);
console.log('meko panel:', (await page.locator('#meko-body').innerText()).slice(0, 120));

// --- stats + traces ---
for (const [cmd, hold] of [['stats', 1500], ['traces', 2200]]) {
  await page.click('#prompt');
  await page.keyboard.type(cmd, { delay: 28 });
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.__termIdle === true, null, { timeout: 90000 });
  await page.waitForTimeout(hold);
}

// --- Outro hold ---
await page.waitForTimeout(4500);

await page.close();
const videoPath = await page.video().path();
console.log('raw video:', videoPath);
console.log('JS errors:', errors.length ? errors.join(' | ') : 'none');

await context.close();
await browser.close();
server.kill();
console.log('DONE');

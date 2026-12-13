// Capture frozen frames of docs/intro_card.html (?t=...) via one headless Edge over CDP.
// Usage: node scripts/capture_card_frames.mjs [fps=12] [seconds=16]
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { tmpdir } from 'node:os';

const fps = +(process.argv[2] ?? 12), secs = +(process.argv[3] ?? 16), N = Math.round(fps * secs);
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const page = pathToFileURL(resolve('docs/intro_card.html')).href;
const out = resolve('build/gif_frames'); mkdirSync(out, { recursive: true });
const port = 9333;
const proc = spawn(EDGE, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--remote-debugging-port=${port}`,
  `--user-data-dir=${tmpdir()}/edge-cdp-card`, '--window-size=1200,640', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));

let targets;
for (let i = 0; i < 50; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(200); } }
const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r));
let id = 0; const pending = new Map(), waiters = [];
ws.addEventListener('message', e => { const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result); pending.delete(m.id); }
  else if (m.method) waiters.filter(w => w.method === m.method).forEach(w => { w.fn(); waiters.splice(waiters.indexOf(w), 1); }); });
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const once = method => new Promise(fn => waiters.push({ method, fn }));

await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1200, height: 640, deviceScaleFactor: 1, mobile: false });
for (let i = 0; i < N; i++) {
  const f = `${out}/f${String(i).padStart(3, '0')}.png`;
  if (existsSync(f) && !process.argv.includes('--all')) continue;
  const loaded = once('Page.loadEventFired');
  await send('Page.navigate', { url: `${page}?t=${(i / fps).toFixed(4)}` });
  await loaded; await send('Runtime.evaluate', { expression: 'document.fonts.ready', awaitPromise: true });
  await sleep(120);
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(f, Buffer.from(data, 'base64'));
}
ws.close(); proc.kill();
console.log(`frames in ${out}`);

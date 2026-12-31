// Local Chrome smoke test without third-party packages or external downloads.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import { spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';

const root = path.resolve(import.meta.dirname, '..');
const chrome = [
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
].find(fs.existsSync);
if (!chrome) throw new Error('Chrome or Edge is required for the browser smoke test');

const server = http.createServer((request, response) => {
  const name = request.url?.split('?')[0].slice(1) || 'index.html';
  if (!['index.html', 'indexupdatedsrmachine3.html'].includes(name)) {
    response.writeHead(404).end();
    return;
  }
  response.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  fs.createReadStream(path.join(root, name)).pipe(response);
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const address = server.address();
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'sorting-machine-site-'));
const browserProcess = spawn(chrome, [
  '--headless=new', '--no-first-run', '--no-default-browser-check',
  '--disable-gpu', '--disable-gpu-sandbox', '--disable-software-rasterizer',
  '--remote-debugging-port=0', '--remote-allow-origins=*',
  `--user-data-dir=${profile}`,
  'about:blank',
], { stdio: ['ignore', 'ignore', 'pipe'] });
if (process.env.SITE_BROWSER_DEBUG) {
  browserProcess.stderr.on('data', data => console.error('browser', String(data).slice(0, 300)));
  browserProcess.on('exit', (code, signal) => console.error('browser exit', code, signal));
}

let socket;
try {
  let port;
  for (let attempt = 0; attempt < 100; attempt++) {
    const marker = path.join(profile, 'DevToolsActivePort');
    if (fs.existsSync(marker)) {
      port = Number(fs.readFileSync(marker, 'utf8').split('\n')[0]);
      break;
    }
    if (browserProcess.exitCode !== null) throw new Error('Browser exited before CDP started');
    await delay(100);
  }
  if (!port) throw new Error('Browser debugging port did not open');
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const target = targets.find(item => item.type === 'page');
  if (!target) throw new Error('Browser page target missing');
  socket = new WebSocket(target.webSocketDebuggerUrl);
  await Promise.race([new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.onerror = reject;
  }), delay(8000).then(() => { throw new Error('CDP socket did not open'); })]);
  let id = 0;
  const pending = new Map();
  socket.onmessage = event => {
    if (process.env.SITE_BROWSER_DEBUG) console.error('CDP message', String(event.data).slice(0, 160));
    const message = JSON.parse(event.data);
    if (!message.id) return;
    const entry = pending.get(message.id);
    if (!entry) return;
    pending.delete(message.id);
    message.error ? entry.reject(new Error(message.error.message)) : entry.resolve(message.result);
  };
  socket.onclose = event => {
    if (process.env.SITE_BROWSER_DEBUG) console.error('CDP closed', event.code, event.reason);
  };
  function command(method, params = {}) {
    return new Promise((resolve, reject) => {
      const next = ++id;
      const timeout = setTimeout(() => {
        pending.delete(next);
        reject(new Error(`CDP command timed out: ${method}`));
      }, 8000);
      pending.set(next, {
        resolve: value => { clearTimeout(timeout); resolve(value); },
        reject: error => { clearTimeout(timeout); reject(error); },
      });
      socket.send(JSON.stringify({ id: next, method, params }));
    });
  }
  async function evaluate(expression) {
    const result = await command('Runtime.evaluate', { expression, returnByValue: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
    return result.result.value;
  }
  async function waitFor(expression, expected, attempts = 40) {
    for (let index = 0; index < attempts; index++) {
      if ((await evaluate(expression)) === expected) return;
      await delay(100);
    }
    throw new Error(`Timed out waiting for ${expression} = ${expected}`);
  }
  async function navigate(name) {
    await command('Page.navigate', { url: `http://127.0.0.1:${address.port}/${name}` });
    await waitFor('document.readyState', 'complete');
    await waitFor('document.querySelectorAll("main section").length', 11);
  }

  await command('Page.enable');
  await navigate('index.html');
  if ((await evaluate('document.querySelectorAll("[data-download]").length')) !== 2)
    throw new Error('Canonical page download buttons missing');
  await command('Emulation.setDeviceMetricsOverride', {
    width: 390, height: 844, deviceScaleFactor: 1, mobile: true,
  });
  await delay(150);
  if ((await evaluate('getComputedStyle(document.querySelector(".menu")).display')) === 'none')
    throw new Error('Mobile menu is hidden');
  await command('Emulation.setEmulatedMedia', {
    features: [{ name: 'prefers-reduced-motion', value: 'reduce' }],
  });
  await waitFor('document.documentElement.classList.contains("still")', true);
  await evaluate('document.querySelector(".menu").click()');
  await waitFor('document.querySelector(".menu").getAttribute("aria-expanded")', 'true');
  await evaluate('document.querySelector(".menu").click()');
  await waitFor('document.querySelector(".menu").getAttribute("aria-expanded")', 'false');
  await navigate('indexupdatedsrmachine3.html');
  if ((await evaluate('document.querySelectorAll("[data-download]").length')) !== 2)
    throw new Error('Compatibility page download buttons missing');
  console.log('Chrome smoke passed: both pages, mobile menu, reduced motion, download controls');
} finally {
  socket?.close();
  browserProcess.kill();
  server.closeAllConnections();
  server.close();
}

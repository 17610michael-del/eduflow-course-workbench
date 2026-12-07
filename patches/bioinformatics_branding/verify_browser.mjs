// Run against a local export of the synthetic Flask staging pages and static files.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { resolve, sep } from 'node:path';

const [binary, directory] = process.argv.slice(2);
assert.ok(binary && directory, 'Pass Chromium executable and rendered directory');
const root = resolve(directory);
const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.png': 'image/png' };
const http = createServer(async (req, res) => {
  const pathname = new URL(req.url, 'http://127.0.0.1').pathname;
  const local = resolve(root, '.' + pathname);
  if (!local.startsWith(root + sep)) { res.writeHead(403).end(); return; }
  try {
    const data = await readFile(local);
    res.writeHead(200, { 'Content-Type': types[local.match(/\.\w+$/)?.[0]] ?? 'application/octet-stream' }).end(data);
  } catch { res.writeHead(404).end(); }
});
await new Promise(r => http.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${http.address().port}`;
const profile = await mkdtemp(resolve(tmpdir(), 'eduflow-brand-browser-'));
const proc = spawn(binary, [
  '--headless=new', '--disable-gpu', '--no-first-run', '--disable-background-networking',
  '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank',
], { stdio: 'ignore', windowsHide: true });
const retry = async (fn) => {
  for (let i = 0; i < 60; ++i) {
    try { const answer = await fn(); if (answer) return answer; } catch {}
    await new Promise(r => setTimeout(r, 100));
  }
  throw Error('Timed out waiting for browser state');
};
let ws;
try {
  const port = (await retry(() => readFile(resolve(profile, 'DevToolsActivePort'), 'utf8'))).split(/\r?\n/)[0];
  const list = await fetch(`http://127.0.0.1:${port}/json/list`).then(r => r.json());
  ws = new WebSocket(list.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((ok, fail) => { ws.addEventListener('open', ok, { once: true }); ws.addEventListener('error', fail, { once: true }); });
  const pending = new Map();
  ws.addEventListener('message', message => {
    const payload = JSON.parse(message.data);
    const task = pending.get(payload.id);
    if (!task) return;
    pending.delete(payload.id);
    if (payload.error) task.reject(payload.error);
    else task.resolve(payload.result);
  });
  let id = 0;
  const call = (method, params = {}) => new Promise((resolve, reject) => {
    const current = ++id;
    pending.set(current, { resolve, reject });
    ws.send(JSON.stringify({ id: current, method, params }));
  });
  const js = async expression => {
    const out = await call('Runtime.evaluate', { expression, returnByValue: true });
    if (out.exceptionDetails) throw Error(JSON.stringify(out.exceptionDetails));
    return out.result.value;
  };
  async function open(path) {
    await call('Page.navigate', { url: origin + path });
    await retry(() => js(`location.pathname === ${JSON.stringify(path)} && document.readyState === 'complete'`));
  }
  const state = `Array.from(document.querySelectorAll('[data-collapse-toggle]')).map(b => [b.getAttribute('aria-expanded'), document.getElementById(b.getAttribute('aria-controls')).hidden])`;
  const click = i => js(`document.querySelectorAll('[data-collapse-toggle]')[${i}].click();true`);
  const logoReady = `Array.from(document.querySelectorAll('footer.site-footer img')).every(i => i.complete && i.naturalWidth > 0) && document.querySelectorAll('footer.site-footer img').length === 2`;
  const togglesOnRight = `Array.from(document.querySelectorAll('[data-collapse-toggle]')).length === 2 && Array.from(document.querySelectorAll('[data-collapse-toggle]')).every(b => {
    const row = b.closest('.panel-heading');
    return row && row.getBoundingClientRect().right - b.getBoundingClientRect().right < 28 &&
      row.querySelector('h2').getBoundingClientRect().right <= b.getBoundingClientRect().left;
  })`;
  const toggleLabels = `Array.from(document.querySelectorAll('[data-collapse-toggle]')).map(b => b.textContent.trim().replace(/[^\\u4e00-\\u9fff]/g, ''))`;
  const compactToggles = `Array.from(document.querySelectorAll('[data-collapse-toggle]')).every(b => b.getBoundingClientRect().height <= 27)`;
  const footerAtBottom = `(() => {
    const footer = document.querySelector('footer.site-footer');
    const box = footer.getBoundingClientRect();
    return Math.abs(box.bottom + window.scrollY - Math.max(innerHeight, document.documentElement.scrollHeight)) < 3;
  })()`;
  const compactFooter = (height, badge) => `(() => {
    const footer = document.querySelector('footer.site-footer');
    const frames = [...footer.querySelectorAll('.site-footer-logo-frame')];
    return footer.getBoundingClientRect().height <= ${height} && frames.length === 2 && frames.every(frame => {
      const box = frame.getBoundingClientRect();
      const image = frame.querySelector('img').getBoundingClientRect();
      return box.height <= ${badge} && image.width > 16 && image.height > 16 &&
        image.top >= box.top - 1 && image.bottom <= box.bottom + 1 &&
        image.left >= box.left - 1 && image.right <= box.right + 1;
    });
  })()`;
  const footerHeight = `Math.round(document.querySelector('footer.site-footer').getBoundingClientRect().height)`;
  const desktopFooterCluster = `(() => {
    const footer = document.querySelector('footer.site-footer').getBoundingClientRect();
    const logos = document.querySelector('.site-footer-orgs').getBoundingClientRect();
    const meta = document.querySelector('.site-footer-meta').getBoundingClientRect();
    return logos.left > footer.left + footer.width * 0.40 &&
      meta.right > innerWidth - 68 && meta.left - logos.right < 48;
  })()`;
  const viewport = (width, height) => call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 600 });
  await viewport(1600, 1000);
  for (const path of ['/assignments.html', '/login.html', '/forgot.html']) {
    await open(path);
    await retry(() => js(logoReady));
    assert.equal(await js(footerAtBottom), true, `Footer bottom ${path}`);
    assert.equal(await js(desktopFooterCluster), true, `Footer desktop cluster ${path}`);
    assert.equal(await js(compactFooter(54, 34)), true, `Desktop footer <=54px with 34px badges ${path}`);
  }
  const desktopHeight = await js(footerHeight);
  await open('/assignments.html');
  assert.equal(await js("Math.abs(document.querySelector('footer.site-footer').getBoundingClientRect().bottom - innerHeight) < 3"), true, 'Short assignments page fits the viewport');
  assert.equal(await js(`(() => { const p = document.querySelector('main > .page'); const m = p.parentElement; return p.getBoundingClientRect().width >= Math.min(m.getBoundingClientRect().width, parseFloat(getComputedStyle(p).maxWidth) || 1300) - 1; })()`), true, 'Original content width is preserved');
  await js("const x = document.createElement('div'); x.style.height = '1600px'; document.querySelector('footer.site-footer').before(x); true");
  assert.equal(await js("document.querySelector('footer.site-footer').getBoundingClientRect().top > innerHeight"), true, 'Long content is not covered by footer');
  assert.equal(await js(footerAtBottom), true, 'Long page footer follows content');
  await viewport(1366, 900);
  await open('/home.html');
  await retry(() => js(logoReady));
  assert.equal(await js(togglesOnRight), true, 'Both buttons sit at end of their own heading');
  assert.equal(await js(compactToggles), true, 'Both controls are shorter than the old 28px buttons');
  assert.deepEqual(await js(toggleLabels), ['隐藏', '隐藏']);
  assert.deepEqual(await js(state), [['true', false], ['true', false]]);
  await click(0);
  assert.deepEqual(await js(state), [['false', true], ['true', false]]);
  assert.deepEqual(await js(toggleLabels), ['展开', '隐藏']);
  await click(1);
  assert.deepEqual(await js(state), [['false', true], ['false', true]]);
  await call('Page.reload');
  await retry(async () => (await js('document.readyState')) === 'complete' && (await js(state)).every(x => x[1]));
  assert.deepEqual(await js(toggleLabels), ['展开', '展开']);
  await click(0);
  assert.deepEqual(await js(state), [['true', false], ['false', true]]);
  await click(1);
  assert.deepEqual(await js(state), [['true', false], ['true', false]]);
  assert.equal(await js("!!document.querySelector('footer a[href=\"mailto:sen.wang@bua.edu.cn\"]')"), true);
  await viewport(390, 844);
  const noFooterOverflow = `(() => { const r = document.querySelector('footer.site-footer').getBoundingClientRect(); return r.left >= 0 && r.right <= window.innerWidth && document.querySelector('.site-footer-inner').scrollWidth <= r.width + 1; })()`;
  assert.equal(await js(noFooterOverflow), true);
  assert.equal(await js(togglesOnRight), true, 'Both buttons remain at end on mobile');
  await open('/assignments.html');
  await retry(() => js(logoReady));
  assert.equal(await js(footerAtBottom), true, 'Mobile assignments footer stays at page bottom');
  assert.equal(await js(compactFooter(76, 30)), true, 'Mobile assignments footer stays compact');
  await open('/login.html');
  await retry(() => js(logoReady));
  assert.equal(await js(noFooterOverflow), true);
  assert.equal(await js(compactFooter(76, 30)), true, 'Mobile footer stays compact without clipping');
  const mobileHeight = await js(footerHeight);
  console.log(`BROWSER_OK footer ${desktopHeight}px desktop/${mobileHeight}px mobile; 2 logos; 2 independent toggles; reload persistence`);
} finally {
  if (ws) ws.close();
  http.close();
  proc.kill();
  await new Promise(r => setTimeout(r, 500));
  await rm(profile, { recursive: true, force: true, maxRetries: 3 }).catch(() => {});
}

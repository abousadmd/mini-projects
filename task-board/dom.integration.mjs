import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { JSDOM } from 'jsdom';

const base = process.env.TASKBOARD_TEST_UI_URL;
if (!base || !/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(base)) {
  throw new Error('Set TASKBOARD_TEST_UI_URL to a disposable localhost task board.');
}
const html = await readFile(new URL('./dist/index.html', import.meta.url), 'utf8');
const script = html.match(/<script[^>]+src="([^"]+\.js)"/)?.[1];
assert.ok(script, 'Build the frontend before testing.');
const bundle = await readFile(new URL('./dist' + script, import.meta.url), 'utf8');
const title = 'DOM test ' + randomUUID().slice(0, 10);
let dom;
let offline = false;
const wait = async (predicate, message) => {
  for (let i = 0; i < 100; i++) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  throw new Error(message + " | " + (dom?.window.document.body.textContent || "").slice(0, 600));
};
function q(selector) { return dom.window.document.querySelector(selector); }
function status() { return q('[role="status"]')?.textContent; }
function card() {
  return [...dom.window.document.querySelectorAll('article')].find(node => node.textContent.includes(title));
}
function setInput(selector, value) {
  const el = q(selector);
  const { HTMLInputElement, Event } = dom.window;
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, value);
  el.dispatchEvent(new Event('input', { bubbles: true }));
}
function changeSelect(el, value) {
  el.value = value;
  el.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
}
async function mount() {
  dom?.window.close();
  dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', {
    url: base, runScripts: 'outside-only', pretendToBeVisual: true
  });
  dom.window.fetch = (path, options = {}) => {
    if (offline) return Promise.reject(new Error('Simulated offline connection'));
    const method = options.method || 'GET';
    const headers = new Headers(options.headers);
    if (method !== 'GET') headers.set('Origin', base);
    const { signal, ...rest } = options;
    const bridge = new AbortController();
    if (signal?.aborted) bridge.abort();
    signal?.addEventListener('abort', () => bridge.abort(), { once: true });
    return fetch(new URL(path, base), { ...rest, headers, signal: bridge.signal });
  };
  dom.window.eval(bundle);
  await wait(() => status() === 'Connected to the local task API.', 'API not connected');
}

try {
  // Use the actual HTTP endpoints, Vite proxy, and built React bundle.
  await mount();
  setInput('#title', title);
  q('button[type="submit"]').click();
  await wait(() => card() && status() === 'Connected to the local task API.', 'Task not added');
  changeSelect(card().querySelector('select'), 'doing');
  await wait(() => card()?.querySelector('select')?.value === 'doing' && status() === 'Connected to the local task API.', 'Task not moved');
  await mount();
  await wait(() => card()?.querySelector('select')?.value === 'doing', 'Move was not persisted after reload');
  setInput('#search', title);
  changeSelect(q('#filter'), 'todo');
  await wait(() => !card(), 'Status filter failed');
  changeSelect(q('#filter'), 'doing');
  await wait(() => !!card(), 'Matching task not shown');
  offline = true;
  [...dom.window.document.querySelectorAll('button')].find(b => b.textContent === 'Refresh').click();
  await wait(() => q('[role="alert"]')?.textContent.includes('Could not load tasks'), 'Missing error state');
  assert.equal(q('button[type="submit"]').disabled, true);
  offline = false;
  [...dom.window.document.querySelectorAll('button')].find(b => b.textContent === 'Refresh').click();
  await wait(() => status() === 'Connected to the local task API.', 'Refresh did not recover');
  card().querySelector('button').click();
  await wait(() => !card() && status() === 'Connected to the local task API.', 'Task not removed');
  await mount();
  assert.equal(card(), undefined, 'Removed task appeared after reload');
  const rejected = await fetch(base + '/api/tasks', {
    method: 'POST', headers: { Origin: 'http://example.invalid', 'Content-Type': 'application/json' },
    body: JSON.stringify({ title })
  });
  assert.equal(rejected.status, 403, 'Cross-origin mutation was not rejected');
  console.log('PASS: create, move, reload persistence, search/filter, outage recovery, remove, cross-origin rejection.');
} finally {
  dom?.window.close();
  // Clean only the synthetic test task, if a failed assertion left it behind.
  try {
    const rows = await (await fetch(base + '/api/tasks')).json();
    for (const row of rows.filter(row => row.title === title)) {
      await fetch(base + '/api/tasks/' + row.id, { method: 'DELETE', headers: { Origin: base } });
    }
  } catch { /* the disposable database remains isolated */ }
}

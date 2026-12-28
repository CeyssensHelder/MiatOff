// SPDX-License-Identifier: GPL-3.0-or-later
import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { once } from 'node:events';
import { createService } from './server.mjs';
import { defaults } from '../meters/designer/v3/model.mjs';

test('only explicit shares persist; snapshots are immutable, bounded, and expire', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'miatoff-shares-'));
  let server, clock = Date.now();
  async function start() {
    server = createService(directory, { now: () => clock });
    server.listen(0, '127.0.0.1'); await once(server, 'listening');
    return `http://127.0.0.1:${server.address().port}`;
  }
  async function stop() { const closed = once(server, 'close'); server.close(); await closed; }
  let base = await start();
  const request = (path, options) => fetch(base + path, options);
  const post = (doc, headers = {}) => request('/api/shares', {
    method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(doc),
  });
  try {
    assert.equal((await request('/api/workspace')).status, 404);
    assert.equal((await request('/api/shares')).status, 404);
    assert.equal((await post({kind: 'wrong'})).status, 400);
    assert.equal((await post('x'.repeat(8 * 1024 * 1024))).status, 413);
    assert.equal((await post(defaults(), { Origin: 'https://elsewhere.invalid' })).status, 403);
    const doc = defaults(), response = await post(doc);
    assert.equal(response.status, 201);
    const first = await response.json();
    const edited = structuredClone(doc); edited.themes[0].pages[0].name = 'Edited';
    const second = await (await post(edited)).json();
    assert.notEqual(first.id, second.id);
    const firstUrl = '/api/shares/' + first.id;
    assert.equal((await request(firstUrl, {method: 'PUT'})).status, 404);
    assert.deepEqual(await (await request(firstUrl)).json(), doc);
    const landing = await request('/s/' + first.id, {redirect: 'manual', headers: {'Sec-Fetch-Site': 'cross-site'}});
    assert.equal(landing.headers.get('location'), '/designer/index.html?online=1&share=' + first.id);
    await stop(); base = await start();
    assert.deepEqual(await (await request(firstUrl)).json(), doc);
    assert.deepEqual(await (await request('/api/shares/' + second.id)).json(), edited);
    clock = first.expires;
    assert.equal((await request(firstUrl)).status, 404);
    const forbiddenHost = await new Promise(resolve => {
      http.get(base + '/api/health', { headers: { Host: 'elsewhere.invalid' } }, res => { res.resume(); resolve(res.statusCode); });
    });
    assert.equal(forbiddenHost, 403);
    for (const path of ['/LICENSE', '/web/server.mjs', '/designer/%2e%2e/%2e%2e/LICENSE'])
      assert.equal((await request(path)).status, 404);
    assert.equal((await request('/', {redirect: 'manual'})).headers.get('location'), '/designer/index.html?online=1');
    assert.match(await (await request('/help')).text(), /Import layout/);
  } finally { await stop(); await rm(directory, { recursive: true, force: true }); }
});

test('public deployment accepts its configured HTTPS origin and bounds publishing', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'miatoff-public-'));
  const publicOrigin = 'https://design.example.test';
  const server = createService(directory, { publicOrigin });
  server.listen(0, '127.0.0.1'); await once(server, 'listening');
  const data = JSON.stringify(defaults());
  const post = (origin, host = 'design.example.test') => new Promise((resolve, reject) => {
    const req = http.request({ host: '127.0.0.1', port: server.address().port, method: 'POST', path: '/api/shares',
      headers: { Host: host, Origin: origin, 'Content-Type': 'application/json' } }, res => {
      res.resume(); resolve(res.statusCode);
    });
    req.on('error', reject); req.end(data);
  });
  try {
    assert.equal((await post('http://design.example.test')), 403);
    assert.equal((await post(publicOrigin, 'elsewhere.invalid')), 403);
    for (let i = 0; i < 12; i++) assert.equal((await post(publicOrigin)), 201);
    assert.equal((await post(publicOrigin)), 429);
  } finally {
    const closed = once(server, 'close'); server.close(); await closed;
    await rm(directory, { recursive: true, force: true });
  }
});

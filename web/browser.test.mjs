// SPDX-License-Identifier: GPL-3.0-or-later
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from '../meters/tests/v3/node_modules/playwright/index.mjs';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { once } from 'node:events';
import { createService } from './server.mjs';

const openProject = page => page.waitForFunction(() => !!window.__studio);
const saved = page => page.waitForFunction(() => document.querySelector('#save-status')?.textContent.includes('Saved in this browser'));
const title = page => page.evaluate(() => __studio.store.project.themes[0].pages[0].name);

test('drafts stay in their browser; downloaded layouts and links carry a fixed snapshot', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'miatoff-web-browser-'));
  const server = createService(directory);
  server.listen(0, '127.0.0.1'); await once(server, 'listening');
  const root = `http://127.0.0.1:${server.address().port}`;
  let browser;
  try {
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE });
    const first = await browser.newContext(); first.setDefaultTimeout(15000);
    const page = await first.newPage(), api = [];
    page.on('request', request => { if (new URL(request.url()).pathname.startsWith('/api/')) api.push(request.method()); });
    await page.goto(root + '/?test=1&db=share-test'); await openProject(page);
    await page.evaluate(() => __studio.command('Edit local layout', p => {
      p.themes[0].pages[0].name = 'My local page';
      p.assets.pixel = {width: 1, height: 1, data: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='};
      p.themes[0].pages[0].background = {...p.themes[0].background, kind: 'image', asset: 'pixel'};
    }));
    await saved(page);
    await page.reload(); await openProject(page); assert.equal(await title(page), 'My local page');
    const mobile = await first.newPage();
    await mobile.setViewportSize({ width: 390, height: 844 });
    await mobile.goto(root + '/?test=1&db=guide-test');
    await mobile.getByRole('link', { name: 'Import help', exact: true }).click();
    await mobile.getByRole('heading', { name: 'Use your design in MiatOff' }).waitFor();
    await mobile.close();
    assert.deepEqual(api, []);
    await page.locator('#export-open').click();
    const download = page.waitForEvent('download');
    await page.locator('#layout-download').click();
    const file = await download;
    assert.equal(file.suggestedFilename(), 'meters-layout.miatmeters');
    const layout = JSON.parse(await readFile(await file.path(), 'utf8'));
    assert.equal(layout.themes[0].pages[0].name, 'My local page');
    assert.ok(layout.assets.pixel.data.startsWith('data:image/png'));
    await page.locator('#layout-share').click();
    await page.locator('#layout-share-create').click();
    await page.locator('#layout-share-url').waitFor({state: 'visible'});
    const link = await page.locator('#layout-share-url').inputValue();
    assert.match(link, /\/s\/[0-9a-f-]{36}$/);
    assert.deepEqual(api, ['POST']);
    const second = await browser.newContext(); second.setDefaultTimeout(15000);
    const receiver = await second.newPage();
    await receiver.goto(link);
    // The short URL canonicalizes to a clean editor URL. Seed the test hook only at its destination.
    const destination = new URL(receiver.url()); destination.searchParams.set('test', '1'); destination.searchParams.set('db', 'share-test');
    await receiver.goto(destination.href); await openProject(receiver);
    await receiver.locator('#layout-incoming-open:enabled').waitFor();
    assert.notEqual(await title(receiver), 'My local page');
    const sharedDownload = receiver.waitForEvent('download');
    await receiver.locator('#layout-incoming-download').click();
    assert.deepEqual(JSON.parse(await readFile(await (await sharedDownload).path(), 'utf8')), layout);
    assert.notEqual(await title(receiver), 'My local page');
    await receiver.locator('#layout-incoming-open').click(); await saved(receiver);
    assert.equal(await title(receiver), 'My local page');
    await receiver.reload(); await openProject(receiver); assert.equal(await title(receiver), 'My local page');
    assert.equal(new URL(receiver.url()).searchParams.has('share'), false);
  } finally {
    if (browser) await browser.close();
    const closed = once(server, 'close'); server.close(); await closed;
    await rm(directory, { recursive: true, force: true });
  }
});

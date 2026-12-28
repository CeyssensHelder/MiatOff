// SPDX-License-Identifier: GPL-3.0-or-later
import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { DatabaseSync } from 'node:sqlite';
import { mkdirSync } from 'node:fs';
import { readFile, realpath } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { validate } from '../meters/designer/v3/model.mjs';

const assets = resolve(fileURLToPath(new URL('../meters/', import.meta.url)));
const MAX_LAYOUT = 8 * 1024 * 1024;
const MAX_STORAGE = 256 * 1024 * 1024;
const MAX_LINKS = 1000;
const LIFETIME = 30 * 86400 * 1000;
const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript', '.svg': 'image/svg+xml', '.ttf': 'font/ttf', '.png': 'image/png', '.jpg': 'image/jpeg', '.txt': 'text/plain' };
const idPattern = '[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}';
const sharePage = new RegExp(`^/s/(${idPattern})$`);
const shareEndpoint = new RegExp(`^/api/shares/(${idPattern})$`);

export function createService(directory, { now = Date.now, publicOrigin = null } = {}) {
  const originURL = publicOrigin && new URL(publicOrigin);
  if (originURL && (originURL.protocol !== 'https:' || publicOrigin !== originURL.origin))
    throw Error('MIATOFF_PUBLIC_ORIGIN must be an HTTPS origin, without a path or trailing slash');
  let activeUploads = 0;
  const publishedAt = [];
  mkdirSync(directory, { recursive: true });
  // Keep the previous development workspace database untouched.
  const db = new DatabaseSync(resolve(directory, 'shares.sqlite3'));
  db.exec(`PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;
    CREATE TABLE IF NOT EXISTS shares (id TEXT PRIMARY KEY, expires INTEGER NOT NULL, size INTEGER NOT NULL, body TEXT NOT NULL);`);
  const purge = db.prepare('DELETE FROM shares WHERE expires <= ?');
  purge.run(now());
  const cleanup = setInterval(() => purge.run(now()), 3600000);
  cleanup.unref();
  const get = db.prepare('SELECT body FROM shares WHERE id=? AND expires>?');
  function publish(raw) {
    const body = JSON.stringify(raw), size = Buffer.byteLength(body), created = now();
    const id = randomUUID(), expires = created + LIFETIME;
    db.exec('BEGIN IMMEDIATE');
    try {
      purge.run(created);
      const usage = db.prepare('SELECT COUNT(*) AS links, COALESCE(SUM(size), 0) AS bytes FROM shares').get();
      if (usage.links >= MAX_LINKS || usage.bytes + size > MAX_STORAGE) {
        db.exec('COMMIT');
        return null;
      }
      db.prepare('INSERT INTO shares VALUES (?, ?, ?, ?)').run(id, expires, size, body);
      db.exec('COMMIT');
      return { id, expires };
    } catch (error) { db.exec('ROLLBACK'); throw error; }
  }
  const json = (res, status, value) => {
    res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    res.end(JSON.stringify(value));
  };
  const redirect = (res, location) => {
    res.writeHead(302, { Location: location, 'Cache-Control': 'no-store' }); res.end();
  };
  const server = http.createServer(async (req, res) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('Content-Security-Policy', "frame-ancestors 'self'");
    try {
      const port = server.address().port;
      const localHost = [`localhost:${port}`, `127.0.0.1:${port}`].includes(req.headers.host);
      const publicHost = originURL && req.headers.host === originURL.host;
      if (!localHost && !publicHost) return json(res, 403, { error: 'Untrusted Host' });
      const origin = publicHost ? originURL.origin : `http://${req.headers.host}`;
      const url = new URL(req.url, origin), path = url.pathname;
      if (path.startsWith('/api/') && (
        (req.headers.origin && req.headers.origin !== origin) ||
        (req.headers['sec-fetch-site'] && !['same-origin', 'none'].includes(req.headers['sec-fetch-site']))
      )) return json(res, 403, { error: 'Cross-origin request refused' });
      if (path === '/api/health' && req.method === 'GET') return json(res, 200, { status: 'ok' });
      const share = shareEndpoint.exec(path);
      if (share && req.method === 'GET') {
        const saved = get.get(share[1], now());
        if (!saved) return json(res, 404, { error: 'This layout link does not exist or has expired.' });
        res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
        return res.end(saved.body);
      }
      if (path === '/api/shares' && req.method === 'POST') {
        if (publicHost && req.headers.origin !== origin) return json(res, 403, { error: 'Use the public editor to create links.' });
        if (req.headers['content-type'] !== 'application/json') return json(res, 415, { error: 'Use application/json' });
        if (Number(req.headers['content-length']) > MAX_LAYOUT) { req.resume(); return json(res, 413, { error: 'Layout exceeds 8 MiB' }); }
        while (publishedAt.length && publishedAt[0] <= now() - 60000) publishedAt.shift();
        if (activeUploads >= 4 || (publicHost && publishedAt.length >= 12)) {
          res.setHeader('Retry-After', '60');
          req.resume();
          return json(res, 429, { error: 'Sharing is busy. Try again in a minute or download the layout.' });
        }
        activeUploads++;
        try {
          let size = 0; const chunks = [];
          for await (const chunk of req.iterator({ destroyOnReturn: false })) {
            size += chunk.length;
            if (size > MAX_LAYOUT) { req.resume(); return json(res, 413, { error: 'Layout exceeds 8 MiB' }); }
            chunks.push(chunk);
          }
          let layout;
          try { layout = JSON.parse(Buffer.concat(chunks).toString('utf8')); validate(layout); }
          catch (error) { return json(res, 400, { error: error.message }); }
          if (publicHost && publishedAt.length >= 12) {
            res.setHeader('Retry-After', '60');
            return json(res, 429, { error: 'Sharing is busy. Try again in a minute or download the layout.' });
          }
          const published = publish(layout);
          if (!published) return json(res, 507, { error: 'Share storage is full. Download the layout instead.' });
          if (publicHost) publishedAt.push(now());
          return json(res, 201, published);
        } finally { activeUploads--; }
      }
      if (path.startsWith('/api/')) return json(res, 404, { error: 'Unknown endpoint' });
      if (!['GET', 'HEAD'].includes(req.method)) return json(res, 405, { error: 'Method not allowed' });
      const landing = sharePage.exec(path);
      if (landing) return redirect(res, '/designer/index.html?online=1&share=' + landing[1]);
      if (path === '/' || (path === '/designer/index.html' && url.searchParams.get('online') !== '1')) {
        url.pathname = '/designer/index.html';
        url.searchParams.set('online', '1');
        url.searchParams.delete('storage');
        return redirect(res, url.pathname + url.search);
      }
      if (path === '/help') return redirect(res, '/designer/import-guide.html');
      if (path === '/license' || path === '/notices') {
        const file = path === '/license' ? 'LICENSE' : 'NOTICE';
        const data = await readFile(new URL('../' + file, import.meta.url));
        res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
        return res.end(req.method === 'HEAD' ? undefined : data);
      }
      const decoded = decodeURIComponent(path);
      if (!/^\/(designer|fonts)\//.test(decoded)) return json(res, 404, { error: 'Not found' });
      const file = await realpath(resolve(assets, '.' + decoded));
      const type = types[extname(file)];
      if (!type || !['designer', 'fonts'].some(folder => file.startsWith(resolve(assets, folder) + sep)))
        return json(res, 404, { error: 'Not found' });
      const data = await readFile(file);
      res.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-cache' });
      res.end(req.method === 'HEAD' ? undefined : data);
    } catch (error) {
      if (res.headersSent || res.destroyed) return;
      if (['ENOENT', 'EISDIR', 'ENOTDIR'].includes(error.code)) return json(res, 404, { error: 'Not found' });
      if (error instanceof URIError) return json(res, 400, { error: 'Invalid path' });
      console.error(error);
      json(res, 500, { error: 'Layout service could not complete the request.' });
    }
  });
  server.requestTimeout = 15000;
  server.headersTimeout = 10000;
  server.on('close', () => { clearInterval(cleanup); db.close(); });
  return server;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const server = createService(process.env.MIATOFF_WEB_DATA ?? './.miatoff-web', {
    publicOrigin: process.env.MIATOFF_PUBLIC_ORIGIN,
  });
  server.listen(Number(process.env.PORT ?? 8080), process.env.HOST ?? '127.0.0.1', () => {
    console.log(`MiatOff online editor: http://localhost:${server.address().port}`);
  });
  for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => server.close());
}

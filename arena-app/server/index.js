'use strict';

const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const zlib = require('zlib');
const { URL } = require('url');
const { WebSocketServer } = require('ws');
const { RoomManager } = require('./room_manager');
const { createPasscodeStore } = require('./passcode_store');

const PUBLIC_DIR = path.join(__dirname, '..', 'public');
const DOCS_DIR = path.join(__dirname, '..', 'docs');

const DOC_MAP = {
  rules: '赛程与比赛规则.md',
  'code-spec': 'AI代码规范.md',
  guide: '参赛指导手册.md',
  'starter-prompt': '官方初始提示词.md',
};

const STARTED_AT = Date.now();
const SECURITY_HEADERS = {
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'SAMEORIGIN',
  'Referrer-Policy': 'no-referrer',
};

function sanitizeErrorMessage(err) {
  const raw = err && err.message ? err.message : String(err || '请求处理失败');
  return raw.replace(/[A-Za-z]:\\[^\s'"]+|\/(?:opt|etc|home|root|var|usr|tmp)\/[^\s'"]+/g, '[internal]');
}

function getClientIp(req) {
  const fwd = req.headers['x-forwarded-for'];
  if (typeof fwd === 'string' && fwd.trim()) return fwd.split(',')[0].trim();
  return req.socket?.remoteAddress || 'unknown';
}

function isLoopbackIp(ip) {
  return ip === '127.0.0.1' || ip === '::1' || ip === '::ffff:127.0.0.1';
}

function createRateLimiter(limitPerMin) {
  const hits = new Map();
  return ip => {
    if (isLoopbackIp(ip)) return true;
    const now = Date.now();
    const arr = (hits.get(ip) || []).filter(t => now - t < 60_000);
    if (arr.length >= limitPerMin) {
      hits.set(ip, arr);
      return false;
    }
    arr.push(now);
    hits.set(ip, arr);
    return true;
  };
}

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
};

function readJsonBody(req, maxBytes = 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    req.on('data', chunk => {
      total += chunk.length;
      if (total > maxBytes) {
        reject(new Error('请求体过大（超过 1 MB 上限）。'));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      const text = Buffer.concat(chunks).toString('utf8');
      if (!text.trim()) return resolve({});
      try {
        resolve(JSON.parse(text));
      } catch (_) {
        reject(new Error('无效的 JSON 请求格式。'));
      }
    });
    req.on('error', reject);
  });
}

function canGzip(req) {
  return Boolean(req && /\bgzip\b/i.test(req.headers['accept-encoding'] || ''));
}

function sendJson(res, status, obj, req = null) {
  const buf = Buffer.from(JSON.stringify(obj), 'utf8');
  if (buf.length >= 1024 && canGzip(req)) {
    const gz = zlib.gzipSync(buf, { level: 6 });
    res.writeHead(status, {
      ...SECURITY_HEADERS,
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Encoding': 'gzip',
      'Vary': 'Accept-Encoding',
      'Cache-Control': 'no-store',
    });
    res.end(gz);
    return;
  }
  res.writeHead(status, {
    ...SECURITY_HEADERS,
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(buf);
}

function sendPrecompressedJson(res, status, wire, req = null) {
  if (wire.gzBuf && canGzip(req)) {
    res.writeHead(status, {
      ...SECURITY_HEADERS,
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Encoding': 'gzip',
      'Vary': 'Accept-Encoding',
      'Cache-Control': 'no-store',
    });
    res.end(wire.gzBuf);
    return;
  }
  res.writeHead(status, {
    ...SECURITY_HEADERS,
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(wire.jsonBuf);
}

function createArenaServer(opts = {}) {
  const manager = new RoomManager(opts);
  const passcodeStore = createPasscodeStore(opts);
  const limitRoomCreate = createRateLimiter(15);
  const limitPreflight = createRateLimiter(40);

  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
      const p = url.pathname;
      const clientIp = getClientIp(req);

      if (req.method === 'GET' && p === '/healthz') {
        return sendJson(res, 200, {
          ok: true,
          uptimeSec: Math.round((Date.now() - STARTED_AT) / 1000),
        });
      }

      if (req.method === 'GET' && p === '/api/config') {
        return sendJson(res, 200, {
          requirePasscode: passcodeStore.isEnabled(),
          oneTimePasscode: true,
          defaultGamesPerRound: 10,
          defaultMaxGameSec: 120,
          maxIterationMinutes: 60,
        });
      }

      // 1) Docs API
      if (req.method === 'GET' && p.startsWith('/api/docs/')) {
        const slug = p.slice('/api/docs/'.length);
        const fileName = DOC_MAP[slug];
        if (!fileName) return sendJson(res, 404, { error: '文档不存在' });
        const full = path.join(DOCS_DIR, fileName);
        if (!fs.existsSync(full)) return sendJson(res, 404, { error: '文档尚未生成' });
        const content = fs.readFileSync(full, 'utf8');
        return sendJson(res, 200, { slug, title: fileName.replace(/\.md$/, ''), content }, req);
      }

      // 2) Create Room
      if (req.method === 'POST' && p === '/api/rooms') {
        if (!limitRoomCreate(clientIp)) {
          return sendJson(res, 429, { error: '建房过于频繁，请 1 分钟后再试。' });
        }
        const body = await readJsonBody(req);
        if (passcodeStore.isEnabled() && !passcodeStore.peekValid(body.passcode)) {
          return sendJson(res, 403, { error: '建房口令无效或已被使用销毁，请向管理员领取新的一次性口令。' });
        }
        const { room, token, seatId } = manager.createRoom(body);
        if (passcodeStore.isEnabled()) {
          const burned = passcodeStore.consume(body.passcode, {
            roomCode: room.code,
            host: String(body.nickname || '房主').slice(0, 24),
          });
          if (!burned) {
            manager.rooms.delete(room.code);
            return sendJson(res, 403, { error: '建房口令无效或已被使用销毁，请向管理员领取新的一次性口令。' });
          }
        }
        return sendJson(res, 201, {
          code: room.code,
          token,
          seatId,
          state: manager.serializeRoomState(room, token),
        });
      }

      // Match /api/rooms/:code...
      const mRoom = /^\/api\/rooms\/([A-Za-z0-9]+)(?:\/(.*))?$/.exec(p);
      if (mRoom) {
        const code = mRoom[1].toUpperCase();
        const sub = mRoom[2] || '';

        if (req.method === 'GET' && sub === '') {
          const room = manager.getRoom(code);
          if (!room) return sendJson(res, 404, { error: '房间不存在' });
          const token = url.searchParams.get('token');
          return sendJson(res, 200, manager.serializeRoomState(room, token));
        }

        if (req.method === 'POST' && sub === 'join') {
          const body = await readJsonBody(req);
          const joined = manager.joinRoom(code, body);
          return sendJson(res, 200, {
            code: joined.room.code,
            token: joined.token,
            role: joined.role,
            seatId: joined.seatId,
            state: manager.serializeRoomState(joined.room, joined.token),
          });
        }

        if (req.method === 'POST' && sub === 'leave') {
          const body = await readJsonBody(req);
          const result = manager.leaveRoom(code, body.token);
          return sendJson(res, 200, result);
        }

        if (req.method === 'POST' && sub === 'capacity') {
          const body = await readJsonBody(req);
          const cap = manager.adjustCapacity(code, body.token, body.capacity);
          return sendJson(res, 200, { ok: true, seatCapacity: cap });
        }

        if (req.method === 'POST' && sub === 'map-size') {
          const body = await readJsonBody(req);
          const mapRes = manager.setMapSize(code, body.token, body.mapSize);
          return sendJson(res, 200, { ok: true, ...mapRes });
        }

        if (req.method === 'POST' && sub === 'preflight') {
          if (!limitPreflight(clientIp)) {
            return sendJson(res, 429, { error: '上传预检过于频繁，请稍后再试。' });
          }
          const body = await readJsonBody(req);
          const report = await manager.uploadAndPreflight(code, body.token, body);
          return sendJson(res, 200, report);
        }

        if (req.method === 'POST' && sub === 'carryover') {
          const body = await readJsonBody(req);
          manager.usePreviousVersion(code, body.token, body);
          return sendJson(res, 200, { ok: true });
        }

        if (req.method === 'POST' && sub === 'ready') {
          const body = await readJsonBody(req);
          manager.setReady(code, body.token, body.ready, body);
          return sendJson(res, 200, { ok: true });
        }

        if (req.method === 'POST' && sub === 'start') {
          const body = await readJsonBody(req);
          await manager.startRound(code, body.token);
          return sendJson(res, 200, { ok: true });
        }

        if (req.method === 'POST' && sub === 'playback') {
          const body = await readJsonBody(req);
          manager.setPlaybackControl(code, body.token, body);
          return sendJson(res, 200, { ok: true });
        }

        if (req.method === 'GET' && sub === 'live-game') {
          const rNo = url.searchParams.get('round');
          const gNo = url.searchParams.get('game');
          return sendPrecompressedJson(res, 200, manager.getLiveOrReplayPackWire(code, rNo, gNo), req);
        }

        if (req.method === 'GET' && sub === 'replay') {
          const rNo = url.searchParams.get('round');
          const gNo = url.searchParams.get('game');
          if (url.searchParams.get('format') === 'packed') {
            return sendPrecompressedJson(res, 200, manager.getLiveOrReplayPackWire(code, rNo, gNo), req);
          }
          return sendJson(res, 200, manager.getGameReplay(code, rNo, gNo), req);
        }

        if (req.method === 'GET' && sub === 'diagnostic') {
          const token = url.searchParams.get('token');
          const roundNo = url.searchParams.get('round');
          const format = url.searchParams.get('format') || 'json';
          const diag = manager.getDiagnostic(code, token, roundNo);
          if (format === 'md') {
            res.writeHead(200, {
              ...SECURITY_HEADERS,
              'Content-Type': 'text/markdown; charset=utf-8',
              'Content-Disposition': `attachment; filename="diag_${code}_R${roundNo}.md"`,
              'Cache-Control': 'no-store',
            });
            res.end(diag.markdown);
            return;
          }
          return sendJson(res, 200, diag, req);
        }

        if (req.method === 'GET' && sub === 'audit') {
          const token = url.searchParams.get('token');
          return sendJson(res, 200, { players: manager.getPostMatchAudit(code, token) }, req);
        }

        return sendJson(res, 404, { error: '未知房间接口' });
      }

      // 3) Static files from public/
      let rel = p === '/' ? '/index.html' : p;
      rel = path.normalize(rel).replace(/^(\.\.[/\\])+/, '');
      const filePath = path.join(PUBLIC_DIR, rel);
      if (!filePath.startsWith(PUBLIC_DIR) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('404 Not Found');
        return;
      }

      const ext = path.extname(filePath).toLowerCase();
      const rawBuf = fs.readFileSync(filePath);
      const isText = ext === '.html' || ext === '.css' || ext === '.js' || ext === '.json' || ext === '.md' || ext === '.svg';
      if (isText && rawBuf.length >= 1024 && canGzip(req)) {
        const gz = zlib.gzipSync(rawBuf, { level: 6 });
        res.writeHead(200, {
          ...SECURITY_HEADERS,
          'Content-Type': MIME_TYPES[ext] || 'application/octet-stream',
          'Content-Encoding': 'gzip',
          'Vary': 'Accept-Encoding',
          'Cache-Control': 'no-cache, must-revalidate',
        });
        res.end(gz);
        return;
      }
      res.writeHead(200, {
        ...SECURITY_HEADERS,
        'Content-Type': MIME_TYPES[ext] || 'application/octet-stream',
        'Cache-Control': 'no-cache, must-revalidate',
      });
      res.end(rawBuf);
    } catch (err) {
      sendJson(res, 400, { error: sanitizeErrorMessage(err) });
    }
  });

  const wss = new WebSocketServer({ server, path: '/ws', perMessageDeflate: true });
  const heartbeat = setInterval(() => {
    for (const ws of wss.clients) {
      if (ws.isAlive === false) {
        ws.terminate();
        continue;
      }
      ws.isAlive = false;
      try { ws.ping(); } catch (_) {}
    }
  }, 25_000);
  wss.on('close', () => {
    clearInterval(heartbeat);
    if (typeof manager.destroy === 'function') manager.destroy();
  });

  wss.on('connection', (ws, req) => {
    ws.isAlive = true;
    ws.on('pong', () => { ws.isAlive = true; });
    try {
      const url = new URL(req.url, 'http://localhost');
      const code = url.searchParams.get('code');
      const token = url.searchParams.get('token');
      manager.attachSocket(code, token, ws);
    } catch (_) {
      ws.close();
    }
  });

  return { server, wss, manager };
}

if (require.main === module) {
  const PORT = Number(process.env.PORT) || 3100;
  const { server } = createArenaServer();
  server.listen(PORT, '0.0.0.0', () => {
    console.log(`\n=== LLM Tank Co-Creator Arena Server Ready ===`);
    console.log(`Local : http://localhost:${PORT}`);
    const nets = os.networkInterfaces();
    for (const ifaces of Object.values(nets)) {
      for (const info of ifaces || []) {
        if (info.family === 'IPv4' && !info.internal) {
          console.log(`LAN   : http://${info.address}:${PORT}`);
        }
      }
    }
    console.log(`Docs  : 赛程规则 / 代码规范 / 参赛手册已内置于页面右上角\n`);
  });
}

module.exports = { createArenaServer };

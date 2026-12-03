'use strict';

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const CODE_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

function normalizeCode(code) {
  return String(code || '').trim().toUpperCase();
}

function generatePasscode(prefix = 'TANK') {
  const bytes = crypto.randomBytes(8);
  const chars = [...bytes].map(b => CODE_CHARS[b % CODE_CHARS.length]).join('');
  return `${String(prefix || 'TANK').trim().toUpperCase()}-${chars.slice(0, 4)}-${chars.slice(4, 8)}`;
}

function normalizeScope(scope) {
  return scope === 'ladder' ? 'ladder' : 'room';
}

function emptyStore() {
  return { mode: 'one-time', active: [], used: [] };
}

function loadStoreFile(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return emptyStore();
  try {
    const raw = fs.readFileSync(filePath, 'utf8');
    if (!raw.trim()) return emptyStore();
    const parsed = JSON.parse(raw);
    const active = Array.isArray(parsed.active)
      ? parsed.active
          .filter(x => x && typeof x.code === 'string' && x.code.trim())
          .map(x => ({
            code: normalizeCode(x.code),
            scope: normalizeScope(x.scope),
            createdAt: x.createdAt || null,
            note: x.note ? String(x.note) : '',
          }))
      : [];
    const used = Array.isArray(parsed.used) ? parsed.used.slice(-200) : [];
    return { mode: 'one-time', active, used };
  } catch (err) {
    throw new Error(`口令库文件读取失败: ${err.message}`);
  }
}

function saveStoreFile(filePath, data) {
  const dir = path.dirname(filePath);
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  }
  const normalized = {
    mode: 'one-time',
    active: Array.isArray(data.active) ? data.active : [],
    used: Array.isArray(data.used) ? data.used.slice(-200) : [],
  };
  const tmp = `${filePath}.tmp.${process.pid}.${Date.now()}`;
  fs.writeFileSync(tmp, JSON.stringify(normalized, null, 2) + '\n', { encoding: 'utf8', mode: 0o600 });
  fs.renameSync(tmp, filePath);
  try {
    fs.chmodSync(filePath, 0o600);
  } catch (_) {
    // Windows NTFS ignores POSIX chmod bits cleanly
  }
}

function createPasscodeStore(opts = {}) {
  const passcodeFile = String(opts.passcodeFile ?? process.env.ARENA_PASSCODE_FILE ?? '').trim();
  const staticPasscode = String(opts.passcode ?? process.env.ARENA_PASSCODE ?? '').trim();

  if (passcodeFile) {
    const inspectScope = (input, requiredScope) => {
      const norm = normalizeCode(input);
      if (!norm) return { ok: false, reason: 'missing' };
      const store = loadStoreFile(passcodeFile);
      const entry = store.active.find(x => x.code === norm);
      if (!entry) return { ok: false, reason: 'not_found' };
      const entryScope = normalizeScope(entry.scope);
      if (requiredScope && entryScope !== normalizeScope(requiredScope)) {
        return { ok: false, reason: 'wrong_scope', actualScope: entryScope };
      }
      return { ok: true, scope: entryScope };
    };
    return {
      mode: 'file-one-time',
      filePath: passcodeFile,
      isEnabled() {
        return true;
      },
      inspect(input, requiredScope = null) {
        return inspectScope(input, requiredScope);
      },
      peekValid(input, requiredScope = null) {
        return inspectScope(input, requiredScope).ok;
      },
      consume(input, meta = {}) {
        const norm = normalizeCode(input);
        if (!norm) return false;
        const store = loadStoreFile(passcodeFile);
        const idx = store.active.findIndex(x => x.code === norm);
        if (idx === -1) return false;
        const entry = store.active[idx];
        const entryScope = normalizeScope(entry.scope);
        if (meta.scope && entryScope !== normalizeScope(meta.scope)) {
          return false;
        }
        store.active.splice(idx, 1);
        store.used.push({
          code: norm,
          scope: entryScope,
          usedAt: new Date().toISOString(),
          roomCode: String(meta.roomCode || ''),
          host: String(meta.host || ''),
          note: entry.note || '',
        });
        if (store.used.length > 200) {
          store.used = store.used.slice(-200);
        }
        saveStoreFile(passcodeFile, store);
        return true;
      },
    };
  }

  if (staticPasscode) {
    const memoryCodes = new Set(
      staticPasscode
        .split(',')
        .map(normalizeCode)
        .filter(Boolean)
    );
    const inferEnvScope = norm => {
      if (norm.startsWith('RANK-') || norm.startsWith('LADDER-')) return 'ladder';
      if (norm.startsWith('TANK-')) return 'room';
      return null; // arbitrary custom test codes work anywhere
    };
    const inspectEnv = (input, requiredScope) => {
      const norm = normalizeCode(input);
      if (!norm || !memoryCodes.has(norm)) return { ok: false, reason: 'not_found' };
      const sc = inferEnvScope(norm);
      if (requiredScope && sc && sc !== normalizeScope(requiredScope)) {
        return { ok: false, reason: 'wrong_scope', actualScope: sc };
      }
      return { ok: true, scope: sc || normalizeScope(requiredScope) };
    };
    return {
      mode: 'env-one-time',
      filePath: null,
      isEnabled() {
        return true;
      },
      inspect(input, requiredScope = null) {
        return inspectEnv(input, requiredScope);
      },
      peekValid(input, requiredScope = null) {
        return inspectEnv(input, requiredScope).ok;
      },
      consume(input, meta = {}) {
        const norm = normalizeCode(input);
        const chk = inspectEnv(norm, meta.scope || null);
        if (!chk.ok) return false;
        memoryCodes.delete(norm);
        return true;
      },
    };
  }

  return {
    mode: 'open',
    filePath: null,
    isEnabled() {
      return false;
    },
    inspect() {
      return { ok: true };
    },
    peekValid() {
      return true;
    },
    consume() {
      return true;
    },
  };
}

module.exports = {
  normalizeCode,
  normalizeScope,
  generatePasscode,
  loadStoreFile,
  saveStoreFile,
  createPasscodeStore,
};

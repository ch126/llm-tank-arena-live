#!/usr/bin/env node
'use strict';

const {
  normalizeCode,
  normalizeScope,
  generatePasscode,
  loadStoreFile,
  saveStoreFile,
} = require('../server/passcode_store');

const FILE_PATH = (process.env.ARENA_PASSCODE_FILE || '/etc/tank-arena-passcodes.json').trim();

function printUsage() {
  console.log([
    'Usage: node scripts/passcode_ctl.js <command> [args] [--json]',
    'Commands:',
    '  issue [count=1] [note...]         Mint 1..20 room passcodes (TANK-*)',
    '  issue-ladder [count=1] [note...]  Mint 1..20 ladder passcodes (RANK-*)',
    '  list                              Show active unused codes (with scope) and recent used entries',
    '  revoke <CODE>                     Revoke a specific unused passcode',
    '  revoke-all                        Clear all unused passcodes (lock room & ladder registration)',
  ].join('\n'));
}

function main() {
  const rawArgs = process.argv.slice(2);
  const asJson = rawArgs.includes('--json');
  const args = rawArgs.filter(a => a !== '--json');
  const cmd = args[0] || '';

  if (!cmd || cmd === '-h' || cmd === '--help') {
    printUsage();
    process.exit(cmd ? 0 : 1);
  }

  const store = loadStoreFile(FILE_PATH);

  if (cmd === 'issue' || cmd === 'issue-ladder') {
    const scope = cmd === 'issue-ladder' ? 'ladder' : 'room';
    const prefix = scope === 'ladder' ? 'RANK' : 'TANK';
    let count = 1;
    let noteParts = args.slice(1);
    if (args[1] && /^\d+$/.test(args[1])) {
      count = Math.max(1, Math.min(20, parseInt(args[1], 10)));
      noteParts = args.slice(2);
    }
    const note = noteParts.join(' ').trim();
    const issued = [];
    const existing = new Set(store.active.map(x => x.code));
    for (let i = 0; i < count; i++) {
      let code = generatePasscode(prefix);
      while (existing.has(code)) code = generatePasscode(prefix);
      existing.add(code);
      const item = { code, scope, createdAt: new Date().toISOString(), note };
      store.active.push(item);
      issued.push(item);
    }
    saveStoreFile(FILE_PATH, store);

    if (asJson) {
      console.log(JSON.stringify({ filePath: FILE_PATH, scope, issued, activeCount: store.active.length }, null, 2));
    } else {
      console.log(`Issued ${issued.length} one-time ${scope} passcode(s) in ${FILE_PATH}:`);
      for (const item of issued) {
        console.log(`  [${item.scope}] ${item.code}${item.note ? `  (${item.note})` : ''}`);
      }
      console.log(`Active unused count: ${store.active.length}`);
    }
    return;
  }

  if (cmd === 'list') {
    if (asJson) {
      console.log(JSON.stringify({ filePath: FILE_PATH, ...store }, null, 2));
    } else {
      console.log(`Store: ${FILE_PATH}`);
      console.log(`Active (${store.active.length}):`);
      if (!store.active.length) console.log('  (none)');
      for (const item of store.active) {
        const sc = normalizeScope(item.scope) === 'ladder' ? '天梯' : '建房';
        console.log(`  - [${sc}] ${item.code} | ${item.createdAt || '-'}${item.note ? ` | ${item.note}` : ''}`);
      }
      const recent = store.used.slice(-15);
      console.log(`Recent used (${store.used.length} total, showing ${recent.length}):`);
      if (!recent.length) console.log('  (none)');
      for (const item of recent) {
        const sc = normalizeScope(item.scope) === 'ladder' ? '天梯' : '建房';
        console.log(`  - [${sc}] ${item.code} -> room=${item.roomCode || '-'} host=${item.host || '-'} at ${item.usedAt || '-'}`);
      }
    }
    return;
  }

  if (cmd === 'revoke') {
    const target = normalizeCode(args[1]);
    if (!target) {
      console.error('Missing <CODE> to revoke.');
      process.exit(1);
    }
    const before = store.active.length;
    store.active = store.active.filter(x => x.code !== target);
    const removed = before - store.active.length;
    saveStoreFile(FILE_PATH, store);
    if (asJson) {
      console.log(JSON.stringify({ revoked: removed > 0, code: target, activeCount: store.active.length }));
    } else {
      console.log(removed > 0 ? `Revoked ${target}. Remaining active: ${store.active.length}` : `Code not found in active list: ${target}`);
    }
    return;
  }

  if (cmd === 'revoke-all') {
    const cleared = store.active.length;
    store.active = [];
    saveStoreFile(FILE_PATH, store);
    if (asJson) {
      console.log(JSON.stringify({ cleared, activeCount: 0 }));
    } else {
      console.log(`Revoked all ${cleared} active passcode(s). Room creation is now locked.`);
    }
    return;
  }

  console.error(`Unknown command: ${cmd}`);
  printUsage();
  process.exit(1);
}

main();

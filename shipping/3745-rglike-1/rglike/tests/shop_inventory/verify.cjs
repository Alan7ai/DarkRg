'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {decodeSlot, encodeSlot} = require('../../../framework/layout/slot.cjs');

const project = path.resolve(__dirname, '../../../../..');
const zig = path.join(project, 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe');
const work = fs.mkdtempDisposableSync(path.join(__dirname, '.verify-'));
try {
  const output = path.join(work.path, 'test.exe');
  const request = path.join(work.path, 'request.gvas');
  const full = path.join(work.path, 'full-stock.gvas');
  const empty = path.join(work.path, 'empty-stock.gvas');
  const binding = ['a'.repeat(32), '72', 'b'.repeat(64), '3', 'c'.repeat(32), '7',
    'DesignDataItem:Id_Item_Bandage_3001', '52'];
  const requestEvents = ['DND3745.RglGear.Request.1', ...binding];
  fs.writeFileSync(request, encodeSlot(requestEvents));
  const env = {...process.env, ZIG_LOCAL_CACHE_DIR: path.join(work.path, 'local'),
    ZIG_GLOBAL_CACHE_DIR: path.join(work.path, 'global')};
  execFileSync(zig, ['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', path.join(__dirname, 'test.cpp'),
    '-o', output], {env, stdio: 'inherit'});
  execFileSync(output, [request, full, empty], {stdio: 'inherit'});

  const receipt = ['DND3745.RglShop.Stock.1', ...binding, 'ready'];
  const names = Array.from({length: 49}, (_, i) => `Id_Item_Stock_${i}`);
  names.push('Id_Item_' + 'X'.repeat(119));
  for (const [file, expected] of [[full, [...receipt, ...names]], [empty, receipt]]) {
    const bytes = fs.readFileSync(file);
    assert.deepEqual(decodeSlot(bytes), expected);
    assert.deepEqual(bytes, encodeSlot(expected));
  }
  console.log('Roguelike shop bag snapshot, filtering and full/empty GVAS stock receipts verified');
} finally {
  work.remove();
}

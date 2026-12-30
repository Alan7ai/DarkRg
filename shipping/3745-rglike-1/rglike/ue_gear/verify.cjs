'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {encodeSlot} = require('../../framework/layout/slot.cjs');
const {buildDeck, deckEvents, format, gearEvents} = require('../core/plan.cjs');
const {prepareGear} = require('./prepare.cjs');
const {Codec} = require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');

const root = path.resolve(__dirname, '../../../..');
const zig = path.join(root, 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe');
const gearStageWidth = format.stage.length + format.slots * (format.room.length + format.rewardBanks * format.reward.length);
const deckLength = format.header.length + format.stages * gearStageWidth;
const cardsPerStage = format.slots * format.rewardBanks;
const rewardCount = (format.stages - 1) * cardsPerStage;
assert.equal(gearStageWidth, 148);
assert.equal(deckLength, 2226);
assert.equal(rewardCount, 252);

const work = fs.mkdtempDisposableSync(path.join(__dirname, '.gear-test-'));
try {
  const {path: directory} = work;
  const request = path.join(directory, 'request.sav');
  const deck = path.join(directory, 'deck.sav');
  const gear = path.join(directory, 'gear.sav');
  const fullGear = path.join(directory, 'full-gear.sav');
  const executable = path.join(directory, 'gear-test.exe');
  const backpack = path.join(directory, 'gear-backpack-test.exe');
  const object = path.join(directory, 'gear-compile-check.obj');
  const env = {...process.env,
    ZIG_GLOBAL_CACHE_DIR: path.join(directory, 'global'), ZIG_LOCAL_CACHE_DIR: path.join(directory, 'local')};
  const match = '1'.repeat(32);
  const digest = '2'.repeat(64);
  const identity = {matchKey: match, generation: 2, planDigest: digest};
  const deckPlan = buildDeck({seed: 'native-reward-mailbox', identity});
  const codec = new Codec(loadSchema(path.resolve(root, 'candidates/3745/research/evidence/descriptors')));
  const maximumUid = 0x7fffffffffffffffn;
  const items = prepareGear(deckPlan, codec, (stage, card) =>
    String(maximumUid - BigInt((stage - 1) * cardsPerStage + card - 1)));
  const rows = gearEvents(deckPlan, {...identity, version: format.version, deckDigest: deckPlan.deckDigest, items});
  const {stageNonce: nonce, itemId} = items[cardsPerStage - 1];
  fs.writeFileSync(request, encodeSlot(['DND3745.RglGear.Request.1', match, '2', digest, '1', nonce,
    String(cardsPerStage), itemId, '9']));
  const deckBytes = encodeSlot(deckEvents(deckPlan));
  const gearBytes = encodeSlot(rows);
  fs.writeFileSync(deck, deckBytes);
  fs.writeFileSync(gear, gearBytes);

  const fullRows = rows.slice();
  for (let index = 0; index < rewardCount; ++index) {
    const start = format.header.length + index * 6;
    fullRows[start + 4] = ('DesignDataItem:Id_Item_').padEnd(61, 'X') + String(index).padStart(3, '0');
    fullRows[start + 5] = '01'.repeat(1024);
  }
  const fullBytes = encodeSlot(fullRows);
  assert(fullBytes.length > 512 * 1024 && fullBytes.length <= 576 * 1024);
  fs.writeFileSync(fullGear, fullBytes);
  console.log('Roguelike native save fixtures:', deckBytes.length, 'deck bytes,', gearBytes.length,
    'production gear bytes,', fullBytes.length, 'maximum wire gear bytes');

  execFileSync(zig, ['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', path.join(__dirname, 'test_mailbox.cpp'),
    '-o', executable], {env, stdio: 'inherit'});
  execFileSync(executable, [request, deck, gear, fullGear], {stdio: 'inherit'});
  execFileSync(zig, ['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
    path.join(__dirname, 'test_backpack.cpp'), '-o', backpack], {env, stdio: 'inherit'});
  execFileSync(backpack, [], {stdio: 'inherit'});
  execFileSync(zig, ['c++', '-target', 'x86_64-windows-gnu', '-std=c++17', '-O2', '-ffreestanding', '-fno-builtin',
    '-fno-exceptions', '-fno-rtti', '-fno-stack-protector', '-mno-stack-arg-probe', '-c',
    path.join(__dirname, 'native_compile_check.cpp'), '-o', object], {env, stdio: 'inherit'});
  const python = process.env.DND_UE_PYTHON || 'python';
  execFileSync(python, ['-B', '-c', `
from pathlib import Path
import sys
import struct
sys.path.insert(0, sys.argv[1])
from coff import load_coff
data = Path(sys.argv[2]).read_bytes()
try:
    payload, exports, unwind = load_coff(data, 0x15000000)
except AssertionError:
    _, sections, _, symbols_at, symbols, _, _ = struct.unpack_from('<HHIIIHH', data)
    strings_at = symbols_at + 18 * symbols
    index = 0
    while index < symbols:
        at = symbols_at + index * 18
        name, _, section = struct.unpack_from('<8sIh', data, at)
        if section == 0:
            if name[:4] == bytes(4):
                start = strings_at + struct.unpack_from('<I', name, 4)[0]
                name = data[start:data.index(0, start)]
            print('Unresolved native object symbol', name.rstrip(bytes(1)).decode())
        index += 1 + data[at + 17]
    raise
assert set(exports) == {'DndFixedRglRequestSave3745'} and unwind
entry = exports['DndFixedRglRequestSave3745'] - 0x15000000
# LEA RDX, caller RSP; copy the saved BL/user index without touching either;
# a tail jump keeps the original engine return address and win64 home space.
assert payload[entry:entry + 13] == bytes.fromhex('488d542408440fb6c34189f9e9')
print('Native 3745 relocation contract:', len(payload), 'bytes,', len(unwind), 'unwind records')
`, path.join(root, 'collaboration/dnd-local/native'), object], {env, stdio: 'inherit'});
  execFileSync(process.execPath, ['--test', path.join(__dirname, 'prepare.test.cjs')], {stdio: 'inherit'});
  console.log('Roguelike gear mailbox, GVAS and Windows native object verified');
} finally {
  work.remove();
}

'use strict';

// Optional local audit. DndAssetProbe reads the offline project copy only.
// Inspect the imported asset, class and exact payload layout before comparing
// the shared capacity table. No game process, database or output files.
const assert = require('node:assert/strict');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {goldContainers, goldItemId} = require('../../runtime/lower-floor-3744/backend/src/store/local-gold.cjs');
const project = path.resolve(__dirname, '../../../..');

function probe(item, legacy) {
  const name = 'Id_ItemContainer_' + item;
  const prefix = legacy ? 'DT_Item' : 'V2/Item';
  const asset = 'DungeonCrawler/Content/DungeonCrawler/Data/Generated/' + prefix + '/ItemContainer/' + name + '.uasset';
  const report = execFileSync(path.join(project, 'tools/dotnet10/dotnet.exe'), [
    'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll',
    '--package-metadata', '--resolve-script-types', '--resolve-package-imports',
    '--study-unversioned-export-headers', '--asset-names=' + name, '--asset-path=' + asset,
  ], {cwd: project, encoding: 'utf8', windowsHide: true});
  assert.ok(report.includes('ASSET_SOURCE ' + asset + ' '));
  const matches = [...report.matchAll(/UNMAPPED_PAYLOAD bytes=(\d+) first128Hex=([0-9A-F]+)/g)];
  assert.equal(matches.length, 1);
  const body = Buffer.from(matches[0][2], 'hex');
  assert.equal(body.length, Number(matches[0][1]));
  if (legacy) {
    assert.ok(report.includes('class=DesignDataAssetItemContainer '));
    assert.equal(body.length, 50);
    const names = [...report.matchAll(/"Name": "([^"]+)"/g)].map(m => m[1]);
    assert.equal(names[body.readUInt32LE(6)] + ':' + names[body.readUInt32LE(14)], goldItemId);
    return body.readUInt32LE(22);
  }
  assert.ok(report.includes('class=DCItemContainerDataAsset '));
  assert.ok(report.includes('IMPORTED_PACKAGE 0 /Game/DungeonCrawler/Data/Generated/V2/Item/Item/Id_Item_GoldCoins'));
  assert.equal(body.length, 32);
  assert.equal(body.readInt32LE(0), -3);
  return body.readUInt32LE(4);
}

for (const [id, expected] of goldContainers) {
  const name = id.slice('DesignDataItem:Id_Item_'.length);
  const capacity = probe(name, false);
  assert.equal(capacity, expected);
  if (name === 'GoldCoinChest') assert.equal(probe(name, true), capacity);
  console.log(name, capacity);
}

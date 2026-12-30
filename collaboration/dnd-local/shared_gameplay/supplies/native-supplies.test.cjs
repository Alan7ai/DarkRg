'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {supplyDesignId, supplyCount} = require('./native-supplies.cjs');
const root = '../../../../candidates/';
const supplies = require(root + '3745-rglike-1/rglike/shop/catalog-buy.cjs').supplyItems();
const allowed = new Set(supplies.map(row => row.id));

test('exact supply scope and native use routes', () => {
  assert.equal(supplyCount, 159);
  assert.equal(allowed.size, 159);
  const props = supplies.map(row => row.decoded.Properties);
  assert.equal(props.filter(p => p['Abilities[38]']?.length).length, 142);
  assert.equal(props.filter(p => p['SelfAbilities[36]']?.length).length, 72);
  assert.equal(props.filter(p => p['ConsumeData[30]']).length, 35);
  assert.equal(props.filter(p => !p['Abilities[38]'] && p['ItemType[5]'] === 3).length, 13);
  assert.equal(props.filter(p => p['MiscType[12]']?.TagName.startsWith('Type.Item.Misc.Ammo.')).length, 4);
  assert.equal(props.filter(p => p['bIsDungeonOnly[23]']).length, 5);
  for (const {id, decoded} of supplies) {
    assert.equal(supplyDesignId('ItemData:' + decoded.Name), id);
    assert.equal(supplyDesignId(id), id);
  }
  for (const id of [null, undefined, 0, {}, 'ItemData:Id_Item_Ale_8001', 'ItemData:Id_Item_Ale_1001 ',
    'ItemData:Id_Item_LuckPotion_1001', 'ItemData:Id_Item_Ale_1001\0', 'ItemData:Id_Item_Ale_1001\n',
    'ItemData:Id_Item_Lockpick_1001', 'itemdata:Id_Item_Ale_1001', 'Id_Item_Ale_1001',
    'Other:Id_Item_Ale_1001', 'ItemData:ItemData:Id_Item_Ale_1001', '__proto__']) {
    assert.equal(supplyDesignId(id), id);
  }
});

for (const mode of ['3745', '3745-rglike-1']) {
  const store = root + mode + '/runtime/lower-floor-3744/backend/src/store/';
  const materialization = require(store + 'native-item-materialization.cjs');
  const {capture, itemFingerprint} = require(store + 'match-inventory-capture.cjs');
  const {shape} = require(store + 'inventory-rules.cjs');
  const records = require(root + mode + '/research/evidence/3094-native-all-item-catalog.json').records;
  test(mode + ' aliases match catalog, shapes and native eligibility', () => {
    const sources = new Map(supplies.map(row => [row.id, row.sha256]));
    assert.equal(records.length, 2467);
    for (const row of records) {
      const nativeId = 'ItemData:' + row.decoded.Name;
      assert.equal(supplyDesignId(nativeId), allowed.has(row.id) ? row.id : nativeId);
      if (!allowed.has(row.id)) continue;
      assert.equal(row.sha256, sources.get(row.id));
      assert.deepEqual(shape(row.id), shape(nativeId));
      assert.equal(shape(row.id).maxCount, row.decoded.Properties['MaxCount[14]']);
      if (row.id.includes('InvisibilityPotion')) assert.equal(shape(row.id).numericRequirements.KnowledgeRequirement, 15);
      sources.delete(row.id);
    }
    assert.equal(sources.size, 0);
  });
  test(mode + ' entry accepts only a prefix change and keeps raw IDs', t => {
    // Exercise the frozen store module as it ships. No game, DB or file writes.
    const original = materialization.designId;
    const matched = supplies.filter(row => original('ItemData:' + row.decoded.Name) === row.id);
    assert.equal(matched.length,159);
    t.diagnostic('installed alias map: ' + matched.length + '/159');
    const binding = {version:1,runId:'fixture',clientPid:1,clientStartUtc:'2026-01-01T00:00:00Z',nonce:'a'.repeat(32)};
    const context = {binding, accountId:'fixture', characterId:'hero', matchId:'sample', phase:'entry'};
    function check(expected, actual, changes={}) {
      const item = {id:'5000000001',slot:0,payload:{inventoryId:2,slotId:0,itemCount:1,itemId:expected}};
      const items = [{...item,payload:{...item.payload,itemId:actual,...changes}}];
      const event = {...context,version:1,playerKey:'hero',worldKey:'room',sequence:1,capturedAt:binding.clientStartUtc,
        errors:[],items,itemsSHA256:itemFingerprint(items),inventories:[2,3].map((inventoryId,i) =>
          ({inventoryId,complete:true,expectedCount:1-i,readCount:1-i}))};
      assert.equal(capture(event,{...context,items:[item]}).items[0].payload.itemId, actual);
    }
    for (const {id,decoded} of supplies) {
      const native = 'ItemData:' + decoded.Name;
      check(id,native);
      check(native,id);
      assert.throws(() => check(id,native,{itemCount:2}), /native entry differs/);
      assert.throws(() => check(id,native,{primaryPropertyArray:[{propertyTypeId:'bogus',propertyValue:999}]}), /native entry differs/);
    }
    for (const name of ['ItemData:Id_Item_Ale_2001','ItemData:Id_Item_Ale_1001_fake','Other:Id_Item_Ale_1001']) {
      assert.throws(() => check('DesignDataItem:Id_Item_Ale_1001',name), /native entry differs/);
    }
  });
}

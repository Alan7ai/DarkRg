'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const project = path.resolve(__dirname, '../..');
const runtime = path.join(project, 'runtime/lower-floor-3744');
const evidence = path.join(project, 'research/evidence');
const {Application} = require(path.join(runtime, 'backend/src/app/application.cjs'));
const {initializationPlan} = require(path.join(runtime, 'backend/src/app/character-defaults.cjs'));
const {classAssets} = require(path.join(runtime, 'backend/src/server.cjs'));
const {loadSchema} = require(path.join(runtime, 'backend/src/protocol/schema.cjs'));
const {Store} = require(path.join(runtime, 'backend/src/store/store.cjs'));
const {storageKey} = require(path.join(runtime, 'backend/src/store/inventory-rules.cjs'));
const {canPrepareClassAbility, classPreparationChoices} = require(path.join(runtime, 'backend/src/store/native-class-preparations.cjs'));
const schema = loadSchema(path.join(evidence, 'descriptors'));

const classId = name => 'Id_PlayerCharacter_' + name;
const qualified = name => 'DesignDataPlayerCharacter:' + classId(name);
const classes = ['Barbarian', 'Bard', 'Cleric', 'Druid', 'Fighter', 'Ranger', 'Rogue', 'Sorcerer', 'Warlock', 'Wizard'];
const lists = [
  {command:'C2S_CLASS_SPELL_LIST_REQ', key:'spells', id:'spellId'},
  {command:'C2S_CLASS_MUSIC_LIST_REQ', key:'musics', id:'musicId'},
  {command:'C2S_CLASS_SHAPESHIFT_LIST_REQ', key:'shapeShifts', id:'shapeShiftId'},
];
const source = require('../../../../research/evidence/248-native-creation-catalog.json');
const original = new Map(source.records.map(record => [
  path.basename(record.roleSource.path, '.uasset'),
  Object.fromEntries(record.roleSource.decoded.rows.map(field => [field.name, field.value])),
]));
const assetField = {spells:'Spells', musics:'Musics', shapeShifts:'ShapeShifts'};

function fixture(t) {
  const temporary = fs.mkdtempDisposableSync(path.join(runtime, 'Test3745Classes-'));
  let store, app, channel;
  t.after(() => { store?.close(); temporary.remove(); });

  function dispatch(name, value = {}) {
    const input = app.codec.encode('DC.Packet.S' + name, value);
    const reply = app.dispatch(channel, app.commands[name], input);
    return {...reply, value:app.codec.decode(reply.message, reply.body)};
  }

  function reopen() {
    store?.close();
    store = new Store(path.join(temporary.path, 'fixture.sqlite'));
    app = new Application(schema, store, {classAssets:classAssets(path.join(evidence, 'asset-index.tsv'))});
    channel = app.open();
    const login = dispatch('C2S_ACCOUNT_LOGIN_REQ');
    assert.equal(login.message, 'DC.Packet.SS2C_ACCOUNT_LOGIN_RES');
    assert.equal(login.value.accountId, app.localAccount);
  }

  reopen();
  return {dispatch, reopen, get store() {return store;}, get app() {return app;}};
}

test('native class ownership, creation, lobby loadout and ability lists cover all ten player classes', t => {
  const game = fixture(t);
  const {dispatch} = game;
  const account = game.app.localAccount;
  const legacy = game.store.character(account, {nickname:'LegacyCaster', classId:qualified('Wizard')});
  const initialLegacy = JSON.stringify(legacy);
  const initialList = dispatch('C2S_ACCOUNT_CHARACTER_LIST_REQ', {pageIndex:1, pageCapacity:6});
  const notification = initialList.notifications.find(row => row.commandId === 25);
  assert.equal(notification.message, 'DC.Packet.SS2C_ACCOUNT_CHARACTER_CLASS_LIST_NOT');
  const {characterClassList} = game.app.codec.decode(notification.message, notification.body);
  assert.deepEqual(characterClassList.map(row => row.characterClassId).sort(), classes.map(qualified).sort());
  assert.ok(characterClassList.every(row => row.isOwned === 1 && !row.shopId));
  for (const invalid of ['Id_PlayerCharacter_Tutorial', 'Id_PlayerCharacter_Unknown', 'OtherAsset:' + classId('Fighter')]) {
    const rejected = dispatch('C2S_ACCOUNT_CHARACTER_CREATE_REQ', {nickName:'InvalidClass', characterClass:invalid});
    assert.equal(rejected.value.result, game.app.generic.FAIL_CHATACTER_CLASS, invalid);
  }

  for (const [index, name] of classes.entries()) {
    const classValue = index % 2 ? classId(name) : qualified(name);
    const response = dispatch('C2S_ACCOUNT_CHARACTER_CREATE_REQ', {nickName:'Test' + name, characterClass:classValue, gender:index % 2 + 1});
    assert.equal(response.value.result, 1, name);
  }
  const pageOne = dispatch('C2S_ACCOUNT_CHARACTER_LIST_REQ', {pageIndex:1, pageCapacity:6}).value;
  const pageTwo = dispatch('C2S_ACCOUNT_CHARACTER_LIST_REQ', {pageIndex:2, pageCapacity:6}).value;
  assert.equal(pageOne.totalCharacterCount, classes.length + 1);
  assert.equal(pageTwo.totalCharacterCount, pageOne.totalCharacterCount);
  const listed = [...pageOne.characterList, ...pageTwo.characterList];
  const itemIds = new Set();

  for (const [index, name] of classes.entries()) {
    const role = listed.find(row => row.nickName.originalNickName === 'Test' + name);
    assert.equal(role.characterClass, qualified(name));
    assert.equal(role.gender, index % 2 + 1);
    assert.equal(role.level, 1);
    assert.equal(dispatch('C2S_LOBBY_ENTER_REQ', {characterId:role.characterId}).value.result, 1);
    const lobby = dispatch('C2S_LOBBY_CHARACTER_INFO_REQ').value.characterDataBase;
    const plan = initializationPlan(qualified(name));
    const equipped = dispatch('C2S_CLASS_EQUIP_INFO_REQ').value.equips;
    assert.deepEqual(equipped, plan.equips, name);
    assert.equal(lobby.characterClass, qualified(name));
    assert.equal(lobby.characterId, role.characterId);
    assert.equal(lobby.CharacterItemList.length, plan.items.length, name);
    for (const entry of lobby.CharacterItemList) {
      assert.ok(!itemIds.has(entry.itemUniqueId));
      itemIds.add(entry.itemUniqueId);
    }
    for (const {command, key, id} of lists) {
      const payload = dispatch(command).value[key] ?? [];
      assert.deepEqual(payload.map(entry => entry[id]), original.get(classId(name))[assetField[key]] ?? [], `${name} ${key}`);
      // Optional zero-valued proto scalars may be absent after the wire round trip.
      assert.deepEqual(payload.map(entry => [entry.slotIndex ?? 0, entry.sequenceIndex ?? 0]),
        (plan[key] ?? []).map(entry => [entry.slotIndex, entry.sequenceIndex]), `${name} ${key} slots`);
    }
    if (name === 'Ranger') {
      const arrows = game.store.getCharacter(account, role.characterId).items.filter(item => item.payload.itemId.endsWith('Arrow_2001'));
      assert.deepEqual(arrows.map(item => [item.payload.inventoryId, item.payload.slotId, item.payload.itemCount, item.slot]).sort(),
        [[2,0,30,storageKey(2,0)], [2,1,30,storageKey(2,1)]]);
    }
  }

  game.reopen();
  for (const role of listed.filter(row => row.characterId !== legacy.id)) {
    assert.equal(dispatch('C2S_LOBBY_ENTER_REQ', {characterId:role.characterId}).value.result, 1);
    const state = game.store.characterEquipmentState(game.app.localAccount, role.characterId);
    const plan = initializationPlan(role.characterClass);
    for (const {key} of lists) assert.deepEqual(state[key] ?? [], plan[key] ?? []);
  }
  assert.equal(game.store.characterEquipmentState(account, legacy.id), null);
  assert.equal(JSON.stringify(game.store.getCharacter(account, legacy.id)), initialLegacy);
});

test('invalid starter backpack state cannot leave a partly created character', t => {
  const game = fixture(t);
  const account = game.app.localAccount;
  const plan = initializationPlan(classId('Ranger'));
  const arrows = plan.items.filter(entry => entry.inventoryId === 2);
  const first = arrows[0];
  assert.ok(first, 'Native extra arrows were mapped into the backpack');
  first.itemCount = 31;
  assert.throws(() => game.store.createInitializedCharacter(account, {nickname:'BadArrows'}, plan), /stack count/);
  first.itemCount = 30;
  arrows[1].slotId = first.slotId + 10;
  assert.throws(() => game.store.createInitializedCharacter(account, {nickname:'BadArrows'}, plan), /overlap/);
  assert.deepEqual(game.store.listCharacters(account), []);
});

test('native preparation writes change slot and priority independently and preserve the selected character state', t => {
  const game = fixture(t);
  const {dispatch} = game;
  const definitions = [
    {name:'Wizard', type:'SPELL', list:lists[0], result:'equipSpellList',
      extra:'DesignDataSpell:Id_Spell_Light', unavailable:'DesignDataSpell:Id_Spell_LesserHeal'},
    {name:'Bard', type:'MUSIC', list:lists[1], result:'equipMusicList',
      extra:'DesignDataMusic:Id_Music_Accelerando', unavailable:'DesignDataMusic:Id_Music_OneManBand_Drum'},
    {name:'Druid', type:'SHAPESHIFT', list:lists[2], result:'equipShapeShiftList',
      extra:'DesignDataShapeShift:Id_ShapeShift_Penguin', unavailable:'DesignDataShapeShift:Id_ShapeShift_PolymorphedChicken'},
  ];
  const expected = [];
  for (const {name, type, list, result, extra, unavailable} of definitions) {
    const nickname = 'Prepare' + name;
    const accountId = game.app.localAccount;
    assert.equal(dispatch('C2S_ACCOUNT_CHARACTER_CREATE_REQ', {nickName:nickname, characterClass:qualified(name)}).value.result, 1);
    const character = game.store.listCharacters(accountId).find(row => row.nickname === nickname);
    dispatch('C2S_LOBBY_ENTER_REQ', {characterId:character.id});
    const move = 'C2S_CLASS_' + type + '_SLOT_MOVE_REQ';
    const reorder = 'C2S_CLASS_' + type + '_SEQUENCE_CHANGE_REQ';
    const before = dispatch(list.command).value[list.key];
    const first = before[0][list.id];
    const second = before[1][list.id];
    const moved = dispatch(move, {[list.id]:first, dstSlotIndex:1}).value;
    assert.equal(moved.result, 1);
    assert.deepEqual(moved[result].slice(0,2).map(entry => [entry[list.id],entry.slotIndex,entry.sequenceIndex]),
      [[first,1,0],[second,0,1]]);

    const reordered = dispatch(reorder, {[list.id]:first, dstSequenceIndex:2}).value;
    assert.equal(reordered.result, 1);
    assert.deepEqual(reordered[result].slice(0,3).map(entry => [entry[list.id],entry.slotIndex,entry.sequenceIndex]),
      [[second,0,0],[before[2][list.id],2,1],[first,1,2]]);
    const revision = game.store.characterLoadout(accountId, character.id).equipmentRevision;
    assert.equal(dispatch(reorder, {[list.id]:first, dstSequenceIndex:2}).value.result, 1);
    assert.equal(dispatch(move, {[list.id]:first, dstSlotIndex:5}).value.result, game.app.generic.FAIL_CLASS_NEW_ITEM_CONDITION);
    assert.equal(dispatch(move, {[list.id]:'Unknown', dstSlotIndex:0}).value.result, game.app.generic['FAIL_CLASS_NOT_FOUND_' + type + '_ITEM']);
    assert.equal(dispatch(move, {[list.id]:unavailable, dstSlotIndex:0}).value.result, game.app.generic['FAIL_CLASS_NOT_FOUND_' + type + '_ITEM']);
    assert.equal(game.store.characterLoadout(accountId, character.id).equipmentRevision, revision);

    const removed = dispatch(move, {[list.id]:first, dstSlotIndex:-1}).value;
    assert.equal(removed.result, 1);
    assert.equal(removed[result].length, 4);
    assert.ok(removed[result].every(entry => entry[list.id] !== first));
    const restored = dispatch(move, {[list.id]:first, dstSlotIndex:1}).value;
    assert.equal(restored.result, 1);
    assert.deepEqual(restored[result].at(-1), {[list.id]:first,slotIndex:1,sequenceIndex:4});
    assert.ok(canPrepareClassAbility(qualified(name), list.key, extra));
    assert.ok(!canPrepareClassAbility(qualified(name), list.key, unavailable));
    assert.ok(!canPrepareClassAbility(qualified('GrandMaster_' + name), list.key, extra));
    assert.ok(!before.some(entry => entry[list.id] === extra));
    assert.ok(classPreparationChoices(qualified(name), list.key).length > before.length);
    const expanded = dispatch(move, {[list.id]:extra, dstSlotIndex:0}).value;
    assert.equal(expanded.result, 1);
    assert.deepEqual(expanded[result].find(entry => entry.slotIndex === 0), {[list.id]:extra,slotIndex:0,sequenceIndex:0});
    assert.deepEqual(game.store.characterInitialization(accountId, character.id)[list.key], before);
    expected.push({id:character.id, list, entries:expanded[result]});
  }

  assert.equal(dispatch('C2S_ACCOUNT_CHARACTER_CREATE_REQ', {nickName:'PrepareSorcerer',characterClass:qualified('Sorcerer')}).value.result, 1);
  const sorcerer = game.store.listCharacters(game.app.localAccount).find(row => row.nickname === 'PrepareSorcerer');
  dispatch('C2S_LOBBY_ENTER_REQ', {characterId:sorcerer.id});
  const {spells} = dispatch('C2S_CLASS_SPELL_LIST_REQ').value;
  assert.deepEqual(spells.map(entry => entry.slotIndex), [0,1,2,3,4,5,6,7,8,9]);
  const acrossWheels = dispatch('C2S_CLASS_SPELL_SLOT_MOVE_REQ', {spellId:spells[0].spellId,dstSlotIndex:6}).value;
  assert.equal(acrossWheels.result, 1);
  assert.deepEqual(acrossWheels.equipSpellList.map(entry => entry.slotIndex), [6,1,2,3,4,5,0,7,8,9]);
  assert.deepEqual(acrossWheels.equipSpellList.map(entry => entry.sequenceIndex), spells.map(entry => entry.sequenceIndex));
  expected.push({id:sorcerer.id,list:lists[0],entries:acrossWheels.equipSpellList});

  game.reopen();
  for (const {id, list, entries} of expected) {
    dispatch('C2S_LOBBY_ENTER_REQ', {characterId:id});
    assert.deepEqual(dispatch(list.command).value[list.key], entries);
  }
});

'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const {patches,patchLayout} = require('./install-arena-backend.cjs');

const baseline = path.resolve(__dirname, '../../../3745');
const backendDir = 'runtime/lower-floor-3744/backend';
const {fixture}=require('../tests/journey/lobby.cjs');

test('arena backend transforms apply exactly once to the untouched 3745 sources', () => {
    for (const [file, patch] of Object.entries(patches)) {
        const source = fs.readFileSync(path.join(baseline, backendDir, file), 'utf8');
        const output = patch(source);
        assert.notEqual(output, source, file);
        assert.equal(patch(output), output, file);
        new vm.Script(output, {filename:file});
    }
    const layout=fs.readFileSync(path.join(baseline,'framework/layout/publish.cjs'),'utf8');
    assert.equal(patchLayout(patchLayout(layout)),patchLayout(layout));
});


const windows={skip:process.platform!=='win32'};
const policy='DC.Packet.SS2C_SERVICE_POLICY_NOT';
const schedule='DC.Packet.SS2C_ARENA_SCHEDULE_NOT';
const arenaPolicy={policyList:[{policyType:59,policyValue:1}]};
const arenaSchedule={schedules:[{gameType:8,beginUnixTime:1n,endUnixTime:253402300799n}]};

test('authenticated Arena selection is local, ordinary mode and the fighter still work', windows, async t => {
    const f=await fixture(t,'Fighter');
    const notifications=f.notifications();
    const messages=new Map(notifications);
    assert.equal(messages.get('DC.Packet.SS2C_OPEN_DUNGEON_INFO_NOT').infos.find(d=>d.gameType===8).dungeonIdTag,'Id.Arena');
    assert.deepEqual(notifications.filter(([name])=>name===policy||name===schedule),[
        [policy,arenaPolicy],[schedule,arenaSchedule],
    ]);
    assert.equal(f.selectArena(1).result,f.app.generic.FAIL_GENERAL);
    assert.equal(f.selectArena().result,f.app.generic.SUCCESS);
    assert.equal(f.matches().length,0);
    const match=f.dispatch('C2S_AUTO_MATCH_REG_REQ',{mode:1,gameType:8,dungeonIdTag:'Id.Arena'});
    assert.equal(match.result,f.app.schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values.FAIL_SERVER_DISABLE);
    assert.equal(f.assigns(),0);
    assert.equal(await f.click(),0,f.trace());
    assert.match(f.trace(),/Roguelike entry requires a Barbarian/);
    assert.equal(f.matches().length,0);
    f.selectRuins();
    assert.equal(await f.click(),1,f.trace());
    const prepared=f.read('prepared-source-1.json');
    assert.equal(prepared.roundMode,undefined);
    assert.deepEqual(prepared.items,f.original.items);
    assert.equal(JSON.parse(f.matches()[0].snapshot).rglike,undefined);
    assert.equal(f.enter(prepared.matchId,prepared.items).state,'entered');
    assert.throws(()=>f.handle('rglike-cleared',prepared.matchId),/Roguelike match required/);
});

test('Arena stays available across calendar boundaries and a long stay in the lobby', windows, async t => {
    const f=await fixture(t);
    const later=Date.parse('9999-12-31T23:59:58.000Z');
    // Keep the fixture authenticated while advancing past its usual session expiry.
    f.store.db.prepare('UPDATE sessions SET expires_at=? WHERE account_id=?').run(later+60_000,f.owner.accountId);
    const availability=()=>f.notifications().filter(([name])=>name===policy||name===schedule);
    const assertSelection=()=>{
        assert.deepEqual(f.selectArena(),{result:1,gameTypeIndex:8,dungeonIdTag:'Id.Arena',gearPoolIndex:0});
        assert.deepEqual(availability(),[]);
    };
    let admissionNotices;
    const times=[
        '1970-01-01T00:00:01.000Z',
        '2026-12-27T23:59:59.999Z', // Sunday
        '2026-12-28T00:00:00.000Z', // Monday
        '2026-12-28T08:00:00.000+08:00', // The same instant in UTC+08
        '2026-12-31T23:59:59.999Z',
        '2027-01-01T00:00:00.000Z',
    ].map(Date.parse);
    for(const time of times) {
        f.store.clock=()=>time;
        assert.equal(f.dispatch('C2S_LOBBY_ENTER_REQ',{characterId:f.owner.characterId}).result,f.app.generic.SUCCESS);
        assert.deepEqual(availability(),[[policy,arenaPolicy],[schedule,arenaSchedule]],new Date(time).toISOString());
        admissionNotices??=new Map(availability());
        assertSelection();
    }
    f.store.clock=()=>later;
    assertSelection();
    // Model the native CanJoin check against the previously received notices.
    function canJoin(servicePolicy,arenaSchedules,unixSecond) {
        const enabled=servicePolicy?.policyList.some(entry=>entry.policyType===59&&entry.policyValue>0);
        const window=arenaSchedules?.schedules.find(entry=>entry.gameType===8);
        return Boolean(enabled&&window&&window.beginUnixTime<=unixSecond&&unixSecond<=window.endUnixTime);
    }
    const receivedPolicy=admissionNotices.get(policy);
    const receivedSchedule=admissionNotices.get(schedule);
    for(const time of [...times,later]) {
        assert(canJoin(receivedPolicy,receivedSchedule,BigInt(Math.floor(time/1000))));
    }
    const now=BigInt(later/1000);
    assert(!canJoin(undefined,receivedSchedule,now));
    assert(!canJoin(receivedPolicy,undefined,now));
    assert(!canJoin({policyList:[{policyType:59,policyValue:0}]},receivedSchedule,now));
    assert(!canJoin({policyList:[{policyType:84,policyValue:1}]},receivedSchedule,now));
    assert(!canJoin(receivedPolicy,{schedules:[{...arenaSchedule.schedules[0],gameType:7}]},now));
    assert(!canJoin(receivedPolicy,{schedules:[{...arenaSchedule.schedules[0],endUnixTime:now-1n}]},now));
    assert(canJoin(receivedPolicy,receivedSchedule,253402300799n));
    assert(!canJoin(receivedPolicy,receivedSchedule,253402300800n));
    assert.equal(f.matches().length,0);
    for(const gameTypeIndex of [7,9,22]) {
        assert.throws(()=>f.dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ',{gameTypeIndex,dungeonIdTag:'Id.Arena'}),
            {message:'Unadvertised local dungeon selection',status:400});
    }
});

test('Arena coalesces starts, publishes the isolated loadout and rejects ordinary settlement', windows, async t => {
    const f=await fixture(t);
    f.selectArena();
    assert.deepEqual(await Promise.all([f.click(),f.click()]),[1,1],f.trace());
    const [lease]=f.matches();
    assert.equal(f.matches().length,1);
    const prepared=f.read('prepared-source-1.json');
    assert.equal(prepared.roundMode,'rglike');
    assert.deepEqual(prepared.items.map(({payload: item}) => [item.itemId, item.inventoryId, item.slotId, item.itemCount]), [
        ['DesignDataItem:Id_Item_BattleAxe_1001', 3, 10, 1], ['DesignDataItem:Id_Item_Torch_1001', 3, 8, 1],
        ['DesignDataItem:Id_Item_Torch_1001', 3, 9, 1], ['DesignDataItem:Id_Item_HealingPotion_1001', 3, 15, 3],
    ]);
    const report=f.read('plan-check-1.json');
    const deck=f.readDeck();
    assert.deepEqual(prepared.rglikePlan,{matchKey:report.matchKey,generation:1,planDigest:report.planHash,
        deckMagic:'DNDRGL3745.3',deckDigest:deck.deckDigest});
    assert.equal(f.readSlot('DNDRoundPlan3744.sav')[0],'DND3744.RGL1');
    assert.equal(deck.stages.length,15);
    const opening=fs.readFileSync(path.join(f.directory,'layout-source-1.bin'));
    assert.equal(opening.toString('ascii',0,8),'DLRGL001');
    assert.equal(opening.readUInt32LE(48),1);
    assert.equal(prepared.matchId,lease.id);
    const snapshot=JSON.parse(lease.snapshot);
    assert.deepEqual(snapshot.items,f.original.items);
    assert.equal(snapshot.rglike.starterItemUniqueId,prepared.items[0].id);
    assert.deepEqual(snapshot.rglike.starterConsumableUniqueIds,prepared.items.slice(1).map(item=>item.id));
    assert.equal(snapshot.rglike.gear.version,3);
    assert.equal(snapshot.rglike.gear.deckDigest,deck.deckDigest);
    assert.equal(snapshot.rglike.gear.items.length,252);
    const ids=new Set(snapshot.rglike.gear.items.map(item=>item.uid));
    assert.equal(ids.size,252);
    assert(prepared.items.every(item=>!ids.has(item.id)));
    assert.equal(prepared.rglike.gear,undefined);
    const native=fs.readFileSync(path.join(f.directory,'native-current-input.bin'));
    assert.equal(native.readUInt32LE(64+608+0x40),4);
    const gearEvents=f.readSlot('DNDRglGear3745.sav');
    assert.equal(gearEvents[0],'DND3745.RglGear.Plan.3');
    assert.equal(gearEvents[5],'252');
    assert.equal(gearEvents.length,1518);
    assert.equal(await f.click(),1,f.trace());
    assert.equal(f.matches()[0].snapshot,lease.snapshot);
    assert.throws(()=>f.enter(lease.id,f.original.items),/Inventory capture:/);
    assert.throws(()=>f.enter(lease.id,prepared.items.slice(0,1)),/Inventory capture:/);
    assert.equal(f.enter(lease.id,prepared.items).state,'entered');
    assert.throws(()=>f.handle('extract',lease.id),/uses its own settlement/);
    assert.throws(()=>f.handle('room-open',lease.id),/uses its own settlement/);
    assert.throws(()=>f.store.extract(f.owner.accountId,lease.id,[]),/uses its own settlement/);
    assert.deepEqual(f.current(),f.original);
    assert.throws(()=>f.handle('rglike-cleared',lease.id),/Native Roguelike terminal evidence unavailable/);
    const rglikeTerminal=f.publishResult(prepared.rglikePlan,15);
    const reward=snapshot.rglike.gear.items[0];
    const {characterDataBase}=f.app.codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',Buffer.from(reward.wire44Hex,'hex'));
    const [rewardItem]=characterDataBase.CharacterItemList;
    const loot={id:reward.uid,slot:-1,payload:{...rewardItem,itemUniqueId:reward.uid}};
    const capture=f.capture(lease.id,[...prepared.items,loot],'rglike-cleared',2);
    assert.throws(()=>f.handle('rglike-cleared',lease.id,{capture,rglikeTerminal:{...rglikeTerminal,stage:14}}),
        /terminal evidence differs/);
    const receipt=f.handle('rglike-cleared',lease.id,{capture,rglikeTerminal});
    assert.equal(receipt.itemCount,1);
    const returned=f.store.db.prepare('SELECT ticket,native_id,payload FROM express_items WHERE match_id=?').all(lease.id);
    assert.equal(returned.length,1);
    assert(!ids.has(returned[0].ticket));
    assert(!ids.has(returned[0].native_id));
    const payload=JSON.parse(returned[0].payload);
    assert.equal(payload.itemId,reward.itemId);
    assert.deepEqual([payload.lootState,payload.tradable,payload.originType],[2,1,0]);
    assert.deepEqual(f.handle('rglike-cleared',lease.id,{capture,rglikeTerminal}),receipt);
    assert.deepEqual(f.current(),f.original);
});

test('a failed gear reservation never publishes an entry or alters the lobby inventory', windows, async t => {
    const f=await fixture(t);
    f.selectArena();
    const original=f.gearReservation.bindPreparedGear;
    f.gearReservation.bindPreparedGear=()=>{throw Error('fixture gear reservation failure');};
    assert.equal(await f.click(),0,f.trace());
    assert.match(f.trace(),/fixture gear reservation failure/);
    assert.equal(f.matches()[0].state,'aborted');
    assert.equal(fs.existsSync(path.join(f.directory,'native-current-input.bin')),false);
    assert.deepEqual(f.current(),f.original);
    f.gearReservation.bindPreparedGear=original;
    assert.equal(await f.click(),2,f.trace());
    const lease=f.matches().find(row=>row.state==='prepared');
    assert.equal(JSON.parse(lease.snapshot).rglike.gear.items.length,252);
});

test('a mode switch retires an unconsumed preparation for the same character', windows, async t => {
    const f=await fixture(t);
    f.selectRuins();
    assert.equal(await f.click(),1,f.trace());
    f.selectArena();
    assert.equal(await f.click(),2,f.trace());
    assert.equal(f.read('prepared-source-2.json').roundMode,'rglike');
    f.selectRuins();
    assert.equal(await f.click(),3,f.trace());
    assert.equal(f.read('prepared-source-3.json').roundMode,undefined);
    assert.equal(f.readSlot('DNDRoundPlan3744.sav')[0],'DND3744.3');
    assert.equal(f.matches().filter(lease=>lease.state==='aborted').length,2);
});

test('changing lobby mode during planning abandons only the pending lease', windows, async t => {
    const f=await fixture(t);
    f.selectArena();
    const live=f.control.liveInput;
    const original=live.buildNextRoundLayout.bind(live);
    const started=Promise.withResolvers(),resume=Promise.withResolvers();
    live.buildNextRoundLayout=async data=>{
        started.resolve();
        await resume.promise;
        return original(data);
    };
    const interrupted=f.click();
    await started.promise;
    f.selectRuins();
    resume.resolve();
    assert.equal(await interrupted,0,f.trace());
    assert.equal(f.matches()[0].state,'aborted');
    assert.equal(fs.existsSync(path.join(f.directory,'native-current-input.bin')),false);
    assert.equal(await f.click(),1,f.trace());
    const prepared=f.read('prepared-source-1.json');
    assert.equal(prepared.roundMode,undefined);
    assert.deepEqual(prepared.items,f.original.items);
});

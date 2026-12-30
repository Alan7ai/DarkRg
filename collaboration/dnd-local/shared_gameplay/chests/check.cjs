'use strict';

// Offline only. Generated instance IDs are fixtures, never game inventory IDs.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const root = resolve(__dirname, '../../../../candidates');
const categories = {
    chest: /Chest/,
    treasure: /Hoard/,
    destructible: /WoodenBarrel|WoodenCrate|Pot\d|SpiderPot/,
    corpse: /Coffin|Corpse|Tomb|SkeletonBones/
};

function exercise(ledger, source, pointId, objectId) {
    const p = {instanceId:'room', generation:1, source, pointId};
    const request = ledger.request(p);
    assert.equal(request.action, 'generate');
    const items = ['item-a', 'item-b'];
    assert.equal(ledger.observe({...p, ticket:request.point.ticket, objectId, items}).status, 'recorded');
    const action = source === 'destructible' ? 'broken' : 'opened';
    assert.equal(ledger.interact({...p, action, eventId:'first'}).status, 'recorded');
    const pickup = {...p, action:'pickedUp', eventId:'second', itemId:items[0]};
    assert.equal(ledger.interact(pickup).status, 'recorded');
    assert.equal(ledger.interact(pickup).status, 'duplicate');
    assert.equal(ledger.interact({...pickup,itemId:items[1]}).status, 'conflicting-interaction');
    return pickup;
}

function reload(ledger, pickup) {
    assert.equal(ledger.interact(pickup).status, 'stale-load');
    const current = {...pickup, generation:2, eventId:'third'};
    const restore = ledger.request(current);
    assert.equal(restore.action, 'restore');
    assert.deepEqual(restore.point.remainingItems, ['item-b']);
    assert.equal(restore.point.effects[current.source === 'destructible' ? 'broken' : 'open'], true);
    assert.equal(ledger.completeRestore({...current, restoreTicket:restore.restoreTicket, success:true}).status, 'restored');
    assert.equal(ledger.interact(current).status, 'duplicate');
    assert.equal(ledger.interact({...current,itemId:'unknown'}).status, 'unmatched-item');
    const last = ledger.interact({...current,itemId:'item-b'});
    assert.equal(last.status, 'recorded');
    assert.deepEqual(last.point.remainingItems, []);
    assert.equal(last.point.state, 'depleted');
}

function verify(version) {
    const dir = resolve(root, version, 'framework');
    for (const file of ['native/HoardStartup3745.cpp','native/HoardTrace3745.hpp','ue/treasure_hoard.py']) {
        assert.ok(readFileSync(resolve(dir,file)).equals(readFileSync(resolve(__dirname,file))), version+' differs '+file);
    }
    const {GenerationLedger} = require(resolve(dir,'generation/index.cjs'));
    const {resources} = require(resolve(dir,'generation/spawner-grades.json'));
    const selected = {};
    const cases = [];
    for (const [key, data] of Object.entries(resources)) {
        if (!key.startsWith('Id_Spawner_New_Props_')) continue;
        const source = Object.keys(categories).find(name => categories[name].test(key));
        if (!source) continue;
        selected[key] = data.rows;
        for (const [i,{resources:r}] of data.rows.entries()) {
            if (!r.LootDropGroupId || !r.PropsId) continue;
            cases.push([source,key+'#'+i,r.PropsId]);
        }
    }
    const chests = Object.keys(selected).filter(key => categories.chest.test(key));
    const rows = chests.flatMap(key => selected[key]);
    assert.equal(chests.length,15);
    assert.equal(rows.length,49);
    assert.equal(rows.filter(r => r.resources.MonsterId?.includes('Mimic')).length,14);
    const locked = rows.filter(r => r.resources.PropsId?.endsWith('_Locked'));
    assert.equal(locked.length,6);
    assert.equal(Object.keys(selected).length,50);
    assert.deepEqual(Object.keys(categories).map(k=>cases.filter(c=>c[0]===k).length), [35,4,27,25]);
    for (const floor of ['ruins','crypt','inferno']) {
        const ledger = new GenerationLedger({plan:{floor, modules:[{instanceId:'room'}]}});
        assert.ok(ledger.openLoad('room',1));
        const callbacks = cases.map(args => exercise(ledger,...args));
        assert.ok(ledger.closeLoad('room',1));
        assert.ok(ledger.openLoad('room',2));
        callbacks.forEach(callback => reload(ledger,callback));
    }
    console.log(version, {spawners:Object.keys(selected).length, lockedRows:locked.length,
        byCategory:Object.fromEntries(Object.keys(categories).map(k=>[k,cases.filter(c=>c[0]===k).length])),
        ledgerCases:cases.length*3});
    return selected;
}
assert.deepEqual(verify('3745'),verify('3745-rglike-1'));

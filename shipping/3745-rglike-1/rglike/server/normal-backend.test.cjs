'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {patches} = require('./install-arena-backend.cjs');
const {fixture} = require('../tests/journey/lobby.cjs');

const windows = {skip:process.platform !== 'win32'};
function select(f, gameTypeIndex, dungeonIdTag) {
    const result = f.dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ',{gameTypeIndex,dungeonIdTag});
    assert.equal(result.result,f.app.generic.SUCCESS);
}

test('stock and staged start controllers converge on the same idempotent patch', () => {
    const file = 'src/app/tutorial-inventory-control.cjs';
    const patch = patches[file];
    const read = branch => fs.readFileSync(path.resolve(__dirname, '../../..',branch,'runtime/lower-floor-3744/backend',file),'utf8');
    const installed = read('3745-rglike-1');
    assert.equal(patch(read('3745')),installed);
    assert.equal(patch(installed),installed);
});

test('only normal Ruins and random queues carry the difficulty into planning',windows,async t => {
    const f = await fixture(t,'Fighter',{source:'staged'});
    const start = () => f.control.startSelected(f.owner,f.app);
    let input;
    f.control.liveInput.buildNextRoundLayout = async prepared => {
        input = prepared;
        throw Error('stop before publication');
    };
    async function check(normal) {
        input = null;
        await assert.rejects(start(),/stop before publication/);
        assert.equal(input.roundMode,undefined);
        assert.equal(Object.hasOwn(input,'dungeonDifficulty'),normal);
        if(normal) assert.equal(input.dungeonDifficulty,'normal');
    }
    await check(false);
    for(const map of ['Random','Ruins','Goblin']){
        for(const type of [1,3,4]){
            select(f,type,`Id.Dungeon.${map}.Normal`);
            await check(map!=='Goblin');
        }
        for(const type of [2,5,6]){
            select(f,type,`Id.Dungeon.${map}.HighRoller`);
            await check(false);
        }
    }
    assert.deepEqual(f.current(),f.original);
});

test('switching difficulty supersedes only an unconsumed publication and preserves Arena',windows,async t => {
    const f = await fixture(t,'Barbarian',{source:'staged'});
    select(f,1,'Id.Dungeon.Ruins.Normal');
    assert.equal(await f.click(),1,f.trace());
    const first = f.read('prepared-source-1.json');
    assert.equal(first.dungeonDifficulty,'normal');
    assert.equal(first.roundMode,undefined);
    assert.deepEqual(first.items,f.original.items);
    assert.equal(await f.click(),1,f.trace());
    f.selectRuins();
    assert.equal(await f.click(),2,f.trace());
    const high = f.read('prepared-source-2.json');
    assert(!Object.hasOwn(high,'dungeonDifficulty'));
    assert.equal(high.roundMode,undefined);
    assert.notEqual(high.matchId,first.matchId);
    select(f,4,'Id.Dungeon.Random.Normal');
    assert.equal(await f.click(),3,f.trace());
    assert.equal(f.read('prepared-source-3.json').dungeonDifficulty,'normal');
    f.selectArena();
    assert.equal(await f.click(),4,f.trace());
    const arena = f.read('prepared-source-4.json');
    assert.equal(arena.roundMode,'rglike');
    assert(!Object.hasOwn(arena,'dungeonDifficulty'));
    assert.equal(f.matches().filter(m=>m.state==='aborted').length,3);
    assert.deepEqual(f.current(),f.original);
});

test('a pending normal start cannot be joined or published by a High Roller start',windows,async t => {
    const f = await fixture(t,'Fighter',{source:'staged'});
    select(f,3,'Id.Dungeon.Ruins.Normal');
    const live = f.control.liveInput;
    const original = live.buildNextRoundLayout.bind(live);
    const resume = Promise.withResolvers();
    live.buildNextRoundLayout = async data => {
        await resume.promise;
        return original(data);
    };
    const start = () => f.control.startSelected(f.owner,f.app);
    const pending = start();
    f.selectRuins();
    const competing = start();
    resume.resolve();
    await Promise.all([
        assert.rejects(competing,/Start selection changed/),
        assert.rejects(pending,/Selection changed or start expired/),
    ]);
    assert.equal(f.matches()[0].state,'aborted');
    assert(!fs.existsSync(path.join(f.directory,'native-current-input.bin')));
    assert.equal(await f.click(),1,f.trace());
    assert(!Object.hasOwn(f.read('prepared-source-1.json'),'dungeonDifficulty'));
});

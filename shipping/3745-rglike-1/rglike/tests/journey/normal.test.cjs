'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {fixture} = require('./lobby.cjs');

const floors = ['ruins','crypt','inferno'];
const sources = ['monster','boss','drop','chest','ground','treasure','corpse','destructible'];

function verifyDungeon(f, generation, normal) {
    const prepared = f.read(`prepared-source-${generation}.json`);
    const plan = f.read(`dungeon-plan-${generation}.json`);
    const scene = f.read(`scene-plan-${generation}.json`);
    const bytes = fs.readFileSync(path.join(f.directory,`layout-source-${generation}.bin`));
    for (const record of [prepared,plan]) {
        assert.equal(record.roundMode,undefined);
        assert.equal(Object.hasOwn(record,'dungeonDifficulty'),normal);
        if (normal) assert.equal(record.dungeonDifficulty,'normal');
    }
    assert.deepEqual(prepared.items,f.original.items);
    assert.equal(prepared.sourceGeneration,generation);
    assert.equal(plan.generation,generation);
    assert.equal(bytes.toString('ascii',0,8),'DLAYOUT2');
    assert.equal(bytes.readUInt32LE(52),normal ? 2021 : 0);
    assert.equal(scene.entry,'ruins');
    assert.deepEqual(Object.keys(scene.floors),floors);
    assert.deepEqual(Object.keys(scene.transits),['transit1','transit2']);
    const first = normal ? 2021 : 3021;
    for (const [i,key] of floors.entries()) {
        const floor = scene.floors[key];
        const levels = floor.levels.sources;
        for (const source of sources) assert.equal(levels[source].resolved,first+i,`${key} ${source}`);
        if (i===2) {
            assert.equal(floor.route.down,null);
            continue;
        }
        const name = 'transit'+(i+1);
        assert.equal(floor.route.down,name);
        const {from,target,roomVisit} = scene.transits[name];
        assert.deepEqual([from,target,roomVisit],[key,floors[i+1],i+1]);
    }
    for (const [file,magic,offset] of [
        ['DNDRoundPlan3744.sav','DND3744.3',1],
        ['DNDInfernoPlan3745.sav','DND3745.I',2],
    ]) {
        const slot = f.readSlot(file);
        assert.deepEqual(slot.slice(0,4),[magic,plan.matchKey,String(generation),scene.sha256]);
        for (let i=0;i<50;i++) {
            const grade = String(first+(i<25 ? 0 : offset));
            assert.deepEqual(slot[i+4].split('|').slice(13,15),[grade,grade]);
        }
    }
    return prepared;
}

test('staged lobby publishes all normal Ruins queues, High Roller and Arena without leaking difficulty or equipment',
    {skip:process.platform!=='win32',timeout:120000},async t=>{
        const f = await fixture(t,'Barbarian',{source:'staged'});
        assert(f.original.items.length>0);
        let generation = 0;
        async function start(selection, normalButton=false) {
            assert.equal(selection.result,f.app.generic.SUCCESS);
            assert.equal(await f.click(normalButton),++generation,f.trace());
            assert.deepEqual(f.current(),f.original);
        }
        const normal = (gameTypeIndex,map) => f.dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ',
            {gameTypeIndex,dungeonIdTag:`Id.Dungeon.${map}.Normal`});
        for (const map of ['Ruins','Random']) {
            for (const type of [1,3,4]) {
                await start(normal(type,map),true);
                verifyDungeon(f,generation,true);
                await start(f.selectRuins()); // The existing helper selects Ruins.HighRoller.
                verifyDungeon(f,generation,false);
            }
        }
        await start(f.selectArena());
        const arena = f.read(`prepared-source-${generation}.json`);
        assert.equal(arena.roundMode,'rglike');
        assert(!Object.hasOwn(arena,'dungeonDifficulty'));
        assert.equal(fs.readFileSync(path.join(f.directory,`layout-source-${generation}.bin`))
            .toString('ascii',0,8),'DLRGL001');
        await start(normal(1,'Ruins'),true);
        const prepared = verifyDungeon(f,generation,true);
        assert.equal(f.matches().filter(row=>row.state==='aborted').length,generation-1);
        assert.equal(f.enter(prepared.matchId,prepared.items).state,'entered');
        assert.equal(f.assigns(),0);
    });

test('the real read-only Normal button starts a preselected dungeon without a selection packet',
    {skip:process.platform!=='win32',timeout:120000},async t=>{
        const {promisify}=require('node:util');
        const execute=promisify(require('node:child_process').execFile);
        const branch=path.resolve(__dirname,'../../..');
        const f=await fixture(t,'Fighter',{source:'staged'});
        assert(!f.context.dungeonSelection);
        const compiler=path.resolve(branch,'../../tools/portable/zig-x86_64-windows-0.14.1/zig.exe');
        const exe=path.join(f.folder,'fixture-normal-button.exe');
        await execute(compiler,['c++','-std=c++17','-O1',path.join(branch,'qa/start/button-pipe.cpp'),'-o',exe],
            {cwd:f.folder,windowsHide:true,env:{...process.env,ZIG_GLOBAL_CACHE_DIR:path.join(f.folder,'zig-global'),
                ZIG_LOCAL_CACHE_DIR:path.join(f.folder,'zig-local')}});
        const click=async normal=>Number((await execute(exe,[String(f.control.liveInput.nonce),
            ...(normal?['--normal']:[])],{cwd:f.folder,windowsHide:true,timeout:8000})).stdout.trim());
        assert.equal(await click(true),1,f.trace());
        verifyDungeon(f,1,true);
        assert.equal(await click(true),1,f.trace());
        assert.equal(f.selectRuins().result,f.app.generic.SUCCESS);
        assert.equal(await click(true),0,f.trace());
        assert.equal(await click(false),2,f.trace());
        verifyDungeon(f,2,false);
        assert.equal(f.selectArena().result,f.app.generic.SUCCESS);
        assert.equal(await click(true),0,f.trace());
        assert.equal(f.matches().length,2);
        assert.deepEqual(f.current(),f.original);
        assert.equal(f.assigns(),0);
    });

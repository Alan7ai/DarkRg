'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const branch = path.resolve(__dirname, '../..');
const defaultBackend = path.join(branch, 'runtime/lower-floor-3744/backend');

function replace(source, before, after) {
    if (source.includes('\r\n')) {
        before = before.replaceAll('\n', '\r\n');
        after = after.replaceAll('\n', '\r\n');
    }
    if (source.split(after).length === 2) return source;
    assert.equal(source.split(before).length, 2, `Unexpected 3745 backend source near ${before}`);
    return source.replace(before, () => after);
}

function patchDirectory(source) {
    return replace(source, 'module.exports={dungeonDirectory};', `
// Observed lobby selection (command 51) in the recorded 100913 session.
function isRoguelikeSelection(selection){
 return selection?.gameTypeIndex===8&&selection.dungeonIdTag==='Id.Arena'&&selection.gearPoolIndex===0;
}
function branchDungeonDirectory({includeArena=true}={}){
 const dungeons=dungeonDirectory();
 if(!includeArena)return dungeons;
 const dungeonIndex=Math.max(...dungeons.map(d=>d.dungeonIndex))+1;
 return [...dungeons,{dungeonIndex,gameType:8,dungeonIdTag:'Id.Arena',dungeonPoolInfos:[{
  gearPoolIndex:0,maxIncludingRarity:0,isLegendaryStatusOnly:0,entranceGoldFee:0,entranceLevel:1,isRequireFullParty:0
 }]}];
}
module.exports={dungeonDirectory:branchDungeonDirectory,isRoguelikeSelection};`);
}

function patchApplication(source) {
    source = replace(source, "const {dungeonDirectory}=require('./dungeon-directory.cjs');",
        "const {dungeonDirectory,isRoguelikeSelection}=require('./dungeon-directory.cjs');");
    source = replace(source,
        '    if(result===results.FAIL_SERVER_DISABLE&&selection){',
        `    // Arena in this branch starts through the run-bound local controller.
    if(isRoguelikeSelection(selection)){
     answer('AUTO_MATCH_REG_RES',{result:results.FAIL_SERVER_DISABLE});break;
    }
    if(result===results.FAIL_SERVER_DISABLE&&selection){`);
    source = replace(source, 'this.dungeons=dungeonDirectory();',
        'this.dungeons=dungeonDirectory({includeArena:!customRoomUi&&!openDungeonProbe});');
    source = replace(source,
        'context.state=\'authenticated\';context.selectedCharacter=null;context.eulaHash=',
        `context.state='authenticated';context.selectedCharacter=null;if(isRoguelikeSelection(context.dungeonSelection))delete context.dungeonSelection;context.eulaHash=`);
    const directoryEnd = 'body:this.codec.encode(message,{infos:this.dungeons})});';
    const responseStart = 'return{commandId:responseId,';
    const previousSchedule = `${directoryEnd}
  if(!this.customRoomUi){
   const schedule='DC.Packet.SS2C_ARENA_SCHEDULE_NOT';
   const now=Math.floor(this.store.clock()/1000);
   const body=this.codec.encode(schedule,{schedules:[{gameType:8,beginUnixTime:now-86400,endUnixTime:now+86400}]});
   notifications.push({commandId:this.commands.S2C_ARENA_SCHEDULE_NOT,message:schedule,body});
  }
 }${responseStart}`;
    const enableArena = `${directoryEnd}
  if(!this.customRoomUi){
   // Wire policy 59 is the native ArenaEnabled policy (44).
   const policy='DC.Packet.SS2C_SERVICE_POLICY_NOT';
   const body=this.codec.encode(policy,{policyList:[{policyType:59,policyValue:1}]});
   notifications.push({commandId:this.commands.S2C_SERVICE_POLICY_NOT,message:policy,body});`;
    const directoryClose = `  }
 }${responseStart}`;
    const arenaAvailability = `${enableArena}
   // The native lobby also requires a window. Use whole Unix seconds from just
   // after the epoch through the last representable second of FDateTime.
   const schedule='DC.Packet.SS2C_ARENA_SCHEDULE_NOT';
   const scheduleBody=this.codec.encode(schedule,{schedules:[{gameType:8,beginUnixTime:1n,endUnixTime:253402300799n}]});
   notifications.push({commandId:this.commands.S2C_ARENA_SCHEDULE_NOT,message:schedule,body:scheduleBody});
${directoryClose}`;
    let previous = `${directoryEnd}}${responseStart}`;
    if(source.includes('policyType:59,policyValue:1'))previous = `${enableArena}\n${directoryClose}`;
    else if(source.includes('S2C_ARENA_SCHEDULE_NOT'))previous = previousSchedule;
    source = replace(source, previous, arenaAvailability);
    return replace(source,
        "    if(!selected)throw Object.assign(new Error('Unadvertised local dungeon selection'),{status:400});",
        `    if(!selected)throw Object.assign(new Error('Unadvertised local dungeon selection'),{status:400});
    if(selected.dungeonIdTag==='Id.Arena'&&(request.gearPoolIndex??0)!==0){
     answer('LOBBY_GAME_TYPE_SELECT_RES',{result:this.generic.FAIL_GENERAL});break;
    }`);
}

function patchStart(source) {
    if (source.includes('const fromNormalButton=')) return source;
    // Bring both the stock controller and the previous Arena release to the
    // same form before extending its start coalescing and publication checks.
    if (!source.includes('function dungeonDifficultyFor(')) source = patchArenaStart(source);
    const changes = [
        ["const roundModeFor=context=>isRoguelikeSelection(context?.dungeonSelection)?'rglike':undefined;",
         `const roundModeFor=context=>isRoguelikeSelection(context?.dungeonSelection)?'rglike':undefined;
function dungeonDifficultyFor(context){
 const selection=context?.dungeonSelection;
 if([1,3,4].includes(selection?.gameTypeIndex)&&
    ['Id.Dungeon.Ruins.Normal','Id.Dungeon.Random.Normal'].includes(selection.dungeonIdTag))return 'normal';
}`],
        ['  const roundMode=roundModeFor(context);',
         '  const roundMode=roundModeFor(context);\n  const dungeonDifficulty=dungeonDifficultyFor(context);'],
        ['  const sameMode=()=>roundModeFor(app.contexts.get(channel))===roundMode;',
         `  const sameMode=()=>{
   const current=app.contexts.get(channel);
   return roundModeFor(current)===roundMode&&dungeonDifficultyFor(current)===dungeonDifficulty;
  };`],
        ['pending.roundMode!==roundMode)', 'pending.roundMode!==roundMode||pending.dungeonDifficulty!==dungeonDifficulty)'],
        ['const job={characterId,roundMode};', 'const job={characterId,roundMode,dungeonDifficulty};'],
        ['stillValid()&&sameMode(),roundMode).finally(', 'stillValid()&&sameMode(),roundMode,dungeonDifficulty).finally('],
        ['async #start(player,app,stillValid,roundMode) {', 'async #start(player,app,stillValid,roundMode,dungeonDifficulty) {'],
        ['if(published.roundMode===roundMode){', 'if(published.roundMode===roundMode&&published.dungeonDifficulty===dungeonDifficulty){'],
        ['after:this.liveInput.generation,roundMode}', 'after:this.liveInput.generation,roundMode,dungeonDifficulty}'],
        ['  let prepared=this.#prepare(player,app,false,roundMode);',
         "  let prepared=this.#prepare(player,app,false,roundMode);\n  if(dungeonDifficulty==='normal')prepared.dungeonDifficulty=dungeonDifficulty;"],
    ];
    source = changes.reduce((text, [before, after]) => replace(text, before, after), source);
    source = replace(source, 'async startSelected(player,app,stillValid=()=>true) {',
        'async startSelected(player,app,stillValid=()=>true,normalButton=false) {');
    source = replace(source, '  const dungeonDifficulty=dungeonDifficultyFor(context);',
        `  // The original lobby may start directly on a preselected card. Only
  // use the validated Normal action if there is no conflicting selection.
  const fromNormalButton=normalButton===true;
  const difficultyFor=current=>!current?.dungeonSelection && fromNormalButton
   ? 'normal' : dungeonDifficultyFor(current);
  const dungeonDifficulty=difficultyFor(context);
  if(fromNormalButton && (dungeonDifficulty!=='normal'||!this.entryReady(accountId)))
   throw Error('Normal start does not match the active lobby selection');`);
    return replace(source, 'return roundModeFor(current)===roundMode&&dungeonDifficultyFor(current)===dungeonDifficulty;',
        'return !!current&&roundModeFor(current)===roundMode&&difficultyFor(current)===dungeonDifficulty;');
}

function patchLobbyStart(source) {
    // Each alias is read-only. No peer can provide an account, item, seed or
    // layout. Bind and close both aliases together, using the same run nonce.
    source = replace(source, '        this.server = net.createServer(socket => {',
        `        this.normalPipe = this.pipe + '-normal';
        try {
            this.server = await this.listenOn(this.pipe, false);
            this.normalServer = await this.listenOn(this.normalPipe, true);
        } catch (error) {
            await this.close();
            throw error;
        }
        this.note('lobby-ready');
    }
    async listenOn(pipe, normalButton) {
        const server = net.createServer(socket => {`);
    source = replace(source, '            this.dispatch(socket);','            this.dispatch(socket, normalButton);');
    const open = source.indexOf('        this.server.maxConnections=2;');
    if (open >= 0) {
        const close = source.indexOf("        this.note('lobby-ready');", open);
        assert(close > open, 'Unexpected lobby listener');
        const setup = source.slice(open, close).replaceAll('this.server.', 'server.').replace('server.listen(this.pipe,', 'server.listen(pipe,');
        source = source.slice(0, open) + setup + '        return server;' + source.slice(close+"        this.note('lobby-ready');".length);
    }
    source = replace(source, '    async dispatch(socket) {', '    async dispatch(socket, normalButton) {');
    source = replace(source, '()=>valid() && Date.now()-started<=3900);',
        '()=>valid() && Date.now()-started<=3900,normalButton);');
    source = replace(source, "this.note('published',{generation,elapsed:Date.now()-started});",
        "this.note('published',{generation,normalButton,dungeonDifficulty:published.dungeonDifficulty,roundMode:published.roundMode,elapsed:Date.now()-started});");
    return replace(source,'        if(this.server?.listening)await new Promise(resolve=>this.server.close(resolve));',
        `        await Promise.all([this.server, this.normalServer].map(server =>
            server?.listening ? new Promise(resolve=>server.close(resolve)) : undefined));`);
}

function patchArenaStart(source) {
    if (source.includes('const {rglike,starterItem}=bindEntryStarter')) {
        source = replace(source, 'const {rglike,starterItem}=bindEntryStarter', 'const {rglike}=bindEntryStarter');
        source = replace(source, 'buildEntryLoadout(prepared,starterItem,app)', 'buildEntryLoadout(prepared,rglike,app)');
    }
    const patches = [
        ["const {TutorialLiveInput}=require('./tutorial-live-input.cjs');", `const {TutorialLiveInput}=require('./tutorial-live-input.cjs');
const {isRoguelikeSelection}=require('./dungeon-directory.cjs');
const {requireBarbarian,bindEntryStarter,buildEntryLoadout}=require('../../../../../rglike/entry/barbarian-entry.cjs');
const roundModeFor=context=>isRoguelikeSelection(context?.dungeonSelection)?'rglike':undefined;`],
        ["  if(app.contexts.get(channel).lobbyEntryPending)throw Error('Lobby entry not released');", `  const context=app.contexts.get(channel);
  if(context.lobbyEntryPending)throw Error('Lobby entry not released');
  const roundMode=roundModeFor(context);
  if(roundMode==='rglike'){
   if(!this.entryReady(accountId))throw Error('Roguelike lobby route is not ready');
   requireBarbarian(app.store.getCharacter(accountId,characterId).class_id);
  }
  const sameMode=()=>roundModeFor(app.contexts.get(channel))===roundMode;`],
        ["   if(pending.characterId!==characterId)throw Error('Start selection changed');",
            "   if(pending.characterId!==characterId||pending.roundMode!==roundMode)throw Error('Start selection changed');"],
        ['  const job={characterId};\n  job.promise=this.#start(player,app,stillValid).finally(()=>{',
            '  const job={characterId,roundMode};\n  job.promise=this.#start(player,app,()=>stillValid()&&sameMode(),roundMode).finally(()=>{'],
        [' async #start(player,app,stillValid) {', ' async #start(player,app,stillValid,roundMode) {'],
        ['const snapshot=this.#loadout(player,app);',
            'const snapshot=this.#loadout(player,app,this.startOnClick);'],
        ['const before=this.#loadout(player,app);',
            "const before=this.#loadout(player,app,roundMode==='rglike');"],
        ['const current=this.#loadout(player,app);',
            "const current=this.#loadout(player,app,roundMode==='rglike');"],
        ['const data=this.#loadout({accountId,characterId},app);',
            "const data=this.#loadout({accountId,characterId},app,roundMode==='rglike');"],
        [' #loadout({accountId,characterId},app){',
            ' #loadout({accountId,characterId},app,readingLobby=false){'],
        ["if(loadout.status!=='ready'||!loadout.state||role.items.length>64)",
            `// Reading the lobby roster does not forward it to the 64-row ordinary game input.
   // RGL publishes only the separately reserved starter. Retain every original item for comparison.
   const limit=readingLobby?require('../store/inventory-rules.cjs').carryCapacity:64;
   if(!Number.isSafeInteger(limit)||loadout.status!=='ready'||!loadout.state||role.items.length>limit)`],
        [`  if(published) {
   if(published.characterId!==characterId||published.characterRevision!==before.characterRevision||
      published.equipmentRevision!==before.equipmentRevision)throw Error('Published start belongs to another selection');
   const m=app.store.db.prepare('SELECT state FROM matches WHERE id=?').get(published.matchId);
   if(m?.state!=='prepared')throw Error('Start already admitted');
   return published;
  }`, `  if(published) {
   if(published.accountId!==accountId||published.characterId!==characterId)throw Error('Published start belongs to another selection');
   const m=app.store.db.prepare('SELECT state,snapshot FROM matches WHERE id=? AND character_id=?').get(published.matchId,characterId);
   if(m?.state!=='prepared')throw Error('Start already admitted');
   if(published.roundMode===roundMode){
    if(published.characterRevision!==before.characterRevision||published.equipmentRevision!==before.equipmentRevision)
     throw Error('Published start belongs to another selection');
    return published;
   }
   if(this.liveInput.consumed()||!stillValid()||
      JSON.stringify(JSON.parse(m.snapshot).inventoryCaptureBinding)!==JSON.stringify(this.binding))
    throw Error('Previous round cannot be switched');
   app.store.abortMatch(accountId,published.matchId);
   this.liveInput.invalidatePublication(published.matchId);
  }`],
        ["  this.lobby.note('start-requested',{after:this.liveInput.generation});\n  const prepared=this.#prepare(player,app,false);\n  try {\n   const built=await this.liveInput.buildNextRoundLayout(prepared);", `  this.lobby.note('start-requested',{after:this.liveInput.generation,roundMode});
  let prepared=this.#prepare(player,app,false,roundMode);
  try {
   if(roundMode==='rglike'){
    const {rglike}=bindEntryStarter(app.store,{accountId,characterId,matchId:prepared.matchId,runId:this.binding.runId});
    prepared={...buildEntryLoadout(prepared,rglike,app),roundMode,rglike};
   }
   const built=await this.liveInput.buildNextRoundLayout(prepared);`],
        ['current.wire44Hex!==prepared.wire44Hex', 'current.wire44Hex!==before.wire44Hex'],
        ['JSON.stringify(current.equips)!==JSON.stringify(prepared.equips)', 'JSON.stringify(current.equips)!==JSON.stringify(before.equips)'],
        ['JSON.stringify(current.classPreparations)!==JSON.stringify(prepared.classPreparations)',
            'JSON.stringify(current.classPreparations)!==JSON.stringify(before.classPreparations)'],
        [' #prepare({accountId,characterId},app,publish){', ' #prepare({accountId,characterId},app,publish,roundMode){'],
        ['else match=app.store.prepareMatch(accountId,characterId,this.binding);',
            'else match=app.store.prepareMatch(accountId,characterId,this.binding,roundMode);'],
        ["throw new Error('A different or stale match is active');match=this.liveInput?", `throw new Error('A different or stale match is active');
    if(stored.roundMode!==roundMode)throw new Error('Prepared match belongs to another mode');
    match=this.liveInput?`],
        ["  if(op.startsWith('room-')){", `  const stored=JSON.parse(match.snapshot);
  const roguelike=stored.roundMode==='rglike';
  if(roguelike&&(op==='extract'||op.startsWith('room-')))
   throw Error('Roguelike uses its own settlement');
  if(op==='rglike-extract'||op==='rglike-cleared'){
   if(!roguelike||stored.rglike?.runId!==this.binding.runId)throw Error('Roguelike match required');
   require('../../../../../rglike/server/terminal.cjs').requireTerminal(this.liveInput?.lastPrepared,stored,match,op,body);
   if(!Array.isArray(body.capture?.items))throw Error('Full native item records required');
   for(const item of body.capture.items)app.codec.encode('DC.Packet.SItem',item.payload);
   const outcome=op==='rglike-extract'?'extracted':'cleared';
   const receipt=require('../store/rglike-settle-run.cjs').settleRun(app.store,{
    accountId,characterId,matchId,runId:this.binding.runId,outcome,capture:body.capture
   });
   return {...receipt,refreshed:refresh(accountId,characterId)};
  }
  if(op.startsWith('room-')){`],
    ];
    source = patches.reduce((text, [before, after]) => replace(text, before, after), source);
    return replace(source,
        '   return this.liveInput.publish(prepared,built);',
        `   if(roundMode!=='rglike')return this.liveInput.publish(prepared,built);
   const {bindPreparedGear}=require('../../../../../rglike/entry/gear-prepare.cjs');
   const prepareGear=deck=>bindPreparedGear(app.store,{
    accountId,characterId,matchId:prepared.matchId,runId:this.binding.runId,deck,codec:app.codec
   });
   return this.liveInput.publish(prepared,built,{prepareGear});`);
}

function patchService(source) {
    source = replace(source, "   const settled=op==='extract'&&typeof input?.matchId==='string'&&",
        `   const settlement=['extract','rglike-extract','rglike-cleared'].includes(op);
   const settled=settlement&&typeof input?.matchId==='string'&&`);
    return replace(source, "committed:op==='extract'&&!settled,", 'committed:settlement&&!settled,');
}

function patchPublication(source) {
    const baseline = `            publishBuiltLayout(this.directory, publication, value);
            publishPlan(publication, this.directory, ()=>publishCurrentInput(this.directory, generation, input));`;
    const v1 = `            if (value.roundMode !== 'rglike') publishBuiltLayout(this.directory, publication, value);
            publishPlan(publication, this.directory, () => {
                const roguelikeSlot = value.roundMode === 'rglike'
                    ? require('../../../../../rglike/core/plan.cjs').prepareRoguelikeSlot(this.directory, publication, value)
                    : null;
                try {
                    if (roguelikeSlot) {
                        value.rglikePlan = roguelikeSlot.identity;
                        publishBuiltLayout(this.directory, publication, value, input);
                        roguelikeSlot.commit();
                    }
                    publishCurrentInput(this.directory, generation, input);
                } catch (error) {
                    roguelikeSlot?.rollback();
                    throw error;
                }
            });`;
    const current = v1.replace('                const roguelikeSlot =',
        `                if (value.roundMode === 'rglike') assert(typeof prepareGear === 'function', 'Roguelike gear reservation is required');
                const roguelikeSlot =`).replace('prepareRoguelikeSlot(this.directory, publication, value)',
        'prepareRoguelikeSlot(this.directory, publication, value, {prepareGear})');
    const known = source.includes("if (value.roundMode !== 'rglike') publishBuiltLayout") ? v1 : baseline;
    source = replace(source, known, current);
    source = replace(source, '    publish(prepared, built) {', '    publish(prepared, built, {prepareGear} = {}) {');
    // Bind difficulty to this particular worker request, never to the lobby
    // singleton. The next match can have a different mode in the same process.
    source = replace(source, 'layout:this.layout, replay:this.layoutReplay',
        'layout:{...this.layout, dungeonDifficulty:prepared.dungeonDifficulty}, replay:this.layoutReplay');
    source = replace(source, '        const OPTIONS = this.layout;',
        '        const OPTIONS = {...this.layout, dungeonDifficulty:prepared.dungeonDifficulty};');
    source = replace(source, '        assert(publication.out && Boolean(publication.plan.inferno)',
        `        assert(publication.plan.dungeonDifficulty === OPTIONS.dungeonDifficulty &&
            !(prepared.roundMode === 'rglike' && OPTIONS.dungeonDifficulty !== undefined),
            'Layout difficulty does not match the prepared dungeon');
        assert(publication.out && Boolean(publication.plan.inferno)`);
    return replace(source,
        "                fs.existsSync(path.join(this.directory, 'dungeon-plan-' + generation + '.json'))) {",
        `                ['dungeon-plan','scene-plan'].some(name=>fs.existsSync(path.join(this.directory,name+'-'+generation+'.json')))) {`);
}

function patchLayout(source) {
    return replace(source,
        `    function publishBuiltLayout(directory, built, prepared) {
        const current = assertBoundDirectory(directory, runsRoot);
        const {plan, generation} = built;
        const bytes = verifiedNativeBytes(built);`,
        `    function publishBuiltLayout(directory, built, prepared, roguelikeInput) {
        const current = assertBoundDirectory(directory, runsRoot);
        const {plan, generation} = built;
        const normalBytes = verifiedNativeBytes(built);
        const bytes = prepared?.roundMode === 'rglike'
            ? require('../../rglike/ruins/layout.cjs').encodeRglLayout(roguelikeInput, {...plan, roundMode:'rglike'})
            : normalBytes;`);
}

function patchStore(source) {
    const oldReservation = 'snapshot.rglike=reserveStarter(this.db,character,snapshot.inventoryCaptureBinding.runId);';
    const reservation = 'snapshot.rglike=reserveStarter(this.db,character,snapshot.inventoryCaptureBinding.runId,snapshot.inventoryCaptureBinding.clientStartUtc);';
    if (source.includes(oldReservation)) source = replace(source, oldReservation, reservation);
    const module = "require('../../../../../rglike/entry/barbarian-entry.cjs')";
    const legacyStarter = `[${module}.starterItemFromSnapshot(snapshot.rglike)]`;
    const starterLoadout = `${module}.starterItemsFromSnapshot(snapshot.rglike)`;
    if (source.includes(legacyStarter)) source = replace(source, legacyStarter, starterLoadout);
    source = replace(source,
        'prepareMatch(accountId,characterId,nativeBinding){return this.tx(',
        'prepareMatch(accountId,characterId,nativeBinding,roundMode){return this.tx(');
    source = replace(source,
        "this.db.prepare('INSERT INTO matches VALUES(?,?,?,?,?,?)').run(id,characterId,'prepared',character.revision,json(snapshot),this.clock());",
        `if(roundMode!==undefined){
   if(roundMode!=='rglike'||!nativeBinding)throw Error('Unexpected match mode');
   const {reserveStarter}=require('../../../../../rglike/entry/barbarian-entry.cjs');
   snapshot.roundMode=roundMode;
   ${reservation}
  }
  this.db.prepare('INSERT INTO matches VALUES(?,?,?,?,?,?)').run(id,characterId,'prepared',character.revision,json(snapshot),this.clock());`);
    source = replace(source,
        "  if(match.entry_revision!==character.revision)this.db.prepare('UPDATE matches SET entry_revision=?,snapshot=? WHERE id=?').run(character.revision,json({...character,inventoryCaptureBinding:expected}),matchId);",
        `  if(match.entry_revision!==character.revision){
   const stored=JSON.parse(match.snapshot);
   const snapshot={...character,inventoryCaptureBinding:expected};
   if(stored.roundMode==='rglike'){
    snapshot.roundMode=stored.roundMode;
    snapshot.rglike=stored.rglike;
   }
   this.db.prepare('UPDATE matches SET entry_revision=?,snapshot=? WHERE id=?').run(character.revision,json(snapshot),matchId);
  }`);
    source = replace(source,
        'const items=snapshot.items.map(({id,slot,payload})=>({id,slot,payload}));snapshot.inventoryEntryCapture=',
        `const entryItems=snapshot.roundMode==='rglike'?
   ${starterLoadout}:snapshot.items;
  const items=entryItems.map(({id,slot,payload})=>({id,slot,payload}));snapshot.inventoryEntryCapture=`);
    return replace(source,
        '   const fingerprint=settlementFingerprint(newItems,snapshot.inventoryCaptureBinding);',
        `   if(snapshot.roundMode==='rglike')throw new Error('Roguelike uses its own settlement');
   const fingerprint=settlementFingerprint(newItems,snapshot.inventoryCaptureBinding);`);
}

const patches = {
    'src/app/lobby-start.cjs': patchLobbyStart,
    'src/app/dungeon-directory.cjs': patchDirectory,
    'src/app/application.cjs': patchApplication,
    'src/app/tutorial-inventory-control.cjs': patchStart,
    'src/app/tutorial-live-input.cjs': patchPublication,
    'src/store/store.cjs': patchStore,
    'src/server.cjs': patchService,
};

function filesFor(backendDirectory) {
    const files = Object.entries(patches).map(([relative, patch]) => [path.join(backendDirectory,relative),patch]);
    files.push([path.join(branch,'framework/layout/publish.cjs'),patchLayout]);
    return files.map(([file, patch]) => {
        assert.equal(fs.realpathSync.native(file), file, `Unexpected link at ${file}`);
        const before = fs.readFileSync(file, 'utf8');
        return {file, before, after:patch(before)};
    });
}

function installArenaBackend(backendDirectory=defaultBackend) {
    assert.equal(path.resolve(backendDirectory), defaultBackend, 'Install only in the 3745-rglike-1 backend');
    filesFor(defaultBackend);
    require('../entry/barbarian-entry.cjs');
    assert.equal(typeof require('../entry/gear-prepare.cjs').bindPreparedGear, 'function');
    assert.equal(typeof require('../core/plan.cjs').prepareRoguelikeSlot, 'function');
    assert.equal(typeof require('../ruins/layout.cjs').encodeRglLayout, 'function');
    assert.equal(typeof require('./terminal.cjs').requireTerminal, 'function');
    require('../settlement/install-settlement.cjs').installSettlement(defaultBackend);
    for (const {file, before, after} of filesFor(defaultBackend)) {
        if (after !== before) fs.writeFileSync(file, after);
    }
}

if (require.main === module) installArenaBackend(process.argv[2]);
module.exports = {installArenaBackend, patches, patchLayout};

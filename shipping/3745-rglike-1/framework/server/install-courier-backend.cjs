'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {randomUUID} = require('node:crypto');

const project = path.resolve(__dirname, '../..');
const baseline = path.join(project, 'runtime/lower-floor-3743/backend');
const candidate = path.join(project, 'runtime/lower-floor-3744/backend');

function replaceOnce(file, before, after) {
  const source = fs.readFileSync(file, 'utf8');
  if (source.includes('\r\n')) {
    before = before.replaceAll('\n', '\r\n');
    after = after.replaceAll('\n', '\r\n');
  }
  if (source.indexOf(before) < 0 || source.indexOf(before) !== source.lastIndexOf(before))
    throw new Error(`Unexpected 3743 baseline in ${path.basename(file)}`);
  fs.writeFileSync(file, source.replace(before, () => after));
}

function forbidLinks(directory) {
  for (let current = directory; path.relative(project, current); current = path.dirname(current)) {
    if (fs.existsSync(current) && fs.lstatSync(current).isSymbolicLink())
      throw new Error('Candidate path traverses a link');
  }
}

function target(destination) {
  const relative = path.relative(__dirname, destination);
  const isolatedTest = relative && !relative.startsWith('..') && !path.isAbsolute(relative) &&
    path.basename(destination) === 'backend';
  if (destination !== candidate && !isolatedTest) throw new Error('Expected the 3744 or a framework test backend directory');
  forbidLinks(destination);
  return isolatedTest;
}

function installDeath(destination) {
  destination = path.resolve(destination);
  target(destination);
  const files = {
    receipt: path.join(destination, 'src/app/tutorial-death.cjs'),
    store: path.join(destination, 'src/store/store.cjs'),
    controller: path.join(destination, 'src/app/tutorial-inventory-control.cjs'),
    server: path.join(destination, 'src/server.cjs'),
  };
  for (const file of Object.values(files)) forbidLinks(file);
  const receipt = fs.readFileSync(path.join(__dirname, 'tutorial-death.cjs'), 'utf8');
  if (fs.existsSync(files.receipt) && fs.readFileSync(files.receipt, 'utf8') !== receipt &&
      require('node:crypto').createHash('sha256').update(fs.readFileSync(files.receipt)).digest('hex') !==
        'c5b048e2a0f9ad2d098a07dbd542e0094e19c990f422f96a8696d74bf8a04758')
    throw new Error('Unexpected existing tutorial-death.cjs');

  function change(source, before, after) {
    if (source.includes('\r\n')) {
      before = before.replaceAll('\n', '\r\n');
      after = after.replaceAll('\n', '\r\n');
    }
    if (source.split(after).length === 2) return source;
    if (source.split(before).length !== 2) throw new Error(`Unexpected 3744 death install anchor: ${before}`);
    return source.replace(before, () => after);
  }

  let store = fs.readFileSync(files.store, 'utf8');
  store = change(store, "abortMatch(accountId,matchId){return this.tx(()=>{const match=this.db.prepare('SELECT m.* FROM matches m JOIN characters c ON c.id=m.character_id WHERE m.id=? AND c.account_id=?').get(matchId,accountId);if(!match||!['prepared','entered'].includes(match.state))throw new Error('Match cannot be aborted');this.db.prepare(\"UPDATE matches SET state='aborted' WHERE id=?\").run(matchId);});}",
    `abortMatch(accountId,matchId,death){return this.tx(()=>{
  const match=this.db.prepare('SELECT m.* FROM matches m JOIN characters c ON c.id=m.character_id WHERE m.id=? AND c.account_id=?').get(matchId,accountId);
  if(!match||!['prepared','entered'].includes(match.state))throw new Error('Match cannot be aborted');
  if(death===undefined){this.db.prepare("UPDATE matches SET state='aborted' WHERE id=?").run(matchId);return;}
  const snapshot=JSON.parse(match.snapshot);
  if(match.state!=='entered'||!snapshot.inventoryEntryCapture||snapshot.inventoryDeath||
     this.db.prepare('SELECT 1 FROM settlements WHERE match_id=?').get(matchId))throw new Error('Match cannot record player death');
  snapshot.inventoryDeath=death;
  this.db.prepare("UPDATE matches SET state='aborted',snapshot=? WHERE id=?").run(json(snapshot),matchId);
 });}`);

  let controller = fs.readFileSync(files.controller, 'utf8');
  controller = change(controller, `   if(previous?.state!=='extracted'||JSON.stringify(JSON.parse(previous.snapshot).inventoryCaptureBinding)!==JSON.stringify(this.binding))throw new Error('Previous bound round must be extracted');`,
    `   const snapshot=previous&&JSON.parse(previous.snapshot);
   const died=previous?.state==='aborted'&&snapshot.inventoryDeath?.reason==='player-health-zero'&&
      snapshot.inventoryDeath.generation===source?.sourceGeneration;
   if((previous?.state!=='extracted'&&!died)||JSON.stringify(snapshot?.inventoryCaptureBinding)!==JSON.stringify(this.binding))throw new Error('Previous bound round must be extracted or have a confirmed player death');`);
  controller = change(controller, "  if(op==='abort'){", `  if(op==='death')return require('./tutorial-death.cjs').recordDeath(this.liveInput,this.binding,body,app,refresh,match);
  if(op==='abort'){`);

  let server = fs.readFileSync(files.server, 'utf8');
  const auditTail = '     ...(result.courierVisits?{courierVisits:result.courierVisits}:{})});';
  server = change(server, auditTail, `     ...(result.outcome==='death'?{outcome:result.outcome,generation:result.generation,
       planHash:result.planHash,deathApplied:result.applied,characterUnchanged:result.characterUnchanged,refreshed:result.refreshed}:{}),
${auditTail}`);

  for (const [key, content] of Object.entries({receipt, store, controller, server})) {
    const file = files[key];
    if (fs.existsSync(file) && fs.readFileSync(file, 'utf8') === content) continue;
    const temporary = file + '.' + randomUUID() + '.tmp';
    fs.writeFileSync(temporary, content, {flag: 'wx'});
    try { fs.renameSync(temporary, file); }
    finally { fs.rmSync(temporary, {force: true}); }
  }
  return Object.values(files);
}

function install(destination) {
  destination = path.resolve(destination);
  const isolatedTest = target(destination);
  forbidLinks(path.join(destination, 'data', 'local.sqlite'));
  forbidLinks(path.join(destination, 'logs', 'service.jsonl'));
  forbidLinks(path.join(destination, 'run-state.json'));
  for (const name of ['src', 'config']) {
    if (fs.existsSync(path.join(destination, name))) throw new Error('Candidate src/config must be new');
  }
  fs.mkdirSync(destination, {recursive: true});
  for (const name of ['src', 'config'])
    fs.cpSync(path.join(baseline, name), path.join(destination, name), {recursive: true, errorOnExist: true});
  const file = name => path.join(destination, 'src/store', name);
  fs.copyFileSync(path.join(__dirname, 'courier-visit.cjs'), file('courier-visit.cjs'));
  replaceOnce(file('courier-journal.cjs'),
    'module.exports = {importCourierJournal};',
    'module.exports = {importCourierJournal, digest, observedPlayer, observedCargo, identity, identityFields, durationMs};');
  replaceOnce(file('courier-room.cjs'),
    'function courierRoom(store, op, body) {',
    `function courierRoom(store, op, body) {
  const visits = require('./courier-visit.cjs');
  if (body.roomVisit !== undefined) {
    ensureCourierTables(store.db);
    return visits.courierVisit(store, op, body, {validateCapture, receiverCells});
  }
  if (visits.hasVisits(store.db, body.matchId)) throw new Error('Courier room visit is required');`);
  replaceOnce(file('store.cjs'),
    '   const deposited=this.db.prepare',
    `   const courierVisits=require('./courier-visit.cjs').stageVisitShipments(this.db,matchId,ids,finalCapture);
   const deposited=this.db.prepare`);
  replaceOnce(file('store.cjs'),
    'itemCount:newItems.length,...(itemIdMappings.length?{itemIdMappings}:{})',
    'itemCount:newItems.length,...(courierVisits?{courierVisits}:{}),...(itemIdMappings.length?{itemIdMappings}:{})');

  const server = path.join(destination, 'src/server.cjs');
  replaceOnce(server, 'floorCandidate:3743', 'floorCandidate:3744');
  replaceOnce(server, "path.join(PROJECT,'backend/run-state.json')", "path.join(INSTANCE,'backend/run-state.json')");
  replaceOnce(server,
    `   const result=await inventoryController.handle(op,input,application,(accountId,characterId)=>lobby.refreshCharacter(accountId,characterId));
   audit('tutorial_inventory_control',{operation:op,matchId:result.matchId??result.id,committed:op==='extract'});send(res,200,result);return;`,
    `   const settled=op==='extract'&&typeof input?.matchId==='string'&&
     Boolean(store.db.prepare('SELECT 1 FROM settlements WHERE match_id=?').get(input.matchId));
   const result=await inventoryController.handle(op,input,application,(accountId,characterId)=>lobby.refreshCharacter(accountId,characterId));
   audit('tutorial_inventory_control',{operation:op,matchId:result.matchId??result.id,committed:op==='extract'&&!settled,
     ...(result.roomVisit!==undefined?{roomVisit:result.roomVisit,revision:result.revision,deadline:result.deadline,
       sealed:result.sealed,aborted:result.aborted,cargoCount:result.courier.length}:{}),
     ...(result.courierVisits?{courierVisits:result.courierVisits}:{})});
   send(res,200,result);return;`);
  if (isolatedTest) {
    const projectFromInstance = path.relative(path.dirname(destination), project);
    replaceOnce(server, "path.resolve(INSTANCE,'../..')", `path.resolve(INSTANCE,${JSON.stringify(projectFromInstance)})`);
    const app = path.join(destination, 'src/app');
    const shared = [
      ['role-record-publisher.cjs', 'backend/src/app/role-record-publisher.cjs'],
      ['tutorial-live-input.cjs', 'backend/src/app/tutorial-live-input.cjs'],
      ['tutorial-live-input.cjs', 'tools/map-ui-3701-publish-layout.cjs'],
    ];
    for (const [file, dependency] of shared) {
      const local = path.relative(app, path.join(project, dependency)).split(path.sep).join('/');
      replaceOnce(path.join(app, file), `require('../../../../../${dependency}')`, `require('${local}')`);
    }
  }
  installDeath(destination);
  return destination;
}

if (require.main === module) {
  if (process.argv.length === 4 && process.argv[2] === '--death-only') {
    for (const file of installDeath(process.argv[3])) console.log(file);
  } else if (process.argv.length === 3) {
    console.log(install(process.argv[2]));
  } else {
    throw new Error('Usage: node install-courier-backend.cjs [--death-only] <3744-backend-directory>');
  }
}

module.exports = {install, installDeath};

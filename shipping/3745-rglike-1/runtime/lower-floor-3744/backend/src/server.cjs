'use strict';
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {loadSchema}=require('./protocol/schema.cjs');
const {Store}=require('./store/store.cjs');
const {Application,nativeGoldsmithDirectorySHA256}=require('./app/application.cjs');
const {nativeSocketEnchantSHA256,nativeJewelerAffixesSHA256,nativeCraftQualitySHA256,affixReworkSHA256}=require('./store/jeweler-affixes.cjs');
const affixReworkImplementationSHA256=crypto.createHash('sha256').update(fs.readFileSync(require.resolve('./store/jeweler-affixes.cjs'))).digest('hex');
const {createLobby}=require('./net/lobby.cjs');
const {initializeLocalProfile}=require('./app/local-account-name.cjs');
const {WorldService}=require('./app/world-service.cjs');
const {controlledRoleOptions}=require('./app/role-record-publisher.cjs');
const {TutorialInventoryControl}=require('./app/tutorial-inventory-control.cjs');
const INSTANCE=path.resolve(__dirname,'../..');
const PROJECT=path.resolve(INSTANCE,'../..');
function inside(file){const resolved=path.resolve(file),relative=path.relative(PROJECT,resolved);if(relative.startsWith('..')||path.isAbsolute(relative))throw new Error('Output must remain in DND');return resolved;}
function classAssets(index){const names=new Set();for(const line of fs.readFileSync(index,'utf8').split(/\r?\n/)){const match=line.match(/\/PlayerCharacter\/PlayerCharacter\/(Id_PlayerCharacter_[^/\t]+)\.uasset\t|\/DT_PlayerCharacter\/PlayerCharacter\/(Id_PlayerCharacter_[^/\t]+)\.uasset\t/);if(match)names.add(match[1]||match[2]);}return [...names];}
function merchantAssets(index){const names=new Set();for(const line of fs.readFileSync(index,'utf8').split(/\r?\n/)){const match=line.match(/\/Merchant\/Merchant\/(Id_Merchant_[^/\t]+)\.uasset\t/);if(match)names.add(match[1]);}return [...names].sort();}
function createService({database=path.join(INSTANCE,'backend/data/local.sqlite'),log=path.join(INSTANCE,'backend/logs/service.jsonl'),tcpPort,replyHeaderMode='server_one',loginAddress='',loginResult='SUCCESS',eulaStatus='DISAGREE',openDungeonProbe=false,accountStatus=2,merchantDirectory='catalog',worldService,worldEndpointBound,nativeHandoff,nativeHandoffFactory,customRoomUi=false,jewelerPreview=false,affixRework=false,tutorialInventoryControl,tutorialInventoryControlFactory,lobbyReadyTimeoutMs}={}){if(!['catalog','empty'].includes(merchantDirectory))throw new Error('Unsupported merchant diagnostic mode');
 let inventoryController=tutorialInventoryControl?new TutorialInventoryControl(tutorialInventoryControl):null;
 if(tutorialInventoryControlFactory&&typeof tutorialInventoryControlFactory!=='function')throw new Error('Inventory controller factory must be callable');
 if(inventoryController&&replyHeaderMode!=='server_one')throw new Error('Inventory controller requires normal server reply headers');
 const schema=loadSchema(path.join(PROJECT,'research/evidence/descriptors')),store=new Store(inside(database)),catalog=classAssets(path.join(PROJECT,'research/evidence/asset-index.tsv')),world=worldService||new WorldService({manifestPath:inside(process.env.DND_LOCAL_WORLD_MANIFEST||path.join(PROJECT,'runtime/local-world.json'))}),application=new Application(schema,store,{classAssets:catalog,merchantAssets:merchantDirectory==='catalog'?merchantAssets(path.join(PROJECT,'research/evidence/asset-index.tsv')):[],loginAddress,loginResult,eulaStatus,openDungeonProbe,accountStatus,worldService:world,worldEndpointBound,nativeHandoff,nativeHandoffFactory,customRoomUi,jewelerPreview,affixRework});const logPath=inside(log);fs.mkdirSync(path.dirname(logPath),{recursive:true});
 const roomClock=require('./store/courier-room.cjs');
 roomClock.scheduleCourierClock(store);
 const audit=(event,data={})=>fs.appendFileSync(logPath,JSON.stringify({time:new Date().toISOString(),event,...data})+'\n');
 // Existing dispatch remains authoritative. The optional run-local source
 // observes successful lobby operations synchronously before their response.
 const completeAccountName=initializeLocalProfile(application);
 const originalDispatch=application.dispatch.bind(application);
 application.dispatch=(channel,commandId,bytes)=>{
  const result=originalDispatch(channel,commandId,bytes);
  completeAccountName(channel,commandId,result);
  try{inventoryController?.observeSelection(application,channel);}catch(error){audit('tutorial_live_input_publication_failed',{commandId,error:error.message});}
  if(result.operation?.type==='merchant_enchant')audit('merchant_enchant_result',result.operation);
  if(result.operation?.type==='collector_sale')audit('collector_sale_result',result.operation);
  if(result.operation?.action==='expandStorage')audit('expand_storage_result',result.operation);
  return result;
 };
 // The first lobby packet may precede the controller's first authenticated
 // POST. Never interpret a lazy controller as a standalone lobby.
 const entryReady=accountId=>inventoryController?inventoryController.entryReady(accountId):!tutorialInventoryControlFactory;
 const lobby=createLobby(application,audit,{replyHeaderMode,entryReady,lobbyReadyTimeoutMs});let httpAddress=null,closed=false;
 const send=(res,status,value)=>{res.writeHead(status,{'content-type':'application/json','cache-control':'no-store'});res.end(JSON.stringify(value));};
 const server=http.createServer(async(req,res)=>{const route=(req.url||'/').split('?')[0];try{
  if(!['127.0.0.1','::ffff:127.0.0.1','::1'].includes(req.socket.remoteAddress)){send(res,403,{error:'loopback_only'});return;}
  if(req.headers.origin){send(res,403,{error:'browser_origin_not_supported'});return;}
  if(req.method==='POST'&&route.startsWith('/__local/tutorial-inventory/')){
   if(!inventoryController&&tutorialInventoryControlFactory){
    if(replyHeaderMode!=='server_one')throw new Error('Inventory controller requires normal server reply headers');
    inventoryController=new TutorialInventoryControl(tutorialInventoryControlFactory());
    if(!inventoryController.startOnClick)lobby.recheckEntries();
   }
   if(!inventoryController){send(res,404,{error:'inventory_controller_disabled'});return;}
   if(!inventoryController.authorize(req.headers['x-dnd-inventory-control'])){send(res,403,{error:'inventory_controller_denied'});return;}
   const chunks=[];let bytes=0;for await(const chunk of req){bytes+=chunk.length;if(bytes>1024*1024){send(res,413,{error:'message_too_large'});return;}chunks.push(chunk);}
   const op=route.slice('/__local/tutorial-inventory/'.length),input=JSON.parse(Buffer.concat(chunks).toString('utf8'));
   const settlement=['extract','rglike-extract','rglike-cleared'].includes(op);
   const settled=settlement&&typeof input?.matchId==='string'&&
     Boolean(store.db.prepare('SELECT 1 FROM settlements WHERE match_id=?').get(input.matchId));
   const result=await inventoryController.handle(op,input,application,(accountId,characterId)=>lobby.refreshCharacter(accountId,characterId));
   audit('tutorial_inventory_control',{operation:op,matchId:result.matchId??result.id,committed:settlement&&!settled,
     ...(result.roomVisit!==undefined?{roomVisit:result.roomVisit,revision:result.revision,deadline:result.deadline,
       sealed:result.sealed,aborted:result.aborted,cargoCount:result.courier.length}:{}),
     ...(result.outcome==='death'?{outcome:result.outcome,generation:result.generation,
       planHash:result.planHash,deathApplied:result.applied,characterUnchanged:result.characterUnchanged,refreshed:result.refreshed}:{}),
     ...(result.outcome==='abandon'?{outcome:result.outcome,generation:result.generation,
       planHash:result.planHash,abandonApplied:result.applied,characterUnchanged:result.characterUnchanged}:{}),
     ...(result.courierVisits?{courierVisits:result.courierVisits}:{})});
   if(op==='route-ready'&&result.ready)lobby.recheckEntries();
   send(res,200,result);return;
  }
  if(req.method==='GET'&&route==='/dc/helloWorld'){const address=lobby.server.address();if(!address||!httpAddress){send(res,503,{error:'local_lobby_not_ready'});return;}send(res,200,{ipAddress:'127.0.0.1',port:address.port,remote:'http://127.0.0.1:'+httpAddress.port,underMaintenance:0,maintenanceRemainTimeSec:'0',maintenanceNewsURL:''});audit('discovery_response',{lobbyPort:address.port,clientAcceptance:false});return;}
  if(req.method==='GET'&&route==='/__local/status'){const worldStatus=application.worldService.snapshot();send(res,200,{version:schema.clientVersion,mode:'single-local-profile',supportedTransport:'http_discovery_and_tcp',replyHeaderMode,loginAddress,loginResult,eulaStatus,merchantDirectory,jewelerPreview:application.jewelerPreview,affixRework:application.affixRework,affixReworkSHA256,affixReworkImplementationSHA256,nativeJewelerAffixesSHA256,nativeGoldsmithDirectorySHA256,nativeSocketEnchantSHA256,nativeCraftQualitySHA256,openDungeonProbe,accountStatus,gameTcpFraming:'static_evidence_only',lobbyPort:lobby.server.address()?.port??null,clientAcceptance:false,worldAvailable:worldStatus.available,world:worldStatus,classes:application.classAssets.size});return;}
  if(req.method==='POST'&&route==='/__local/channels'){const channel=application.open();audit('local_channel_open');send(res,201,{channel});return;}
  if(req.method==='POST'&&route==='/__local/message'){
   const commandId=Number(req.headers['x-dnd-command']),channel=req.headers['x-dnd-channel'];if(!Number.isInteger(commandId)||typeof channel!=='string'){send(res,400,{error:'command_and_channel_required'});return;}
   const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>1024*1024){send(res,413,{error:'message_too_large'});return;}chunks.push(chunk);}const input=Buffer.concat(chunks),output=application.dispatch(channel,commandId,input);if(output.sendOnly){audit('local_send_only_message',{requestCommand:commandId,inputBytes:input.length});res.writeHead(204,{'cache-control':'no-store'});res.end();return;}audit('local_message',{requestCommand:commandId,responseCommand:output.commandId,inputBytes:input.length,outputBytes:output.body.length,inputSHA256:crypto.createHash('sha256').update(input).digest('hex')});res.writeHead(200,{'content-type':'application/octet-stream','x-dnd-command':String(output.commandId),'cache-control':'no-store'});res.end(output.body);return;
  }
  audit('unverified_route',{method:req.method,path:route.slice(0,256)});send(res,501,{error:'game_route_not_verified',note:'No production discovery route or framing is guessed.'});
 }catch(error){audit('request_error',{path:route,status:error.status||400,error:error.message});if(!res.headersSent)send(res,error.status||400,{error:error.message});else res.destroy();}});
 server.requestTimeout=10000;server.headersTimeout=10000;
 return{server,lobby,application,store,async start(port=18080){await lobby.start(tcpPort??(port===0?0:18081));try{return await new Promise((resolve,reject)=>{const error=e=>{server.off('listening',ready);reject(e);},ready=()=>{server.off('error',error);httpAddress=server.address();audit('service_ready',{pid:process.pid,address:httpAddress,lobbyAddress:lobby.server.address(),clientAcceptance:false});resolve(httpAddress);};server.once('error',error);server.once('listening',ready);server.listen(port,'127.0.0.1');});}catch(error){await lobby.close();throw error;}},async close(){if(closed)return;closed=true;if(server.listening)await new Promise((resolve,reject)=>server.close(error=>error?reject(error):resolve()));await inventoryController?.close();await lobby.close();store.close();}};
}
if(require.main===module){const service=createService({replyHeaderMode:process.env.DND_LOCAL_REPLY_HEADER_MODE||'server_one',loginAddress:process.env.DND_LOCAL_LOGIN_ADDRESS||'',loginResult:process.env.DND_LOCAL_LOGIN_RESULT||'SUCCESS',eulaStatus:process.env.DND_LOCAL_EULA_STATUS||'DISAGREE',customRoomUi:process.env.DND_LOCAL_CUSTOM_ROOM_UI==='1',openDungeonProbe:process.env.DND_LOCAL_OPEN_DUNGEON_PROBE==='1',merchantDirectory:process.env.DND_LOCAL_MERCHANT_DIRECTORY||'catalog',jewelerPreview:process.env.DND_LOCAL_JEWELER_3702==='1',affixRework:process.env.DND_LOCAL_AFFIX_REWORK_3711==='1',tutorialInventoryControlFactory:process.env.DND_TUTORIAL_INVENTORY_CONFIGURATION?()=>{const file=inside(process.env.DND_TUTORIAL_INVENTORY_CONFIGURATION),runs=path.join(PROJECT,'runtime/runs')+path.sep;if(!file.startsWith(runs))throw new Error('Inventory configuration outside controlled runs');const cfg=JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''));if(cfg.version!==3032||path.basename(path.dirname(file))!==cfg.binding?.runId)throw new Error('Inventory configuration run mismatch');return {...cfg,sourceDirectory:path.dirname(file)};}:undefined,nativeHandoffFactory:process.env.DND_ROLE_HANDOFF_CONFIGURATION?()=>controlledRoleOptions(inside(process.env.DND_ROLE_HANDOFF_CONFIGURATION)):undefined});service.start(Number(process.env.DND_LOCAL_PORT||18080)).then(address=>{const state={event:'service_ready',floorCandidate:3744,pid:process.pid,startedAt:new Date().toISOString(),address,lobbyAddress:service.lobby.server.address(),clientAcceptance:false};fs.writeFileSync(path.join(INSTANCE,'backend/run-state.json'),JSON.stringify(state,null,2));console.log(JSON.stringify(state));const stop=()=>service.close().then(()=>process.exit(0));process.once('SIGINT',stop);process.once('SIGTERM',stop);}).catch(error=>{console.error(error.message);service.store.close();process.exitCode=1;});}
module.exports={createService,classAssets,merchantAssets};










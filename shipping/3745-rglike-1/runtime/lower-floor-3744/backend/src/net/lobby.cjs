'use strict';
const net=require('node:net'),crypto=require('node:crypto');
const {FrameDecoder,encodeFrame}=require('../protocol/frame.cjs');

function createLobby(application,audit,{replyHeaderMode='server_one',entryReady=()=>true,lobbyReadyTimeoutMs=45000}={}){
 if(!Number.isSafeInteger(lobbyReadyTimeoutMs)||lobbyReadyTimeoutMs<=0||lobbyReadyTimeoutMs>=60000)
  throw Error('Lobby readiness deadline must precede socket timeout');
 const waiters=new Set();
 if(!['zero','server_one','observed_echo'].includes(replyHeaderMode))throw new Error('Unsupported reply header mode');
 const sockets=new Set(),channels=new Map();
 const server=net.createServer(socket=>{
  if(!['127.0.0.1','::ffff:127.0.0.1','::1'].includes(socket.remoteAddress)||sockets.size>=32){socket.destroy();return;}
  let channel;
  try{channel=application.open();}catch(error){audit('tcp_channel_open_refused',{error:error.message,clientAcceptance:false});socket.destroy();return;}
  sockets.add(socket);
  channels.set(channel,socket);
  const decoder=new FrameDecoder();
  let firstChunk=true,waiting=null;
  // Keep decoding heartbeat frames while the controller completes the initial
  // route. Business requests, including frames in the same chunk, stay in order.
  function holdEntry(input,output,responseValue,context){
   const {accountId,selectedCharacter}=context,started=performance.now();
   const pending=waiting={frames:[],bytes:0};
   context.lobbyEntryPending=true;
   const cancel=()=>{
    clearTimeout(timer);waiters.delete(check);socket.off('close',cancel);waiting=null;
   };
   const finish=reason=>{
    cancel();
    if(socket.destroyed||!socket.writable)return;
    try{
     const ok=reason==='ready';
     audit('tcp_lobby_entry_finished',{reason,elapsedMs:Math.round(performance.now()-started),queued:pending.frames.length});
     if(!ok){
      const failure={result:application.generic.FAIL_GENERAL};
      reply(input,{message:output.message,commandId:output.commandId,
        body:application.codec.encode(output.message,failure)},failure);
      return; // No success notifications or dependent operations on failure.
     }
     context.lobbyEntryPending=false;
     reply(input,output,responseValue);
     for(const frame of pending.frames)accept(frame);
    }catch(error){audit('tcp_lobby_release_error',{error:error.message});socket.destroy();}
   };
   const check=()=>{
    if(socket.destroyed)return cancel();
    if(application.contexts.get(channel)!==context||context.state!=='authenticated'||
       context.accountId!==accountId||context.selectedCharacter!==selectedCharacter||
       application.store.session(context.token)!==accountId)return finish('selection-changed');
    if(entryReady(accountId))finish('ready');
   };
   const timer=setTimeout(()=>finish('timeout'),lobbyReadyTimeoutMs);
   waiters.add(check);socket.once('close',cancel);
   audit('tcp_lobby_entry_wait',{timeoutMs:lobbyReadyTimeoutMs});
  }
  function accept(input){
   if(waiting&&input.commandId!==application.commands.C2S_ALIVE_REQ&&input.commandId!==application.commands.C2S_ALIVE_REVERSE_REQ){
    waiting.bytes+=input.body.length+8;
    if(waiting.frames.length>=64||waiting.bytes>1024*1024)throw Error('Pending lobby request limit');
    waiting.frames.push(input);
    return;
   }
   dispatch(input);
  }
  socket.setNoDelay(true);
  socket.setTimeout(60000,()=>socket.destroy());
  audit('tcp_connected',{clientAcceptance:false});
  socket.on('data',chunk=>{
   try{
    if(firstChunk){
     firstChunk=false;
     audit('tcp_initial_chunk',{chunkBytes:chunk.length,prefixHex:chunk.subarray(0,4096).toString('hex'),sampleTruncated:chunk.length>4096});
    }
    for(const input of decoder.iterate(chunk))accept(input);
   }catch(error){
    audit('tcp_protocol_error',{error:error.message,headerHex:decoder.header.subarray(0,decoder.headerUsed).toString('hex'),chunkBytes:chunk.length,chunkPrefixHex:chunk.subarray(0,256).toString('hex'),sampleTruncated:chunk.length>256});
    socket.destroy();
   }
  });
  function dispatch(input){
     // One business-specific observation for the registered test role. Do not
     // infer the uint32 move-direction meaning from descriptor field names.
     if(input.commandId===3071&&application.nativeHandoff.expectedCharacterId&&application.contexts.get(channel)?.selectedCharacter===application.nativeHandoff.expectedCharacterId){
      const request=application.codec.decode('DC.Packet.SC2S_CLASS_ITEM_MOVE_REQ',input.body);
      const describe=m=>!m?null:{index:m.index,type:m.type,move:m.move,...(!m.moveId||/^DesignData(?:Perk|Skill):Id_[A-Za-z0-9_]{1,100}$/.test(m.moveId)?{moveId:m.moveId||''}:{moveIdRejected:true})};
      audit('test_class_item_move_observed',{commandId:3071,oldMove:describe(request.oldMove),newMove:describe(request.newMove),handlerScope:'class_replace_equip_unequip'});
     }
     let output;
     try{output=application.dispatch(channel,input.commandId,input.body);}catch(error){
      output=application.recoverInteractionFailure(channel,input.commandId,error);
      if(!output)throw error;
      audit('tcp_business_rejected',{requestCommand:input.commandId,error:error.message,recovery:output.operation.recovery,transportRetained:true,implemented:false});
     }
     if(output.operation?.type==='inventory_move')audit('inventory_move_result',output.operation);
     if(output.operation?.type==='class_item_move')audit('class_item_move_result',output.operation);
     if(input.commandId===21&&application.contexts.get(channel)?.selectedCharacter){
      const selected=application.contexts.get(channel).selectedCharacter;
      audit('lobby_selected_character_binding',{selectedCharacterSHA256:crypto.createHash('sha256').update(selected).digest('hex'),matchesExpectedTestCharacter:!!application.nativeHandoff.expectedCharacterId&&selected===application.nativeHandoff.expectedCharacterId,remotePort:socket.remotePort});
     }
     if(output.sendOnly){audit('tcp_send_only_message',{requestCommand:input.commandId,inputHeaderUnknown:input.unknown,inputBytes:input.body.length});return;}
     const responseValue=application.codec.decode(output.message,output.body);
     if(input.commandId===application.commands.C2S_LOBBY_ENTER_REQ&&responseValue.result===application.generic.SUCCESS){
      const context=application.contexts.get(channel);
      if(!entryReady(context.accountId))return holdEntry(input,output,responseValue,context);
      context.lobbyEntryPending=false;
     }
     reply(input,output,responseValue);
  }
  function reply(input,output,responseValue){
     const requestPage=input.commandId===17?application.codec.decode('DC.Packet.SC2S_ACCOUNT_CHARACTER_LIST_REQ',input.body):null;
     const requestMatchRegistration=input.commandId===751?application.codec.decode('DC.Packet.SC2S_AUTO_MATCH_REG_REQ',input.body):null;
     const requestDungeonSelection=input.commandId===51?application.codec.decode('DC.Packet.SC2S_LOBBY_GAME_TYPE_SELECT_REQ',input.body):null;
     const requestRegion=input.commandId===47?application.codec.decode('DC.Packet.SC2S_LOBBY_REGION_SELECT_REQ',input.body).region:null;
     let requestNameHash=null;
     if([901,903].includes(input.commandId)){
      const requestValue=application.codec.decode(input.commandId===901?'DC.Packet.SC2S_FRIEND_CHECK_ACCOUNTNICKNAME_REQ':'DC.Packet.SC2S_FRIEND_CREATE_ACCOUNTNICKNAME_REQ',input.body);
      requestNameHash=crypto.createHash('sha256').update(requestValue.accountNickname||'','utf8').digest('hex');
     }
     const echoObserved=replyHeaderMode==='observed_echo'&&((input.commandId===11&&input.unknown===2)||(input.commandId===26&&input.unknown===3));
     const replyUnknown=replyHeaderMode==='server_one'?0x0100:(echoObserved?input.unknown:0);
     audit('tcp_message',{requestCommand:input.commandId,requestPage,requestDungeonSelection,requestRegion,requestMatchRegistration,responseResult:responseValue.result??responseValue.Result??null,requestNameHash,inputHeaderUnknown:input.unknown,responseHeaderUnknown:replyUnknown,responseCommand:output.commandId,inputBytes:input.body.length,outputBytes:output.body.length});
     for(const notification of output.notifications||[]){
      audit('tcp_notification',{commandId:notification.commandId,outputBytes:notification.body.length});
      socket.write(encodeFrame(notification.commandId,notification.body,replyHeaderMode==='server_one'?0x0100:0));
     }
     if(socket.writableLength>1024*1024)throw new Error('TCP output backpressure limit');
     socket.write(encodeFrame(output.commandId,output.body,output.headerUnknown??replyUnknown));
     for(const notification of output.postNotifications||[]){
      audit('tcp_post_response_notification',{commandId:notification.commandId,outputBytes:notification.body.length});
      socket.write(encodeFrame(notification.commandId,notification.body,notification.headerUnknown??(replyHeaderMode==='server_one'?0x0100:0)));
     }
     if(socket.writableLength>1024*1024)throw new Error('TCP output backpressure limit');
  }
  socket.on('error',error=>audit('tcp_socket_error',{error:error.code||error.message}));
  socket.on('close',()=>{channels.delete(channel);sockets.delete(socket);application.close(channel);audit('tcp_closed');});
 });
 return{
  server,
  sockets,
  recheckEntries(){for(const check of [...waiters])check();},
  refreshCharacter(accountId,characterId){
   let sent=0;
   for(const [channel,socket] of channels){
    const context=application.contexts.get(channel);
    if(socket.destroyed||context?.state!=='authenticated'||context.accountId!==accountId||context.selectedCharacter!==characterId)continue;
    const id=application.commands.C2S_LOBBY_CHARACTER_INFO_REQ;
    const output=application.dispatch(channel,id,application.codec.encode('DC.Packet.SC2S_LOBBY_CHARACTER_INFO_REQ',{}));
    socket.write(encodeFrame(output.commandId,output.body,replyHeaderMode==='server_one'?0x0100:0));++sent;
   }
   audit('committed_inventory_refresh',{channels:sent});return sent;
  },
  start(port){
   return new Promise((resolve,reject)=>{
    const failed=error=>{server.off('listening',ready);reject(error);},ready=()=>{server.off('error',failed);resolve(server.address());};
    server.once('error',failed);
    server.once('listening',ready);
    server.listen(port,'127.0.0.1');
   });
  },
  async close(){
   const closed=Array.from(sockets,socket=>new Promise(resolve=>{socket.once('close',resolve);socket.destroy();}));
   if(server.listening)await new Promise((resolve,reject)=>server.close(error=>error?reject(error):resolve()));
   await Promise.all(closed);
  },
 };
}
module.exports={createLobby};

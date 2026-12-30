'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const pages=require('../../runtime/lower-floor-3744/backend/src/app/pages-season.cjs');
const {loadSchema}=require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {Codec}=require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const schema=loadSchema(path.resolve(__dirname,'../../research/evidence/descriptors'));
const codec=new Codec(schema);
const commands=schema.enums['DC.Packet.PacketCommand'].values;
const generic=schema.enums['DC.Packet.PacketResult'].values;
const app=Object.freeze({generic,store:Object.freeze({clock:()=>Date.UTC(2026,11,19,7,8,9)})});

// Use the deployed codec both ways. Proto3 omits repeated fields with no entries.
function query(key,body={}) {
 const name='C2S_'+key+'_REQ',req='DC.Packet.S'+name,res='DC.Packet.SS2C_'+key+'_RES';
 const request=Object.freeze(codec.decode(req,codec.encode(req,body)));
 const answer=pages[name]({app,request,name});
 return codec.decode(res,codec.encode(res,answer));
}

test('season pages cover all twelve queries and leave all four mutations to the refusal path',()=>{
 const names=Object.keys(commands).filter(n=>/^C2S_(RANKING|RELIGION|ACHIEVEMENTS)_.*_REQ$/.test(n));
 const writes=['C2S_RANKING_REWARD_GET_REQ','C2S_RELIGION_UPDATE_OFFERING_REQ',
  'C2S_RELIGION_REGISTER_REQ','C2S_RELIGION_REWARD_GET_REQ'];
 assert.equal(names.length,16);
 assert.deepEqual(Object.keys(pages).sort(),names.filter(n=>!writes.includes(n)).sort());
 for(const name of Object.keys(pages)) {
  const key=name.slice(4,-4);
  assert.equal(commands['S2C_'+key+'_RES'],commands[name]+1);
  const result=query(key);
  if(!['RANKING_INFO','RANKING_AP_CONFIG'].includes(key))assert.equal(result.result,generic.SUCCESS);
  assert.deepEqual(query(key),result);
 }
});

test('empty rankings preserve filters and requested range without inserting a rank or fee',()=>{
 const filters={seasonId:'S',sheetId:'sheet',contentId:'content',periodIndex:3,characterClass:'class'};
 const range={...filters,startIndex:51,endIndex:100};
 assert.deepEqual(query('RANKING_INFO'),{currentDate:'2026-12-19',currentTime:'07:08:09'});
 assert.deepEqual(query('RANKING_RANGE',range),{result:generic.SUCCESS,...range,allRowCount:0});
 assert.deepEqual(query('RANKING_CHARACTER',{...filters,nickName:{originalNickName:'example'}}),
  {result:generic.SUCCESS,...filters,allRowCount:0});
 const ap={seasonId:'S',sheetId:'sheet',dungeonIdTag:'tag'};
 assert.deepEqual(query('RANKING_AP_CONFIG',ap),ap);
});

test('no religion season, rank, kill or eligible reward is created by reading pages',()=>{
 const season={seasonId:'S'},expected={result:generic.SUCCESS,...season};
 assert.deepEqual(query('RELIGION_GET_SEASON_INFO'),{result:generic.SUCCESS});
 for(const key of ['LIST','KILL_COUNT_LIST','REWARD_CHECK'])assert.deepEqual(query('RELIGION_'+key,season),expected);
 assert.deepEqual(query('RELIGION_REWARD_LIST',season),{...expected,accountSeasonTotalOffering:0n});
 const filters={...season,religionId:'R'};
 assert.deepEqual(query('RELIGION_PERSONAL_RANKING',filters),expected);
 assert.deepEqual(query('RELIGION_RANKING_LIST',{...filters,startIndex:5,endIndex:20,characterClass:'class'}),
  {...expected,religionId:'R'});
});

test('achievement filters cannot assert completion, invalidate IDs or override the server result',()=>{
 assert.deepEqual(query('ACHIEVEMENTS_LIST',{result:generic.FAIL_GENERAL,achievementIds:['Escape','unknown']}),
  {result:generic.SUCCESS});
});

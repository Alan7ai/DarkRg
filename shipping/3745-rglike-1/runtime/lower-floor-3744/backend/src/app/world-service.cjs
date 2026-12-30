'use strict';
const fs=require('node:fs');
const {udpEndpointOwned}=require('./world-endpoint.cjs');

const LOOPBACK_HOSTS=new Set(['127.0.0.1','::1','localhost']);
const CONTENT_ID=/^Id\.Dungeon\.[A-Za-z0-9_]+\.(Normal|HighRoller)$/;
function defaultProcessAlive(pid){
 try{process.kill(pid,0);return true;}catch(error){return Boolean(error&&error.code==='EPERM');}
}
function contentMode(contentId){
 return CONTENT_ID.exec(contentId)?.[1]??null;
}

class WorldService{
 constructor({manifestPath,processAlive=defaultProcessAlive,endpointOwned=udpEndpointOwned,now=Date.now}={}){
  if(typeof manifestPath!=='string'||!manifestPath)throw new Error('World manifest path is required');
  if(typeof endpointOwned!=='function')throw new Error('World endpoint check is required');
  this.manifestPath=manifestPath;
  this.processAlive=processAlive;
  this.endpointOwned=endpointOwned;
  this.now=now;
 }
 snapshot(){
  let text;
  try{text=fs.readFileSync(this.manifestPath,'utf8').replace(/^\uFEFF/,'');}
  catch(error){return{available:false,reason:error&&error.code==='ENOENT'?'manifest_missing':'manifest_unreadable'};}
  let manifest;
  try{manifest=JSON.parse(text);}
  catch{return{available:false,reason:'manifest_invalid_json'};}
  if(!manifest||typeof manifest!=='object'||Array.isArray(manifest))return{available:false,reason:'manifest_invalid_shape'};
  if(manifest.version!==1)return{available:false,reason:'manifest_unsupported_version'};
  if(manifest.state!=='ready')return{available:false,reason:'world_not_ready'};
  if(manifest.acceptingMatches!==true)return{available:false,reason:'world_not_accepting_matches'};
  if(!Number.isSafeInteger(manifest.pid)||manifest.pid<=0)return{available:false,reason:'invalid_process_id'};
  if(!this.processAlive(manifest.pid))return{available:false,reason:'world_process_not_alive'};
  if(typeof manifest.expiresAt!=='string'||!Number.isFinite(Date.parse(manifest.expiresAt)))return{available:false,reason:'invalid_expiry'};
  if(Date.parse(manifest.expiresAt)<=this.now())return{available:false,reason:'world_assignment_expired'};
  if(typeof manifest.contentId!=='string'||!manifest.contentId.trim())return{available:false,reason:'missing_content_id'};
  if(!CONTENT_ID.test(manifest.contentId))return{available:false,reason:'invalid_content_id'};
  const assignmentContentIds=manifest.assignmentContentIds??[];
  if(!Array.isArray(assignmentContentIds))return{available:false,reason:'invalid_assignment_content_ids'};
  if(assignmentContentIds.length>32)return{available:false,reason:'too_many_assignment_content_ids'};
  if(new Set(assignmentContentIds).size!==assignmentContentIds.length)return{available:false,reason:'duplicate_assignment_content_id'};
  const mode=contentMode(manifest.contentId);
  for(const contentId of assignmentContentIds){
   if(typeof contentId!=='string'||!CONTENT_ID.test(contentId))return{available:false,reason:'invalid_assignment_content_id'};
   if(contentMode(contentId)!==mode)return{available:false,reason:'assignment_mode_mismatch'};
  }
  const endpoint=manifest.endpoint;
  if(!endpoint||typeof endpoint!=='object')return{available:false,reason:'missing_endpoint'};
  if(endpoint.transport!=='udp')return{available:false,reason:'unsupported_transport'};
  if(!LOOPBACK_HOSTS.has(endpoint.host))return{available:false,reason:'non_loopback_world_endpoint'};
  if(!Number.isSafeInteger(endpoint.port)||endpoint.port<1024||endpoint.port>65535)return{available:false,reason:'invalid_world_port'};
  if(![18080,18081].includes(endpoint.port))return{available:false,reason:'world_port_not_allowed_by_firewall'};
  let endpointBound;
  try{endpointBound=Boolean(this.endpointOwned({processId:manifest.pid,port:endpoint.port,host:endpoint.host}));}
  catch{return{available:false,reason:'world_udp_endpoint_probe_failed'};}
  if(!endpointBound)return{available:false,reason:'world_udp_endpoint_not_bound'};
  let serviceUrl;
  try{serviceUrl=new URL(manifest.serviceUrl);}
  catch{return{available:false,reason:'invalid_service_url'};}
  const serviceHost=serviceUrl.hostname.replace(/^\[|\]$/g,'');
  if(serviceUrl.username||serviceUrl.password)return{available:false,reason:'service_url_credentials_not_allowed'};
  if(!['http:','https:'].includes(serviceUrl.protocol)||!LOOPBACK_HOSTS.has(serviceHost))return{available:false,reason:'non_loopback_service_url'};
  return{available:true,reason:'ready',pid:manifest.pid,contentId:manifest.contentId,assignmentContentIds:[...assignmentContentIds],endpoint:{transport:'udp',host:endpoint.host,port:endpoint.port},serviceUrl:manifest.serviceUrl,expiresAt:manifest.expiresAt};
 }
 assignmentFor({contentId}){
  const snapshot=this.snapshot();
  if(!snapshot.available)return null;
  if(snapshot.contentId!==contentId&&!snapshot.assignmentContentIds.includes(contentId))return null;
  return snapshot;
 }
}

module.exports={WorldService};

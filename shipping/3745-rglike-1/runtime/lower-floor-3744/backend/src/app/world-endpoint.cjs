'use strict';

const {execFileSync}=require('node:child_process');

const LOOPBACK_BINDINGS={
 '127.0.0.1':new Set(['127.0.0.1']),
 '::1':new Set(['[::1]','::1']),
 localhost:new Set(['127.0.0.1','[::1]','::1']),
};

function parseOwnedUdpEndpoints(output,processId){
 const endpoints=[];
 for(const line of String(output).split(/\r?\n/)){
  const columns=line.trim().split(/\s+/);
  if(columns.length<4||columns[0].toUpperCase()!=='UDP')continue;
  if(Number(columns.at(-1))!==processId)continue;
  const local=columns[1];
  const bracketed=/^\[([^\]]+)\]:(\d+)$/.exec(local);
  const ordinary=/^([^:]+):(\d+)$/.exec(local);
  const match=bracketed||ordinary;
  if(!match)continue;
  endpoints.push({host:bracketed?'['+match[1]+']':match[1],port:Number(match[2])});
 }
 return endpoints;
}

function udpEndpointOwned({processId,port,host='localhost',execFileSyncFn=execFileSync}){
 if(!Number.isSafeInteger(processId)||processId<=0)throw new Error('Invalid world process ID');
 if(!Number.isSafeInteger(port)||port<1024||port>65535)throw new Error('Invalid world UDP port');
 const acceptedHosts=LOOPBACK_BINDINGS[host];
 if(!acceptedHosts)throw new Error('Unsupported world UDP loopback host');
 const output=execFileSyncFn('netstat',['-ano','-p','UDP'],{
  encoding:'utf8',
  timeout:5000,
  windowsHide:true,
  stdio:['ignore','pipe','ignore'],
 });
 return parseOwnedUdpEndpoints(output,processId)
   .some(endpoint=>endpoint.port===port&&acceptedHosts.has(endpoint.host));
}

module.exports={parseOwnedUdpEndpoints,udpEndpointOwned};

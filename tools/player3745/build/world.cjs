'use strict';
const fs=require('node:fs'), path=require('node:path');
const assert=require('node:assert/strict');
const {collect}=require('./static-data.cjs');
const {build,loader}=require('./packed-runtime.cjs');
const {createHash}=require('node:crypto');
const runtimeFlags=require('./runtime-flags.cjs');
if (!runtimeFlags.every(arg=>process.execArgv.includes(arg))) {
  const result=require('node:child_process').spawnSync(process.execPath,[...runtimeFlags,__filename],{stdio:'inherit'});
  if(result.error) throw result.error;
  process.exit(result.status ?? 1);
}
const project=path.resolve(__dirname,'../../..');
const source=path.join(project,'shipping/3745-rglike-1');
const scratch=path.join(project,'out/rglike-player');
const core=path.join(scratch,'game/Core'), generated=path.join(scratch,'compiled');
const entry='runtime/lower-floor-3744/backend/src/server.cjs';
const {modules,data}=collect(source);
let service=modules.get(entry);
function cut(text, before, after, value) {
  const i=text.indexOf(before), j=text.indexOf(after,i+1);
  assert(i>=0&&j>i,before);
  return text.slice(0,i)+value+text.slice(j);
}
const auditImplementation = /const audit=\(event,[^\n]*?\);(?=\r?\n)/;
assert(auditImplementation.test(service));
service=service.replace(auditImplementation,"const audit=()=>{};");
assert(service.includes('const completeAccountName=initializeLocalProfile(application);'));
service=cut(service,"if(req.method==='GET'&&route==='/__local/status'","}catch(error){audit('request_error',","send(res,404,{});\n");
modules.set(entry,service);
for(const part of ['controller','round','courier','finish','main']){
  const name=part+'.cjs';
  modules.set('player/'+name,fs.readFileSync(path.join(__dirname,'../server',name),'utf8'));
}
for(const [k,body] of modules) {
  for (const [, name] of body.matchAll(/\brequire\(\s*['"](\.[^'"]+)['"]\s*\)/g)) {
    const file=path.posix.normalize(path.posix.join(path.posix.dirname(k),name));
    assert(modules.has(file)||data.has(file),k+' requires '+file);
  }
}
fs.mkdirSync(core,{recursive:true});
fs.mkdirSync(generated,{recursive:true});
const output=path.join(core,'World.bin');
const receipt=build({modules,data,entry:'player/main.cjs',output});
if(!fs.existsSync(path.join(core,'node.exe')) || fs.statSync(path.join(core,'node.exe')).size!==fs.statSync(process.execPath).size)
  fs.copyFileSync(process.execPath,path.join(core,'node.exe'));
const license=path.join(project,'tools/portable-backend-20261111/Node-LICENSE.txt');
fs.copyFileSync(license,path.join(core,'Node-LICENSE.txt'));
const reader=loader();
const cs='internal static class GameLibrary {\n internal static readonly string[] Flags = {'+
  [...runtimeFlags,'-'].map(flag=>JSON.stringify(flag)).join(',')+'};\n internal const string Reader = @\"'+reader.replaceAll('\"','\"\"')+'\";\n}\n';
fs.writeFileSync(path.join(generated,'GameLibrary.cs'),cs);
const fingerprint=f=>createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const report={...receipt,world:fingerprint(output),runtime:fingerprint(process.execPath),
   build:process.versions.node,content:[...modules.keys(),...data.keys()]};
fs.writeFileSync(path.join(scratch,'world-inventory.json'),JSON.stringify(report,null,2));
console.log(receipt,report.world);

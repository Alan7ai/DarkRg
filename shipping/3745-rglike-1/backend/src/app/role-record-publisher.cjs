'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{execFileSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../../..'),RUNS=path.join(ROOT,'runtime/runs')+path.sep;
function controlledRoleOptions(configuration){
 const file=path.resolve(configuration);
 if(!file.startsWith(RUNS))throw new Error('Role configuration outside controlled runs');
 const cfg=JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''));
 if(cfg.version!==748||cfg.enabled!==true||path.basename(path.dirname(file))!==cfg.expectedHost?.runName)throw new Error('Explicit controlled role configuration required');
 return {enabled:true,roleIdentityOnly:true,selectedLoadoutEnabled:cfg.selectedLoadoutEnabled===true,expectedCharacterId:cfg.expectedCharacterId||undefined,expectedHost:cfg.expectedHost,receiptPath:cfg.receiptPath,publishRoleIdentity(payload){
  const input=path.join(path.dirname(file),'selected-role-input.json'),ack=path.join(path.dirname(file),'selected-role-publication-ack.json');
  const body=JSON.stringify(payload);fs.writeFileSync(input,body,{flag:'wx'});
  const output=execFileSync(process.env.DND_PWSH || 'pwsh.exe',['-NoProfile','-NonInteractive','-File',path.join(ROOT,'runtime/Publish-SelectedRole748.ps1'),'-Publish','-Configuration',file,'-Payload',input],{encoding:'utf8',windowsHide:true,timeout:30000,maxBuffer:262144});
  const result=JSON.parse(output.trim());
  if(result.payloadSHA256!==crypto.createHash('sha256').update(body).digest('hex'))throw new Error('Published role payload digest mismatch');
  fs.writeFileSync(ack,JSON.stringify(result),{flag:'wx'});return result;
 }};
}
module.exports={controlledRoleOptions};

'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const file=path.resolve(__dirname,'../../config/native-class-perks.v1.json'),bytes=fs.readFileSync(file);
if(crypto.createHash('sha256').update(bytes).digest('hex')!=='8eb5207ee474f48389108408d286fbdb0d1b92e44741a896a8d4f90da690e5fc')throw new Error('Native class perk catalog hash mismatch');
const catalog=JSON.parse(bytes);
if(catalog.version!==1)throw new Error('Native perk catalog version');
function classPerkChoices(classId){
 const rows=catalog.classes[classId];if(!rows)return null;
 if(!rows.length||new Set(rows.map(r=>r.id)).size!==rows.length||rows.some(r=>r.canUse!==true||!r.classes.includes(classId)||!/^DesignDataPerk:Id_Perk_[A-Za-z0-9_]+$/.test(r.id)))throw new Error('Invalid native class-qualified perk catalog');
 return rows.map(r=>r.id);
}
module.exports={classPerkChoices};

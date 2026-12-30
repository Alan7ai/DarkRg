'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const file=path.resolve(__dirname,'../../config/native-class-skills.v1.json'),bytes=fs.readFileSync(file);
if(crypto.createHash('sha256').update(bytes).digest('hex')!=='9a98fae22ed5cc13ba69d68c6eb4ead6dee79b2ae0e92b448bf90734f9eeb901')throw new Error('Native class skill catalog hash mismatch');
const catalog=JSON.parse(bytes);
if(catalog.version!==1)throw new Error('Native skill catalog version');
function classSkillChoices(classId){
 const rows=catalog.classes[classId];if(!rows)return null;
 if(!rows.length||new Set(rows.map(r=>r.id)).size!==rows.length||rows.some(r=>r.canUse!==true||!r.classes.includes(classId)||!/^DesignDataSkill:Id_Skill_[A-Za-z0-9_]+$/.test(r.id)))throw new Error('Invalid native class-qualified skill catalog');
 return rows.map(r=>r.id);
}
module.exports={classSkillChoices};

'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {DatabaseSync,backup}=require('node:sqlite');
const root=path.resolve(__dirname,'../..');
const source=path.join(root,'runtime/lower-floor-3743/backend/data/local.sqlite');
const target=path.join(root,'runtime/lower-floor-3744');
const destination=path.join(target,'backend/data/local.sqlite');
const baseline=path.join(target,'role-backup/before-3744.sqlite');
const receipt=path.join(target,'role-backup/validation.json');

function sha(file){return createHash('sha256').update(fs.readFileSync(file)).digest('hex');}
function hashes(){
    const entries=[source,source+'-wal'].filter(f=>fs.existsSync(f));
    return entries.map(file=>({file:path.basename(file),sha256:sha(file)}));
}
function checkRows(db){
    assert.equal(db.prepare('pragma integrity_check').get().integrity_check,'ok');
    assert.equal(db.prepare('pragma foreign_key_check').all().length,0);
    const out={};
    for(const name of ['characters','items','matches','settlements','express_items']){
        if(!db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?").get(name))continue;
        const fingerprint=createHash('sha256');
        const sql=db.prepare('SELECT * FROM '+name+' ORDER BY rowid');
        let n=0;
        for(const row of sql.iterate()){fingerprint.update(JSON.stringify(row));n++;}
        out[name]={count:n,digest:fingerprint.digest('hex')};
    }
    assert(out.characters && out.items);
    return out;
}
async function prepare(){
    for(const file of [baseline,destination,receipt]){
        for(const ending of ['','-wal','-shm'])assert(!fs.existsSync(file+ending),'Refuse to replace role data: '+file);
        fs.mkdirSync(path.dirname(file),{recursive:true});
        assert.equal(fs.realpathSync.native(path.dirname(file)).toLowerCase(),path.dirname(file).toLowerCase());
    }
    const work=fs.mkdtempSync(path.join(target,'.roles-'));
    try{
        // Open SQLite only on our copy. Even WAL recovery must never write to
        // the previous version's profile, including its shared-memory file.
        const state=hashes();
        for(const row of state){
            const file=path.join(work,row.file);
            fs.copyFileSync(path.join(path.dirname(source),row.file),file,fs.constants.COPYFILE_EXCL);
            assert.equal(sha(file),row.sha256);
        }
        assert.deepEqual(hashes(),state,'Source has changed while copying');
        const copy=new DatabaseSync(path.join(work,'local.sqlite'));
        let rows;
        const saved=path.join(work,'consistent.sqlite');
        try{rows=checkRows(copy);await backup(copy,saved);}finally{copy.close();}
        const db=new DatabaseSync(saved,{readOnly:true});
        try{assert.deepEqual(checkRows(db),rows);}finally{db.close();}
        const candidate=path.join(work,'candidate.sqlite');
        fs.copyFileSync(saved,candidate,fs.constants.COPYFILE_EXCL);
        const {Store}=require(path.join(target,'backend/src/store/store.cjs'));
        const test=new Store(candidate);
        try{
            assert.deepEqual(checkRows(test.db),rows);
            test.db.exec('pragma wal_checkpoint(truncate)');
        }finally{test.close();}
        assert.deepEqual(hashes(),state);
        fs.copyFileSync(saved,baseline,fs.constants.COPYFILE_EXCL);
        fs.copyFileSync(candidate,destination,fs.constants.COPYFILE_EXCL);
        const validation={created:new Date().toISOString(),source:state,backup:sha(baseline),candidateAtCreation:sha(destination),
            checkedTables:Object.keys(rows),dataUnchanged:true,integrity:'ok',foreignKeyViolations:0};
        fs.writeFileSync(receipt,JSON.stringify(validation,null,2)+'\n',{flag:'wx'});
        console.log('Isolated backup and profile verified',validation.checkedTables);
    }finally{
        if(path.dirname(work)===target&&path.basename(work).startsWith('.roles-')&&fs.realpathSync.native(work)===work)
            fs.rmSync(work,{recursive:true,force:true});
    }
}
if(require.main===module)prepare().catch(err=>{console.error(err);process.exitCode=1;});

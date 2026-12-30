'use strict';
// Reproducible branch-only assembly. Never patch a base branch or a player's DB.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {patchWatcher}=require('../controller/patch-watchers.cjs');
const {patchSettlement,patchDeath}=require('../server/complete-offline-round.cjs');
const {installArenaBackend}=require('../server/install-arena-backend.cjs');
const root=path.resolve(__dirname,'../..');
assert.equal(path.basename(root),'3745-rglike-1');
const watchers=['3715','3724'].map(version=>{
    const file=path.join(root,'framework/server/candidate-controller-3744',
        'Watch-TwoModuleObservation3744-'+version+'.ps1');
    assert.equal(fs.realpathSync.native(file),file);
    const original=fs.readFileSync(file,'utf8'),installed=patchWatcher(original);
    assert.equal(patchWatcher(installed),installed);
    return {file,original,installed};
});
for (const [relative,patch] of [
    ['rglike/controller/Watch-RglikeSettlement3745.ps1',patchSettlement],
    ['framework/server/Watch-Death3744.ps1',patchDeath],
]) {
    const file=path.join(root,relative);
    assert.equal(fs.realpathSync.native(file),file);
    const original=fs.readFileSync(file,'utf8'),installed=patch(original);
    assert.equal(patch(installed),installed);
    watchers.push({file,original,installed});
}
installArenaBackend();
for (const {file,original,installed} of watchers) {
    if(original!==installed) fs.writeFileSync(file,installed,'utf8');
    assert.equal(fs.readFileSync(file,'utf8'),installed);
}
console.log('RGL arena backend, settlement and both round controllers installed in',path.basename(root));

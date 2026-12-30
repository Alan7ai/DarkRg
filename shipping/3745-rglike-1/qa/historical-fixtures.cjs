'use strict';

const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {createRequire}=require('node:module');
const {compileFunction}=require('node:vm');

const candidate=path.resolve(__dirname,'..');
const project=path.resolve(candidate,'../..');

// The candidate omits earlier, immutable test evidence. Resolve explicitly
// named historical files in the primary project without copying a profile.
function historicalFile(relative) {
    assert(!path.isAbsolute(relative) && !relative.split(/[\/\\]/).includes('..'));
    const file=path.join(project,relative);
    assert(fs.existsSync(file),'Missing historical fixture '+relative);
    return file;
}

const archiveId='InventoryRoundtrip-20261217-175513940';
function archivedRun() {
    const directory=historicalFile('runtime/runs/'+archiveId+'/profile-at-exit');
    assert(fs.statSync(directory).isDirectory());
    return archiveId;
}

function readArchiveReport() {
    archivedRun();
    return require(historicalFile('tools/qa3744/read-run.cjs'));
}

function loadSpatialAudit() {
    // Execute the exact candidate module and resolve its core dependencies
    // locally. Only its archive reader and relative historical run root
    // live in the primary project, so the test supplies that context.
    const file=path.join(candidate,'framework/evidence/spatial3744.cjs');
    const localRequire=createRequire(file);
    const report=readArchiveReport();
    const module={exports:{}};
    const compile=compileFunction(fs.readFileSync(file,'utf8'),
        ['require','module','exports','__filename','__dirname'],{filename:file});
    compile(name=>name==='../../tools/qa3744/read-run.cjs'?report:localRequire(name),
        module,module.exports,file,path.join(project,'framework/evidence'));
    return module.exports;
}

module.exports={historicalFile,archivedRun,readArchiveReport,loadSpatialAudit};

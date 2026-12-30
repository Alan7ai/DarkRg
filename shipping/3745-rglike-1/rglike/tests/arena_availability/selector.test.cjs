'use strict';
// Inspect the actual packaged readback. All damage simulations use fresh, in-memory buffers.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {verifyModeSelector}=require('../../launch/proof.cjs');
const directory=path.resolve(__dirname,'../../../research/lower-floor-3744/Saved/Package3744/runtime/readback');
const chunks=Object.entries(JSON.parse(fs.readFileSync(path.join(directory,'manifest.json'),'utf8')).chunk_paths);
const read=id=>fs.readFileSync(path.join(directory,'chunks',id));
function find(name) {
    const rows=chunks.filter(([,file])=>file.endsWith('/'+name+'.uasset'));
    assert.equal(rows.length,1,name);
    return rows[0];
}
function modify(name,change) {
    const [key]=find(name),data=read(key);
    change(data);
    return ()=>verifyModeSelector(chunks,id=>id===key?data:read(id));
}

test('the selector, its embedded card, details and selected lobby button agree',()=>{
    assert.deepEqual(verifyModeSelector(chunks,read),{arenaWidgets:4,modeBackgrounds:2});
    for (const name of ['WB_DungeonSelectV2SlotArena','WB_DungeonSlot_TheArena','WB_DungeonSelectV2Arena','WB_BtnDungeonList']) {
        const title=Buffer.from('肉鸽Rogue-Like\0','utf16le');
        assert.throws(modify(name,b=>{
            const at=b.indexOf(title);
            assert(at>=13);
            assert.equal(b.lastIndexOf(title),at);
            assert.equal(b.readInt32LE(at-4),-13);
            assert.equal(b.readUInt32LE(at-13),2);
            assert.equal(b[at-9],255);
            assert.equal(b.readUInt32LE(at-8),1);
            b[at]^=1;
        }),/Missing Rogue-Like title/);
    }
});

test('a missing or duplicate brush, stale mip or mismatched portrait and banner cannot ship',()=>{
    for (const name of ['WorldMap_TheArena_BG','Icon_Dungeon_Arena']) {
        const row=find(name);
        assert.throws(()=>verifyModeSelector(chunks.filter(x=>x!==row),read),/Missing or duplicate/);
        assert.throws(()=>verifyModeSelector([...chunks,row],read),/Missing or duplicate/);
        assert.throws(modify(name,b=>{ b[b.length>>1]^=1; }),/Stale mode art/);
        assert.throws(modify(name,b=>{ b[b.indexOf('PF_B8G8R8A8\0',b.readUInt32LE(4))-16]^=1; }),/Unexpected width/);
    }
});

test('the vertical card fades into its native frame while the lobby banner stays opaque',()=>{
    for (const [name,width,height,card] of [['WorldMap_TheArena_BG',608,700,true],['Icon_Dungeon_Arena',604,232,false]]) {
        const bytes=read(find(name)[0]);
        const start=bytes.indexOf('PF_B8G8R8A8\0',bytes.readUInt32LE(4))+24;
        const alpha=(x,y)=>bytes[start+4*(y*width+x)+3];
        for(let x=0;x<width;x++) {
            assert.equal(alpha(x,0),card?0:255);
            assert.equal(alpha(x,height-1),card?0:255);
        }
        for(let y=0;y<height;y++) {
            assert.equal(alpha(0,y),card?0:255);
            assert.equal(alpha(width-1,y),card?0:255);
        }
        assert.equal(alpha(width/2,height/2),255);
        if (card) assert(alpha(4,height/2)>0 && alpha(4,height/2)<255);
    }
});

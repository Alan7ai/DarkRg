'use strict';
// A run-local rendezvous with the existing, validated High Roller button.
// No command bytes, identity, seed, item or file path are accepted from a peer.
// Only the server's authenticated selection can supply a role.
const net = require('node:net');
const fs = require('node:fs');
const path = require('node:path');
const {setTimeout: sleep} = require('node:timers/promises');
const assert = require('node:assert/strict');
function endpoint(nonce) {
    const n = BigInt(nonce);
    assert(n > 0n && n <= 0xffffffffffffffffn);
    return '\\\\.\\pipe\\DND-local-3745-' + n.toString(16).padStart(16,'0');
}
class LobbyStart {
    constructor(control,app,accountId) {
        this.control = control;
        this.app = app;
        this.accountId = accountId;
        this.pipe = endpoint(control.liveInput.nonce);
        this.peers = new Set();
        this.log = path.join(control.liveInput.directory,'start-events.jsonl');
    }
    note(event, fields={}) {
        try { fs.appendFileSync(this.log,JSON.stringify({at:new Date().toISOString(),event,...fields})+'\n'); }
        catch { /* A diagnostic failure must not roll back a committed entry. */ }
    }
    async listen() {
        assert.equal(process.platform,'win32');
        this.server = net.createServer(socket => {
            this.peers.add(socket);
            socket.once('close',()=>this.peers.delete(socket));
            socket.on('error',()=>socket.destroy());
            socket.on('data',()=>socket.destroy());
            socket.setTimeout(4500,()=>socket.destroy());
            this.dispatch(socket);
        });
        this.server.maxConnections=2;
        await new Promise((resolve,reject)=>{
            this.server.once('error',reject);
            this.server.listen(this.pipe,()=>{
                this.server.off('error',reject);
                this.server.on('error',e=>this.note('pipe-error',{code:e.code}));
                this.server.unref();
                resolve();
            });
        });
        this.note('lobby-ready');
    }
    async dispatch(socket) {
        const valid=()=>!socket.destroyed && !this.closed;
        let generation=0;
        const started=Date.now();
        try {
            const player=this.control.currentSelection(this.app);
            assert.equal(player.accountId,this.accountId,'Start account changed');
            // An immediate second click after returning can race the previous
            // receipt. Never prepare a new round until release has succeeded.
            while(this.control.liveInput.consumed()){
                if(!valid()||Date.now()-started>1700)throw Error('Previous round still settling');
                await sleep(25);
            }
            const published=await this.control.startSelected(player,this.app,
                ()=>valid() && Date.now()-started<=3900);
            generation=published.sourceGeneration;
            this.note('published',{generation,elapsed:Date.now()-started});
        } catch(e) {
            this.note('refused',{reason:e.message,elapsed:Date.now()-started});
        }
        if(valid()){
            const reply=Buffer.alloc(8);
            reply.writeBigUInt64LE(BigInt(generation));
            socket.end(reply);
        }
    }
    async close(){
        this.closed=true;
        for(const peer of this.peers)peer.destroy();
        if(this.server?.listening)await new Promise(resolve=>this.server.close(resolve));
        await this.control.preparing?.promise.catch(()=>{});
    }
}
module.exports={LobbyStart,endpoint};

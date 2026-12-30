'use strict';
// Private offline regression. Work only in a fresh copy of the post-exit backup.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname,'../..');
const backup = path.resolve(root,'../../research/evidence/3745-before-classes-dea65f03');
const {Store} = require('../../runtime/lower-floor-3744/backend/src/store/store.cjs');
const {Application} = require('../../runtime/lower-floor-3744/backend/src/app/application.cjs');
const {classAssets,merchantAssets} = require('../../runtime/lower-floor-3744/backend/src/server.cjs');
const {goldBalance} = require('../../runtime/lower-floor-3744/backend/src/store/local-gold.cjs');
const {record} = require('../../runtime/lower-floor-3744/backend/src/app/tutorial-live-input.cjs');
const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const schema=loadSchema(path.join(root,'research/evidence/descriptors'));
const index=path.join(root,'research/evidence/asset-index.tsv');
const assets={classAssets:classAssets(index),merchantAssets:merchantAssets(index)};
const run='InventoryRoundtrip-20261226-055200787';
const session=path.join(backup,'session',run);
const read=p=>fs.readFileSync(p,'utf8').replace(/^\uFEFF/,'');
const digest=p=>createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const offline=fs.mkdtempDisposableSync(path.join(root,'runtime/lower-floor-3744','Test3745Replay-'));
let store,app,channel;
try {
    const recorded=JSON.parse(read(path.join(backup,'before/db-digests.json')));
    for(const file of ['local.sqlite','local.sqlite-wal']){
        const from=path.join(backup,'player-data',file);
        assert.equal(digest(from),recorded[file]);
        fs.copyFileSync(from,path.join(offline.path,file),fs.constants.COPYFILE_EXCL);
    }
    function request(name,value={}){
        const full='C2S_'+name+'_REQ';
        const reply=app.dispatch(channel,app.commands[full],app.codec.encode('DC.Packet.S'+full,value));
        return {...reply,value:app.codec.decode(reply.message,reply.body)};
    }
    function login(){
        store?.close();
        store=new Store(path.join(offline.path,'local.sqlite'));
        app=new Application(schema,store,assets);
        channel=app.open();
        request('ACCOUNT_LOGIN');
        const list=request('ACCOUNT_CHARACTER_LIST');
        const note=list.notifications.find(x=>x.commandId===25);
        const jobs=app.codec.decode(note.message,note.body).characterClassList;
        assert.equal(jobs.length,10);
        assert(jobs.every(j=>j.isOwned===1));
    }
    login();
    const id=app.localAccount;
    const rogue=JSON.parse(read(path.join(session,'prepared.json')));
    assert.equal(rogue.accountId,id);
    const current=store.characterLoadout(id,rogue.characterId);
    assert.equal(current.character.gender,2);
    assert(rogue.classId.endsWith('_Rogue'));
    assert.equal(current.character.class_id,rogue.classId);
    assert.deepEqual(current.character.items,rogue.items);
    assert.deepEqual(current.state.equips,rogue.equips);
    const input=fs.readFileSync(path.join(session,'native-current-input.bin'));
    assert(record(rogue,input.readBigUInt64LE(8),Number(input.readBigUInt64LE(24))).equals(input));
    const events=read(path.join(backup,'session/FirewallStartup-20261226-135259/backend-events.jsonl')).trim().split(/\r?\n/).map(x=>JSON.parse(x));
    const failed=events.find(e=>e.event==='collector_sale_result' && !e.accepted && e.count===3 &&
        e.sample.map(s=>s.stock).join(',')==='1759,1268,4684');
    assert(failed && failed.detail==='unpriced_or_filled');
    // Original logs contain stock references only. Match unique items by the
    // stock table, never infer any missing row in a larger sale.
    const {relatedStockQuote}=require('../../runtime/lower-floor-3744/backend/src/store/collector-related-stock.cjs');
    const quotes=failed.sample.map(x=>relatedStockQuote(x.tradeId,x.stock));
    const all=store.listCharacters(id);
    const targets=all.filter(c=>quotes.every(([itemId])=>c.items.filter(i=>
        i.payload.inventoryId===2 && i.payload.itemId.replace(/^ItemData:/,'DesignDataItem:')===itemId).length===1));
    assert.equal(targets.length,1);
    const who=targets[0].id;
    const sale={merchantId:failed.merchant,sellBackInfos:failed.sample.map(({tradeId,stock},i)=>({
        tradeId,stockUniqueId:stock,itemUniqueId:targets[0].items.find(x=>x.payload.inventoryId===2 &&
            x.payload.itemId.replace(/^ItemData:/,'DesignDataItem:')===quotes[i][0]).id
    }))};
    const character=()=>store.getCharacter(id,who);
    function balance(){
        const c=character();
        c.items.push(...store.storageItems(id,who));
        c.stashPageIds=store.stashPageIds(id,who);
        return goldBalance(c);
    }
    assert.equal(request('LOBBY_ENTER',{characterId:who}).value.result,app.generic.SUCCESS);
    const before=balance();
    const revision=character().revision;
    const sold=request('MERCHANT_STOCK_SELL_BACK',sale);
    assert.equal(sold.value.result,app.generic.SUCCESS);
    assert.equal(sold.commandId,1360);
    assert.deepEqual(sold.postNotifications.map(x=>x.commandId),[44]);
    assert.equal(sold.operation.amount,340);
    assert.equal(balance()-before,340);
    assert.equal(character().revision,revision+1);
    assert.equal(sold.value.merchantResult.deleteUniqueIds.length,3);
    login();
    assert.equal(request('LOBBY_ENTER',{characterId:who}).value.result,app.generic.SUCCESS);
    assert.notEqual(request('MERCHANT_STOCK_SELL_BACK',sale).value.result,app.generic.SUCCESS);
    assert.equal(balance()-before,340);
    assert.equal(character().revision,revision+1);
    assert.deepEqual(store.characterLoadout(id,rogue.characterId),current);
    assert.equal(store.db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');
    console.log(JSON.stringify({run,temporaryDatabase:true,gameLaunched:false,classes:10,rogueInputUnchanged:true,
        rogueItems:rogue.items.length,selectedByUniqueStock:true,previousFailedRows:failed.count,
        prices:quotes.map(q=>q[1]),credited:balance()-before,refreshes:1,replayRejected:true,
        persisted:true,storageIntegrity:true},null,2));
} finally {
    try { store?.close(); } finally { offline.remove(); }
}

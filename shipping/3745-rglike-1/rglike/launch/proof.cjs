'use strict';
// Assertions over the actual branch build. Keep ordinary 3745 checks intact.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {format}=require('../core/plan.cjs');
const {branch}=require('./scope.cjs');
const gearSources=['stage_native.py','carry_overlay.py','CarryLimit3745.hpp','CarryScope3745.hpp','native_compile_check.cpp','GearMailbox.hpp','LocalBackpack3745.hpp',
    'LocalSaveBridge3745.hpp','NativeBackpack.hpp','RewardGrant.hpp','SaveEvents.hpp',
    'StageGrade3745.hpp','StageSave3745.hpp','ShopInventory3745.hpp','MarketOrder3745.hpp','BoothPolicy3745.hpp','MarketSale3745.hpp','RglShopSession3745.hpp'];
const adapters=new Map([['arena_entry.py','arena'],['native_adapter.py','ruins'],
    ['grade-policy.cjs','ruins'],['nightmare.json','ruins'],
    ...gearSources.map(name=>[name,'ue_gear'])]);
const modules=['world-map','highroller-grade','highroller-loot','actor-catalog','highroller-entry',
    'class-preparations','hoard-startup','rgl-gear'];
const promptActions=['Exit','Cancel','Compact'].map(suffix=>'IA_DNDRglPrompt'+suffix);
const promptContext='IMC_DNDRglPromptExit';
const obsoletePromptAssets=[
    ...['One','Two','Three','RefreshOne','RefreshTwo','RefreshThree'].map(suffix=>'IA_DNDRglPrompt'+suffix),
    'IMC_DNDRglPromptOptions','IMC_DNDRglPromptRefresh'
];
function adapter(name) {
    return adapters.has(name)?'rglike/'+adapters.get(name)+'/'+name:null;
}
function verifyNative(receipt,native) {
    assert.equal(native.branch,branch);
    assert.equal(receipt.rglGradeCatalog,require('../ruins/grade-policy.cjs').roguelikeGrades().catalogHash);
    assert.equal(native.alternateLayout,'DLRGL001');
    assert.deepEqual(native.modules,[...modules,'courier']);
    assert.deepEqual(receipt.modules.map(row=>row.module),modules,'Missing gameplay module');
    assert.deepEqual(receipt.modules.map(row=>row.patches.length),[12,3,2,3,1,2,2,2]);
    assert.equal(receipt.modules.flatMap(row=>row.patches).length,27);
    for (const file of adapters.keys()) {
        assert(/^[0-9a-f]{64}$/.test(receipt.buildSources[file]),'Missing gameplay adapter '+file);
    }
    assert.equal(receipt.modules.at(-1).patches[0].symbol,'DndFixedRglRequestSave3745');
    assert.equal(receipt.modules.at(-1).patches[1].symbol,'DndFixedRglCarry3745');
}
function contains(bytes,s) {
    return [Buffer.from(s),Buffer.from(s,'utf16le')].some(pattern=>bytes.includes(pattern));
}
function needs(bytes,role,values) {
    for (const name of values) assert(contains(bytes,name),role+' lost '+name);
}
// Native function names need not appear in a cooked package's name map.
// Check its UE import table against the project's global.utoc script IDs,
// using the same FZenPackageSummary offsets as verify_script_imports.
function needsScriptImports(bytes,role,expected) {
    const begin=bytes.readUInt32LE(7*4), end=bytes.readUInt32LE(8*4);
    assert(begin>=60 && begin<end && end<=bytes.length && (end-begin)%8===0,
        role+' has an invalid import table');
    const imports=new Set();
    for (let offset=begin;offset<end;offset+=8) imports.add(bytes.readBigUInt64LE(offset));
    for (const [name,id] of Object.entries(expected)) assert(imports.has(id),role+' lost '+name);
}
// Validate the shop against the same local price tables used by the Collector.
// Compare actual cooked fields, including both counts on the two sides of a trade.
function verifyStock(chunks,read) {
    const catalog=require('../shop/catalog.cjs').createShopCatalog();
    const prefix='../../../DungeonCrawler/Content/DNDLocal/Roguelike/Stock/DA_Rgl';
    const entries=chunks.filter(([,file])=>file.includes('/DNDLocal/Roguelike/Stock/'));
    const byName=new Map(entries.map(([id,file])=>[file,id]));
    const seen=new Set();
    const sales=catalog.sellOffers(),supplies=catalog.buyOffers();
    assert.equal(supplies.length,33,'Incomplete station supply list');
    assert.deepEqual(supplies.slice(-5).map(({rawItemId,price,itemCount})=>[rawItemId,price,itemCount]),
        ['Divine','Chaos','Exalt','Annul','Fracture'].map(kind=>['Id_Item_Affix'+kind+'Stone',50,1]));
    assert.equal(entries.length,supplies.length+sales.length,'Unexpected campaign stock count');
    assert.equal(byName.size,entries.length,'Duplicate stock path');
    for(const [side,offers] of [['Trade',sales],['Supply',supplies]]) {
        for(const {rawItemId,price,inputCount,itemCount} of offers) {
            const name=prefix+side+'_'+rawItemId.slice('Id_Item_'.length)+'.uasset';
            const id=byName.get(name);
            assert(id && !seen.has(id),'Missing or duplicate offer '+name);
            seen.add(id);
            const bytes=read(id),offset=bytes.readUInt32LE(4);
            assert.equal(bytes.length,offset+80,'Invalid offer length '+name);
            assert.equal(bytes.readInt32LE(offset+36),side==='Trade'?price:itemCount,'Incorrect payout '+name);
            assert.equal(bytes.readInt32LE(offset+40),1000,'Non-guaranteed trade '+name);
            assert.equal(bytes.readInt32LE(offset+68),side==='Trade'?inputCount:price,'Incorrect cost '+name);
        }
    }
    return {shopSales:sales.length,shopSupplies:supplies.length};
}
function verifyModeSelector(chunks,read) {
    // The local mode uses the native Arena entry. Both the schedule section
    // and the separate countdown binding must come from the reviewed cook.
    const lobbyWidgets = [
        ['WB_DungeonSelectV2Arena','6ed3834d07e786f500000001','ba2f976b1f2f74f11fb681694049ef5f279de1bb41f0dae5060afd81f8a40618'],
        ['WB_DungeonSelectV2SlotArena','32fca572211f528600000001','3ab213d593b1f6ec369b0a67cb92ad1ba5c877fe3f8d2f46339292235fcedb23'],
        ['WB_DungeonSlot_TheArena','08ec37857f9b5cdf00000001','de4da208120ec08eff16bfc5515e1e4d4a16d052ad3a41e7c5aacaff3a8c78ab'],
        ['WB_BtnDungeonList','9272aafd8be898eb00000001','351a80b597978cb4221bf8aaf610e5520732a488dd35d90488cb54c5ab5cba2a'],
    ];
    const title=Buffer.from('肉鸽Rogue-Like\0','utf16le');
    for (const [name,id,hash] of lobbyWidgets) {
        const file='../../../DungeonCrawler/Content/DungeonCrawler/UI/Widgets/Meta/Lobby/Play/'+name+'.uasset';
        assert.deepEqual(chunks.filter(([key,path])=>key===id||path===file),[[id,file]],'Missing or duplicate '+name);
        const bytes=read(id);
        assert(bytes.includes(title),'Missing Rogue-Like title on '+name);
        assert.equal(createHash('sha256').update(bytes).digest('hex'),hash,'Stale Arena widget '+name);
    }
    // The texture source GUID may change on a new import. Pin the full inline
    // BGRA mip, including coverage on all four edges of the portrait.
    const backgrounds=[
        ['Worldmap/WorldMap_TheArena_BG','d96fc8110756239000000001',608,700,'25191f51d9153a4678bfdf159b57cc11226d77e265a6e6daa59c305535ce5451'],
        ['IconDungeon/Icon_Dungeon_Arena','e82b74cf950aeb1c00000001',604,232,'a14b44f0281a215ab4f6f9e23f529971c51bf4444cba1c30c66c32f02c7451ee'],
    ];
    for(const [name,id,w,h,hash] of backgrounds) {
        const file='../../../DungeonCrawler/Content/DungeonCrawler/UI/Resources/'+name+'.uasset';
        assert.deepEqual(chunks.filter(([key,path])=>key===id||path===file),[[id,file]],'Missing or duplicate '+name);
        const bytes=read(id),start=bytes.readUInt32LE(4),format=bytes.indexOf('PF_B8G8R8A8\0',start);
        assert.equal(format,start+99,'Unexpected UI texture format '+name);
        assert.equal(bytes.readUInt32LE(format-16),w,'Unexpected width '+name);
        assert.equal(bytes.readUInt32LE(format-12),h,'Unexpected height '+name);
        const first=format+24,end=first+w*h*4;
        assert.equal(end+28,bytes.length,'Incomplete UI texture '+name);
        assert.equal(createHash('sha256').update(bytes.subarray(first,end)).digest('hex'),hash,'Stale mode art '+name);
    }
    return {arenaWidgets:lobbyWidgets.length,modeBackgrounds:backgrounds.length};
}
function verifyCooked({chunks,read,range,ordinaryManager}) {
    const selector=verifyModeSelector(chunks,read);
    const specials=require('../ruins/nightmare.json').floors;
    const ids=new Set(['ruins','crypt','inferno'].flatMap(floor=>specials[floor]));
    const base='../../../DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/';
    const spawners=chunks.filter(([,name])=>name.startsWith(base));
    assert.deepEqual(spawners.map(([,name])=>name).sort(),[...ids].map(id=>base+id+'.uasset').sort());
    for(const [key,name] of spawners){
        const data=read(key),id=name.slice(base.length,-7);
        assert(data.includes(Buffer.from(id)), 'Wrong spawner '+id);
        for(const [n,floor] of ['ruins','crypt','inferno'].entries()){
            const marker=Buffer.alloc(8);
            marker.writeInt32LE(1,0);
            marker.writeInt32LE(7321+n,4);
            assert.equal(data.includes(marker),specials[floor].includes(id),'Wrong T3 grade '+id+' '+floor);
        }
    }
    selector.nightmareSpawners=spawners.length;
    const inputPackages=chunks.flatMap(([,name])=>{
        const match=name.match(/\/DNDLocal\/LowerFloor\/((?:IA|IMC)_DNDRglPrompt[^/]*)\.uasset$/);
        return match?[match[1]]:[];
    });
    assert.deepEqual(inputPackages.sort(),[...promptActions,promptContext].sort(),'Unexpected prompt input assets');
    let assets=0;
    function one(asset, folder='LowerFloor') {
        const paths=chunks.filter(([id,name])=>/^[a-f0-9]+$/i.test(id) &&
            name.endsWith('/DNDLocal/'+folder+'/'+asset+'.uasset'));
        assert.equal(paths.length,1,'Expected one cooked '+asset);
        assets++;
        return read(paths[0][0]);
    }
    const manager=one('BP_DNDRglRun3745');
    for(const [mode,bytes] of [['ordinary',ordinaryManager],['roguelike',manager]]){
        needs(bytes,mode+' Whirlwind cooldown',['LabWhirlwindCooldown3745','LabSpinHandle3745',
            'LabSpinOwner3745','State.Character.Skill.Cooldown.Whirlwind','Type.Effect.Cooldown',
            'Data.SetByCaller.Duration','GE_Dur_TagOnly','cooldown-data-applied','cooldown-tag-cleared']);
    }
    require('../../framework/verify-shared.cjs').verifyCooked(manager,range,'roguelike');
    const widget=one('WBP_DNDRglikeChoices');
    const roomMap=one('WBP_DNDRglRoomMap');
    const market=one('WBP_DNDRglMarket');
    needs(market,'rest-stop merchant tabs',['BuyTab','SellTab','SellConfirm','ClearList','Remove60',
        'SaleGrid','SaleTile59','RglMarketPaintTile','RglMarketTiles','RglMarketDropCell',
        'RglMarketRender','RglMarketOrigin','RglMarketTotal','OnDrop']);
    needs(one('WBP_DNDRglTier3745'),'Roguelike difficulty selector',['Choose1','Choose2','Choose3',
        'Selected1','Selected2','Selected3','DNDRglTier3745','RGLTIER1','SaveGameToSlot','LoadGameFromSlot']);
    needs(one('WBP_DNDRglTierHost3745'),'difficulty host',['TierInstance','WBP_DNDRglTier3745']);
    const input=one('BP_DNDRglPromptInput');
    const hold=one('BP_DNDRglHold3745');
    const leave=one(promptContext);
    for (const art of ['WarRoom','RelicCard','Astrolabe','HeraldPlate','TraitAtlas']) {
        const asset='T_DNDRgl'+art;
        assert(one(asset,'Roguelike').length>256,'Empty campaign artwork '+art);
    }
    const dev=one('WBP_DNDRglDevTools3745');
    const fatal=one('GE_DNDRglFinish3745');
    const listener=one('BP_DNDRglHitWatch3745');
    needs(fatal,'instant health modifier',['RglFatalDelta','Health']);
    needsScriptImports(fatal,'game health attribute',{DCAttributeSet:7477667306553171852n});
    const ownerRefs=Array.from({length:(fatal.readUInt32LE(32)-fatal.readUInt32LE(28))/8},
        (_,i)=>fatal.readBigUInt64LE(fatal.readUInt32LE(28)+8*i));
    assert(!ownerRefs.includes(7985345887037240795n),'Editor health class present in runtime modifier');
    needs(listener,'player hit listener',['RglBindFatal3745','RglReleaseFatal3745','RglFatalDelta','DCAttributeSet.Health']);
    needsScriptImports(listener,'authenticated damage event',{GetModifiedAttributeMagnitude:5919144055441855428n});
    needs(manager,'combat-only hit watchers',['RglSyncFatal3745','RglClearFatal3745','RglFatalEligible3745']);
    needs(one('IMC_DNDRglDevF23745'),'admin context',['IA_DNDRglDevF23745','F2']);
    needs(one('IA_DNDRglDevF23745'),'admin action',['IA_DNDRglDevF23745']);
    needs(dev,'campaign administrator',['FatalAvailable','Fatal']);
    needs(manager,'admin lifetime',['CaptureRglDevF23745','ResetRglDevFatal3745','SuppressRglDevKeys3745',
        'ResumeRglDevKeys3745','WBP_DNDRglDevTools3745','RglDevFatal3745']);
    needs(manager,'roguelike run',[format.mode,format.magic,format.name,'RglReadDeck3745','RglCaptureInitialRoom',
        'RglDispatch3745','RglChoose3745','RglRequestRoom','RglTickRoom','RglRoomRetire','PollRGLCombat',
        'RglInspectReadyRoom','RglRoomStillLive','RglArmBossLoot','RglPollBossLoot','RglCheckBossRewardDoor',
        'RglWatchBossHoard','RglResolveThumb3745','RglPaintRooms3745','RglSummary3745',
        'RglCombatRequired','RglPrepareRoomSafety','ApplyRglTrait3745','RglRequestGear3745','RglStopGear3745',
        'RglPreviewTrait3745','RglRoomTryKnownStart','RglRoomUsedStartBackup','start-backup',
        'AuditRglTraits3745','ReadRglExitAcceptance3745','RglExitBoundCompletion3745',
        'DNDRglExitAck3745','DND3745.RglExit.Accept.1','no-pawn-floor',
        'ResolveRglExitTimeout3745','exit-unconfirmed','RglReadGearReceipt3745','RglComposeGearRequest3745',
        'RglCombatKilledSlots','RglCombatReturnTarget','RglCombatReturnNeeded','enemy-return:',
        'RequestRglExit3745','RglStop3745','DNDRglResult3745_','DNDRglHistory3745_','WBP_DNDRglikeChoices']);
    const catalog=require('../rooms/rooms.json');
    const visuals=require('../rooms/preview/room-previews.json').rooms;
    const previews=Object.values(catalog.floors).flatMap(floor=>[...floor.normal,...floor.boss]).map(room=>{
        const image=visuals[room.id].thumbnail;
        assert.equal(image.class,'Texture2D');
        assert.equal(image.packagePath,room.mapImage);
        return image.objectPath;
    });
    needs(manager,'native room previews',previews);
    needs(manager,'spawn-time shield registration',['CheckSpawnGuardShield3745','RglRegisterGuardShield3745',
        'RglRetrySpawnGuardShields3745','RglRefreshGuardShields3745','SpawnGuardShieldReady3745','shield_l']);
    needs(manager,'single-room mechanisms',['RglRestoreNativeRoomLinks','RglCheckNativeRoomLinks',
        'RglPollNativeRoomLinks','RglRepairNativeSequenceBindings','RglStartFinalVaultScene',
        'RglVaultGateMesh','RglVaultGateBody','SK_DoubleStone','State.Interactable.Activated',
        'State.Interactable.Deactivated','Ability.Props.Open','Ability.Props.Close']);
    needs(manager,'loading handoff',['RglArrivalSeen3745','RglInspectReadyRoom']);
    needs(manager,'individual item refresh and map traits',['RglInputStartCompact','RglRefresh3745',
        'RglInputConsumeRefresh','RglRefreshed13745','RglRefreshed23745','RglRefreshed33745',
        'map-trait:','boss-room','reroll:1','reroll:2','reroll:3','RglRefreshBudget3745',
        'RglRefreshUsed13745','RglRefreshUsed23745','RglRefreshUsed33745','RglChoiceStage3745',
        'RglVisitRest3745','RglFinishRest3745','RglOpenSmuggler3745','RglCloseSmuggler3745',
        'RglShowLodge3745','RglHideLodge3745','rest-finished','victory-loot','RglAwaitLoot3745',
        'FilterInfernoGroups3745','ChooseInfernoGroup3745']);
    const maps=Object.values(visuals).map(image=>image.thumbnail.objectPath);
    assert.equal(new Set(maps).size,40);
    needs(manager,'native room maps',[...maps,'WBP_DNDRglRoomMap','RglMapPulse3745','RglMapSuspend3745']);
    needs(roomMap,'single-room widget',['ConfigureRglRoomMap','SetCryptMapLocation','SetCryptMapHeading','AtlasReady']);
    needs(manager,'objective seal',['SealRGLCombat','RglCombatSealed','RglCombatFault','RglInputConfirmShown']);
    needs(manager,'local ability handoff',['RglHealthSource3745','RglReviewHealth3745','health-rebound',
        'EnsureRglTraitOwner3745','RestoreRglTraitClaims3745','RglCombatPendingSlots']);
    needs(manager,'stage difficulty',['RglSyncBand3745','RglBandChecked3745','RglBindBand3745','DND3745.RglFloor.Request.1',
        'DND3745.RglFloor.Receipt.1','DNDRglFloorReq3745_','DNDRglFloorAck3745_']);
    const traits=require('../traits/barbarian.json').traits;
    for(const {id,effect} of traits)needs(manager,'trait recipe',[id,effect.classPath]);
    assert(!contains(ordinaryManager,format.mode),'Alternate gate leaked into the ordinary manager');
    needs(range,'mode gate',[format.mode,format.magic,format.name,'BP_DNDRglRun3745','BP_DNDTransit3723']);
    needs(widget,'choices widget',['ShowChoices','ShowProgress','ShowExtractConfirmation','SetChoicesCompact',
        'HideChoices','Title1','Title2','Title3','ObjectiveText','ShowRoomPreviews','ShowVictory',
        'SetHoldCurtain','HoldCurtain','RoomPreview1','RoomPreview2','RoomPreview3','SetRerolls',
        'RewardBase1','RewardBase2','RewardBase3','RewardAffixes1','RewardAffixes2','RewardAffixes3',
        'GearIcon1','GearIcon2','GearIcon3','ShowGearArt','ResolveGearArt','RerollCount1','RerollCount2','RerollCount3',
        'BoonArt1','BoonArt2','BoonArt3','BoonTile1','BoonTile2','BoonTile3','ShowBoonArt','T_DNDRglTraitAtlas',
        'RerollReady1','RerollReady2','RerollReady3','RerollUsed1','RerollUsed2','RerollUsed3']);
    assert(!contains(widget,'BuildSummaryText') && !contains(widget,'ShowBuildSummary'),'Obsolete build labels');
    needs(widget,'opaque room cover and shared progress bar',['WarRoomMatte','T_DNDRglWarRoom',
        'ProgressPanel','ProgressBanner','CompactPanel','VictoryPanel','T_DNDRglHeraldPlate']);
    for(const retired of ['WarRoomCrop','CompactBanner','ClearPlate']) {
        assert(!contains(widget,retired),'Retired layout still cooked: '+retired);
    }
    const artPaths=new Set(Object.values(require('../ue_ui/gear_icons.json')).map(r=>r.path));
    needs(widget,'native campaign equipment icons',[...artPaths]);
    needs(widget,'mouse buttons',['OnClicked','RglPanelCommand','RglPanelPage','RglQueuePanelCommand',
        'OnPreviewKeyDown','InputEvent_IsRepeat','ModalBackdrop',
        'Pick1','Pick2','Pick3','PreviewPick1','PreviewPick2','PreviewPick3','Roll1','Roll2','Roll3',
        'FoldButton','ExtractButton','AcceptButton','BackButton']);
    needs(input,'prompt listener',['RglProcessCommand','RglChoice','RglArmed','RglCompact',
        'RglCardsShown','RglAuthorizeCards']);
    needs(manager,'visible reward cards',['RglInputCardsShown','RglPanelCommand','RglPanelPage','RglModalOpen']);
    needs(manager,'modal input owner',['RglPointerSync','RglPointerRelease','RglReadPanelCommand',
        'RglPointerController','RglPointerPriorCursor','bShowMouseCursor']);
    needsScriptImports(manager,'modal input owner',{
        SetInputMode_UIOnlyEx:5227809916760613016n, SetInputMode_GameOnly:6538746631832578509n,
        SetUserFocus:5630484563022340456n, HasUserFocus:8445887900780095358n, IsInViewport:5150817157619737463n
    });
    needsScriptImports(widget,'modal keyboard handler',{
        InputEvent_IsRepeat:6259772313675176239n, GetKey:6300870838332205310n,
        Handled:8965031635977328742n, Unhandled:8043787150807408934n
    });
    needs(hold,'waiting floor',['HoldFloor','HoldWest','HoldEast','HoldSouth','HoldNorth']);
    needs(leave,'exit mappings',['F2','BackSpace','F1']);
    assert(!contains(leave,'F11'),'Compact must not use the viewport fullscreen shortcut');
    for (const name of promptActions) {
        needs(one(name),name,[name]);
        needs(leave,'exit binding',[name]);
        needs(input,'prompt listener binding',[name]);
    }
    for (const obsolete of obsoletePromptAssets) {
        assert(![manager,widget,input,leave].some(bytes=>contains(bytes,obsolete)),
            'Obsolete prompt input reference '+obsolete);
    }
    needs(manager,'merchant rest',['RglBindShelf3745','RglRestoreShelf3745',
        'RglMarketSend3745','RglSyncMarket3745','RglDetachMarket3745','WBP_DNDRglMarket',
        'RglMarketHandle3745','RglSaleUids3745','RglSaleTiles3745','RglMarketReply3745','DA_RglTrade_','Id_InGameMerchantSchedule_GoblinSmuggler_Crypts_N']);
    needs(manager,'station page',['RglOpenShopPage3745','RglCloseShopPage3745','RglBindBooth3745',
        'DND3745.RglBooth.Request.1','DNDRglBoothReq3745_','DNDRglBoothAck3745_','RglVisitConfirmedNpc3745']);
    needs(manager,'map trait icons',['ShowBoonArt']);
    needs(manager,'merchant observation',['RglObserveShop3745','RglResetShopObservation3745','DND3745.RglVisit.1',
        'DNDRglVisit3745_','WB_GoblinSmuggler_C','WB_GoblinSmugglerItem_C',
        'RglScanShopComponents3745','RglSampleShopAbility3745','Id_InGameMerchant_GoblinSmuggler_Crypts_N',
        'RglArmShopEvents3745','RglStopShopEvents3745','Event.Interact.Trigger.Primary','RglVisitMerchantHit3745']);
    return {version:format.version,assets,...verifyStock(chunks,read),dealtStages:format.stages,roomOptionsPerRegularStage:format.slots,bossRoomCount:1,
        previews:previews.length,roomMaps:maps.length,traits:traits.length,...selector};
}
function verifyRun(source,identity,seed,expected) {
    const {encodeRglLayout,verifyRglLayout}=require('../ruins/layout.cjs');
    const {readDeck,deckEvents,buildDeck}=require('../core/plan.cjs');
    const {encodeSlot,decodeSlot}=require('../../framework/layout/slot.cjs');
    const startup={roundMode:'rglike',...identity,seed:String(seed)};
    const initial=verifyRglLayout(encodeRglLayout(source,startup),source,startup);
    assert.equal(initial.readUInt32LE(48),1);
    const deck=readDeck(decodeSlot(encodeSlot(deckEvents(buildDeck({identity,seed:String(seed)})))));
    assert.equal(deck.stages.length,expected.dealtStages);
    const regular=deck.stages.filter(s=>s.kind==='normal');
    const options=regular.flatMap(s=>s.rooms.map(c=>c.id));
    assert.equal(new Set(options).size,12*expected.roomOptionsPerRegularStage);
    assert(regular.every(stage=>stage.rooms.length===expected.roomOptionsPerRegularStage));
    assert(expected.previews>=options.length);
    const bosses=deck.stages.filter(s=>s.kind!=='normal').map(s=>s.index);
    assert.deepEqual(bosses,[5,10,15]);
    const floors=require('../rooms/rooms.json').floors;
    for(const no of [5,10]){
        const row=deck.stages[no-1], floor=floors[row.floor];
        assert.equal(row.kind,'choice');
        assert.equal(row.rooms.length,3);
        assert(row.rooms.slice(0,2).every(room=>floor.normal.some(({id})=>id===room.id)));
        assert(floor.boss.some(({id})=>id===row.rooms[2].id));
    }
    assert.equal(deck.stages.at(-1).kind,'boss');
    assert.equal(deck.stages.at(-1).rooms.length,expected.bossRoomCount);
    assert.equal(deck.stages.at(-1).rooms[0].boon,'');
    const {getTrait}=require('../traits/catalog.cjs');
    const decisions=deck.stages.slice(0,-1);
    for(const stage of decisions)assert.equal(new Set(stage.rooms.map(r=>getTrait(r.boon).buildId)).size,3);
    assert.equal(deck.stages.at(-1).rewards.length,0);
    assert.equal(deck.stages.at(-1).rerolls.length,0);
    const icons=require('../ue_ui/gear_icons.json');
    let verifiedRefreshCombinations=0;
    for(const stage of decisions){
        const cards=[...stage.rewards,...stage.rerolls];
        assert.equal(cards.length,18);
        assert(cards.every(card=>card.kind==='gear' && icons[card.id]));
        assert.equal(new Set(cards.map(card=>icons[card.id].family)).size,18);
        if(stage.index===14)assert(cards.every(card=>icons[card.id].rarity==='Unique'));
        const banks=stage.index<5 ? 2 : stage.index<10 ? 4 : 6;
        for(let n=0;n<banks**3;n++){
            const drawn=[0,1,2].map(i=>cards[i+3*(Math.floor(n/banks**i)%banks)].id);
            assert.equal(new Set(drawn).size,3);
            verifiedRefreshCombinations++;
        }
    }
    return {layout:initial.toString('ascii',0,8),openingBlocks:1,regular:regular.length,
        roomChoices:decisions.length*3,bosses,optionalBosses:[5,10],restStops:[3,6,9,12],
        rewardStages:decisions.length,mapTraitPicks:decisions.length,replacementsPerSlot:5,verifiedRefreshCombinations};
}
module.exports={adapter,verifyNative,verifyCooked,verifyRun,verifyModeSelector};

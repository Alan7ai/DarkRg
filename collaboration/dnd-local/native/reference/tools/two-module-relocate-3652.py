"""Relocate only the known freestanding COFF core; no PE mutation or execution."""
from pathlib import Path
import hashlib,json,struct,sys
root=Path(__file__).resolve().parents[1]
single='--single-module' in sys.argv
role='--selected-role' in sys.argv
monster='--monster-module' in sys.argv
tutorial_init='--tutorial-native-init' in sys.argv
tutorial_version=int(sys.argv[sys.argv.index('--tutorial-version')+1]) if '--tutorial-version' in sys.argv else 3044
assert not tutorial_init or tutorial_version in (3044,3046,3048,3053,3065,3084,3086,3112,3113,3120,3125,3128,3183,3187,3194,3211,3220,3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652)
tutorial_snapshot='--tutorial-inventory-snapshot' in sys.argv or tutorial_init
tutorial='--tutorial-account-input' in sys.argv or tutorial_snapshot
assert not tutorial or not (single or role or monster), 'Tutorial input is a separate bounded core'
combat='--combat-observation' in sys.argv
assert not combat or monster, 'Combat observation is a bounded monster-module extension'
assert not monster or not (single or role), 'Monster module has its own explicit identity'
monster_version=int(sys.argv[sys.argv.index('--monster-version')+1]) if monster else 0
monster_object=sys.argv[sys.argv.index('--monster-object')+1] if monster else None
role_loadout='--role-loadout-input' in sys.argv
role_prelogin='--role-prelogin-input' in sys.argv
role_trace='--role-loadout-trace' in sys.argv
role_consumer='--role-ability-consumer' in sys.argv
role_v2_pawn='--role-v2-at-pawn-input' in sys.argv
role_v2_slot='--role-v2-explicit-slot' in sys.argv
role_class_input='--role-class-input' in sys.argv
role_class_link='--role-class-link-input' in sys.argv
role_class_init='--role-class-init-input' in sys.argv
role_user_class='--role-user-class-input' in sys.argv
role_ps_class='--role-ps-class-copy-input' in sys.argv
role_mesh_animation='--role-native-mesh-animation-input' in sys.argv
role_skill_notify='--role-skill-notify-trace' in sys.argv
assert not role_skill_notify or (role_mesh_animation and role_v2_pawn)
assert not role_mesh_animation or (role_ps_class and role_v2_pawn)
assert not role_ps_class or role_user_class
assert not role_user_class or (role_class_init and '--role-user-input' in sys.argv)
assert not role_class_init or role_class_link
assert not role_class_link or (role_class_input and role_v2_pawn and role_v2_slot)
assert not role_class_input or role_loadout
assert not role_v2_slot or role_v2_pawn
role_v2='--role-v2-items-input' in sys.argv
assert not role_v2_pawn or role_v2
assert not role_v2 or role_consumer
role_early='--role-early-user-input' in sys.argv
assert not role_early or role_consumer
assert not role_consumer or role_trace
assert not role_trace or (role_prelogin and role_loadout)
assert not role_prelogin or (role_loadout and '--role-user-input' in sys.argv and '--role-fault-log' in sys.argv)
assert not role_loadout or role
role_fault='--role-fault-log' in sys.argv
assert not role_fault or role
role_user='--role-user-input' in sys.argv
assert not role_user or role_fault
assert not (role and single)
role_version=int(sys.argv[sys.argv.index('--role-package-version')+1]) if '--role-package-version' in sys.argv else 738
role_object=sys.argv[sys.argv.index('--role-object')+1] if '--role-object' in sys.argv else 'research/evidence/736-selected-role-lookup.obj'
obj=root/(monster_object if monster else role_object if role else 'research/evidence/597-single-module-wrapper.obj' if single else 'research/evidence/524-prepare-current-wrapper.obj')
if tutorial:obj=root/(f'runtime/tutorial-inventory-input-{tutorial_version}/core.obj' if tutorial_init else 'runtime/tutorial-inventory-input-3032/core.obj' if tutorial_snapshot else 'runtime/tutorial-inventory-input-2997/core.obj')
if monster:assert monster_version>=2396 and obj.resolve().is_relative_to(root)
data=obj.read_bytes();machine,count,_,symoff,nsyms,opt,_=struct.unpack_from('<HHIIIHH',data)
assert machine==0x8664 and opt==0
strings=symoff+18*nsyms
def symbol(index):
 o=symoff+18*index;raw=data[o:o+8]
 name=(data[strings+struct.unpack_from('<I',raw,4)[0]:].split(b'\0')[0] if raw[:4]==bytes(4) else raw.split(b'\0')[0]).decode()
 value,section,kind,storage,aux=struct.unpack_from('<IhHBB',data,o+8)
 return dict(name=name,value=value,section=section,kind=kind,storage=storage,aux=aux)
sections={}
for i in range(count):
 o=20+40*i;name=data[o:o+8].split(b'\0')[0].decode();size,raw,rel,_,nr=struct.unpack_from('<IIIIH',data,o+16)
 sections[name]=dict(index=i+1,bytes=bytearray(data[raw:raw+size]),rel=rel,nr=nr)
text=sections['.text'];xdata=sections['.xdata'];pdata=sections['.pdata']
assert xdata['nr']==0
rdata=sections['.rdata'];assert rdata['nr']==0
rdata_rva=0x10a574a0 if role else 0x15001400 if single else 0x10a57580
code_rva=0x15000000 if single else 0x10a55200
unwind_rva=0x10a575a0 if role else 0x15001500 if single else 0x10a57500  # package address only; placement must be checked against parent
if monster:code_rva,rdata_rva,unwind_rva=0x15000000,0x15003000,0x15004000
if tutorial:code_rva,rdata_rva,unwind_rva=0x15000000,(0x1500a000 if tutorial_version in (3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x15008000),(0x1500b000 if tutorial_version in (3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x15009000)
if tutorial_init and tutorial_version in (3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):unwind_rva=0x15011000 if tutorial_version in (3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x15010000
if tutorial_init and tutorial_version in (3613,3617,3621,3652):rdata_rva,unwind_rva=0x1500b000,0x15012000
if role_fault:unwind_rva=0x10a57b60 # 608-byte role ends here; inherited account observer starts57C00.
if role:
 parent_path=root/'runtime/patches/native-completion-input-v676/DungeonCrawler.host-native-completion-v676.exe'
 parent=parent_path.read_bytes()
 assert hashlib.sha256(parent).hexdigest()=='b7f23c8438c388be0146c48db6b10255e3e168cbeaec9da9b947c653d41fd96d'
 pe=struct.unpack_from('<I',parent,60)[0];optional=pe+24
 table=optional+struct.unpack_from('<H',parent,pe+20)[0]
 last=table+40*(struct.unpack_from('<H',parent,pe+6)[0]-1)
 last_rva,last_size=struct.unpack_from('<II',parent,last+12)
 old_exception_size=struct.unpack_from('<I',parent,optional+140)[0]
 # Separate RX code; preserve existing read-only metadata and non-executable RW.
 code_rva=(last_rva+last_size+old_exception_size+len(pdata['bytes'])+12+4095)&~4095
if role_loadout:
 assert code_rva==0x1451b000
 rdata_rva=code_rva+0x6000;unwind_rva=code_rva+0x7000
relocations=[]
for i in range(text['nr']):
 at,si,typ=struct.unpack_from('<IIH',data,text['rel']+10*i);s=symbol(si)
 assert typ==4 and s['section'] in (text['index'],rdata['index']),s
 addend=struct.unpack_from('<i',text['bytes'],at)[0]
 target_base=code_rva if s['section']==text['index'] else rdata_rva
 delta=target_base+s['value']+addend-(code_rva+at+4)
 struct.pack_into('<i',text['bytes'],at,delta)
 relocations.append(dict(offset=at,target=s['name'],targetOffset=s['value'],targetSection=s['section'],targetRva=target_base+s['value'],displacement=delta))
pbytes=pdata['bytes'];assert len(pbytes)%12==0
for i in range(pdata['nr']):
 at,si,typ=struct.unpack_from('<IIH',data,pdata['rel']+10*i);s=symbol(si);assert typ==3,s
 base=code_rva if s['section']==text['index'] else unwind_rva if s['section']==xdata['index'] else None
 assert base is not None
 value=struct.unpack_from('<I',pbytes,at)[0]+base+s['value'];struct.pack_into('<I',pbytes,at,value)
rows=[struct.unpack_from('<III',pbytes,i) for i in range(0,len(pbytes),12)]
for begin,end,unwind in rows:
 assert code_rva<=begin<end<=code_rva+len(text['bytes'])
 assert unwind_rva<=unwind<unwind_rva+len(xdata['bytes'])
for a,b in zip(rows,rows[1:]):assert a[1]<=b[0]
if role:
 assert len(text['bytes'])+16<=(0x6000 if role_loadout else 4096)
 assert rdata_rva+len(rdata['bytes'])<=(code_rva+0x7000 if role_loadout else 0x10a57500)
 assert unwind_rva+len(xdata['bytes'])+4<=(code_rva+0x8000 if role_loadout else 0x10a57c00 if role_fault else 0x10a57600)
else:
 assert code_rva+len(text['bytes'])<=rdata_rva and rdata_rva+len(rdata['bytes'])<=unwind_rva
entries=[];i=0
while i<nsyms:
 s=symbol(i)
 if s['section']==text['index'] and s['kind']==0x20:entries.append(dict(name=s['name'],rva=code_rva+s['value']))
 i+=1+s['aux']
entry=next(e['rva'] for e in entries if e['name']==('DndTutorialInventoryInput2997' if tutorial else 'DndMonsterBeginPlay2395' if monster else 'DndRolePreLogin1101' if role_prelogin else 'DndRoleLookup736' if role else 'DndPrepareSingleModule597' if single else 'DndPrepareCurrentInput524'))
if role_fault:assert next(e['rva'] for e in entries if e['name']=='DndRoleLookup736')==code_rva,'Fault callback base derivation requires verified lookup entry at CodeRva'
out=root/((f'runtime/tutorial-inventory-input-{tutorial_version}/relocated' if tutorial_init else 'runtime/tutorial-inventory-input-3032/relocated' if tutorial_snapshot else 'runtime/tutorial-inventory-input-2997/relocated') if tutorial else ('runtime/patches/monster-native-module-v'+str(monster_version)) if monster else ('runtime/patches/selected-role-wrapper-v'+str(role_version)) if role else 'runtime/patches/single-module-wrapper-v598' if single else 'runtime/patches/prepare-current-wrapper-v573')
if '--verify-existing-core' in sys.argv:
 assert (out/'core.bin').read_bytes()==text['bytes'] and (out/'rdata.bin').read_bytes()==rdata['bytes'] and (out/'unwind.bin').read_bytes()==xdata['bytes'], 'Recompiled core differs from reviewed relocation'
 prior=json.loads((out/'manifest.json').read_text())
 assert prior['RuntimeFunctions']==[list(row) for row in rows]
 print(json.dumps(dict(RelocatedCoreIdentical=True,ObjectSHA256=hashlib.sha256(data).hexdigest(),GameBinaryModified=False)))
 sys.exit(0)
assert not out.exists();out.mkdir()
(out/'rdata.bin').write_bytes(rdata['bytes']);(out/'core.bin').write_bytes(text['bytes']);(out/'unwind.bin').write_bytes(xdata['bytes'])
manifest=dict(version=(role_version if role else 598 if single else 573),State='relocatable_core_only_not_host_candidate',CoreSourceSHA256=hashlib.sha256((root/('runtime/SelectedRoleLookup736.cpp' if role else 'runtime/PrepareSingleModule597.cpp' if single else 'runtime/PrepareCurrentInput524.cpp')).read_bytes()).hexdigest(),ObjectSHA256=hashlib.sha256(data).hexdigest(),CodeRva=code_rva,EntryRva=entry,CodeBytes=len(text['bytes']),CodeSHA256=hashlib.sha256(text['bytes']).hexdigest(),UnwindRva=unwind_rva,UnwindBytes=len(xdata['bytes']),UnwindSHA256=hashlib.sha256(xdata['bytes']).hexdigest(),RdataRva=rdata_rva,RdataBytes=len(rdata['bytes']),RdataSHA256=hashlib.sha256(rdata['bytes']).hexdigest(),Relocations=relocations,RuntimeFunctions=rows,Functions=entries,UnresolvedSymbols=[],DefaultEnabled=False,ParentPlacementVerified=False,GameBinaryModified=False,GameLaunched=False)
if monster:
 assert len(text['bytes'])<=0x3000 and len(rdata['bytes'])<=0x1000 and len(xdata['bytes'])<=0x1000
 layout_symbol=None;i=0
 while i<nsyms:
  s=symbol(i)
  if s['name']=='DndMonsterTraceLayout2395':layout_symbol=s;break
  i+=1+s['aux']
 assert layout_symbol is not None
 assert layout_symbol['section']==rdata['index']
 layout=struct.unpack_from('<7Q',rdata['bytes'],layout_symbol['value'])
 assert layout[0]<=4096 and layout[2]+4*layout[1]==layout[0]
 paths=['runtime/MonsterBeginPlay2395.cpp','runtime/MonsterAbilityPreparation2362.hpp','runtime/MonsterNativeResources2366.hpp','runtime/MonsterNativeGrant2371.hpp','runtime/MonsterNativeEffects2384.hpp','runtime/MonsterInitialization2386.hpp','runtime/MonsterNativeClassification2558.hpp']
 if combat:
  paths.append('runtime/CombatDispatchObservation2610.hpp')
  def exported(name):return next(e['rva'] for e in entries if e['name']==name)
  manifest.update(CombatObservation=True,CombatActionEntryRva=exported('DndCombatAction2610'),CombatDamageEntryRva=exported('DndCombatDamage2610'),CombatTraceRva=0x15006a00,CombatTraceBytes=704,CombatRowBytes=80,CombatTraceCapacity=8,CombatActionCallRva=0x66a92d8,CombatActionCallRvas=[0x66a92d8,0x66a9660],CombatAdmissionRva=0x15006d00,CombatAdmissionBytes=48,CombatActionOriginalRva=0x66a4920,CombatDamageSlotRva=0xbd499d0+0x2a8,CombatDamageOriginalRva=0x65d1500)
  assert layout[0]<=0xa00 and 0xa00+manifest['CombatTraceBytes']<=4096
 else:assert not any(e['name'].startswith('DndCombat') for e in entries), 'Combat symbols require explicit observation packaging'
 manifest.update(version=monster_version,CoreSourceSHA256=hashlib.sha256((root/paths[0]).read_bytes()).hexdigest(),NativeMonsterModule=True,CallSiteRva=0x678da6d,OriginalTargetRva=0x64dcb20,TraceRva=0x15006000,TraceBytes=layout[0],TraceRowBytes=layout[1],TraceRowsOffset=layout[2],ReportOffset=layout[3],HealthBeforeOffset=layout[4],HealthAfterOffset=layout[5],ReportBytes=layout[6],TraceCapacity=4,SourceSHA256={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths},Scope='Confirmed ordinary Warrior or Axeman exact class/resource pair; same owned World; at most four actors',TargetPairs=[['BP_GoblinWarrior_Common_C','Id_Monster_GoblinWarrior_Common'],['BP_GoblinAxeman_Common_C','Id_Monster_GoblinAxeman_Common']])
if role_prelogin:manifest.update(SelectedPreLoginInput=True,OriginalEntryRva=0x30819d0,ControllerAccountOffset=0xaf8)
if role_trace:manifest.update(ActualLoadoutTrace=True,ActualAbilityConsumer=role_consumer,ActualLoadoutTraceRva=0x1452b400,ActualLoadoutTraceBytes=2624,ActualLoadoutCallSite=(0x6806242 if role_consumer else 0x66fdc84),ActualLoadoutOriginalTarget=(0x6a56f00 if role_consumer else 0x63e2db0),ActualLoadoutEntryRva=next(e['rva'] for e in entries if e['name']==('DndActualAbilitySource1148' if role_consumer else 'DndActualLoadoutSource1126')),ActualLoadoutSourceSHA256=hashlib.sha256((root/'runtime/ActualLoadoutSource1126.hpp').read_bytes()).hexdigest())
if role_early:manifest.update(EarlyUserInput=True,EarlyUserCallSite=0x6805fb0,EarlyUserOriginalTarget=0x6a58a50,EarlyUserEntryRva=next(e['rva'] for e in entries if e['name']=='DndActualUserLookup1249'))
if role_v2:manifest.update(V2ItemsInput=True,V2ItemsViaPawnConsumer=role_v2_pawn,V2ItemsCallSite=0x61d5a60,V2ItemsOriginalTarget=0x64aa020,V2ItemsEntryRva=next(e['rva'] for e in entries if e['name']=='DndV2Items1302'),V2ItemsTraceRva=0x1452be40,V2ItemsTraceBytes=448,V2ItemsSources={f:hashlib.sha256((root/('runtime/'+f)).read_bytes()).hexdigest() for f in ['SelectedV2Items1302.hpp','NativeItemDataV21300.hpp']})
if role_v2_slot:manifest.update(V2ExplicitSlot=True,V2SlotCallSite=0x64aa151,V2SlotOriginalTarget=0x66ea900,V2SlotEntryRva=next(e['rva'] for e in entries if e['name']=='DndV2Slot1423'))
if role_class_input:manifest.update(SelectedClassInput=True,ClassIdOffset=0xa8,ClassSource='research/evidence/248-native-creation-catalog.json',ClassSourceSHA256=hashlib.sha256((root/'research/evidence/248-native-creation-catalog.json').read_bytes()).hexdigest())
if role_class_link:manifest.update(ClassLinkInput=True,ClassLinkCallSite=0x6805f01,ClassLinkOriginalTarget=0x64671a0,ClassLinkEntryRva=next(e['rva'] for e in entries if e['name']=='DndSelectedClassLink1498'),ClassLinkTraceRva=0x1452bfa0,ClassLinkTraceBytes=96,ClassLinkSourceSHA256=hashlib.sha256((root/'runtime/SelectedClassLink1498.hpp').read_bytes()).hexdigest())
if role_fault:manifest.update(FaultLog=True,FaultStateRva=0x10a578d8,FaultStateBytes=40,FaultSourceSHA256=hashlib.sha256((root/'runtime/SelectedRoleFault807.hpp').read_bytes()).hexdigest(),FaultPath=None,ExceptionDisposition='EXCEPTION_CONTINUE_SEARCH',DebuggerAttached=False)
if role_user:
 manifest.update(SelectedUserInput=True,UserTraceRva=0x10a575a0,UserTraceBytes=96,UserSourceSHA256=hashlib.sha256((root/'runtime/SelectedRoleUser850.hpp').read_bytes()).hexdigest(),BridgeLeafUnwindRva=0x10a57598,BridgeLeafUnwindSeparate=True)
if role_loadout:
 manifest.update(SelectedLoadoutInput=True,LoadoutDataRva=0x14523000,LoadoutDataBytes=(0xa000 if role_ps_class else 0x9000),BridgeLeafUnwindRva=unwind_rva+len(xdata['bytes']),LoadoutSources={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ['runtime/SelectedLoadout1020.hpp','runtime/NativeItems1027.hpp','runtime/SelectedUserItems1029.hpp','runtime/SelectedLoadoutRecord1031.hpp']})
if role_user_class:manifest.update(UserClassInput=True,UserClassSetterRva=0x6a61730,UserClassFieldOffset=0xd8)
if role_class_init:
 manifest.update(ClassInitInput=True,ClassInitSourceSHA256=hashlib.sha256((root/'runtime/SelectedClassInit1537.hpp').read_bytes()).hexdigest(),ClassInitEntries=[dict(name=name,callSiteRva=site,originalTargetRva=target,entryRva=next(e['rva'] for e in entries if e['name']==name),pawnInR13=pawn) for name,site,target,pawn in [('DndClassBaseCopy1537',0x6805e50,0x64ecb10,False),('DndClassStringSource1537',0x6047c50,0x14e82e0,False),('DndClassEnumSource1537',0x6805fda,0x63e88f0,True)]])
if role_ps_class:manifest.update(PsClassCopyInput=True,PsClassCopyEntryRva=next(e['rva'] for e in entries if e['name']=='DndPsClassCopy1624'),PsClassCopyCallSite=0x6843ad8,PsClassCopyOriginalTarget=0x6a91500,PsClassCopyTraceRva=0x1452c000,PsClassCopyTraceBytes=256,PsClassCopySourceSHA256=hashlib.sha256((root/'runtime/SelectedPsClassCopy1624.hpp').read_bytes()).hexdigest())
if role_mesh_animation:
 assert any(e['name']=='DndConfigureNativeMesh1740' for e in entries)
 manifest.update(NativeMeshAnimationInput=True,NativeMeshAnimationTraceRva=0x1452c100,NativeMeshAnimationTraceBytes=128,NativeMeshAnimationSourceSHA256=hashlib.sha256((root/'runtime/NativeMeshAnimation1740.hpp').read_bytes()).hexdigest(),RestartCompletionEntryRva=next(e['rva'] for e in entries if e['name']=='DndRestartCompletion1774'),RestartCompletionOriginalTargetRva=0x3088d30,RestartCompletionVtableSlotRva=0xbd675a8,RestartCompletionTraceRva=0x1452c180,RestartCompletionTraceBytes=64)
 if any(e['name']=='DndPawnInitializationComplete1837' for e in entries):manifest.update(PawnInitializationCompleteEntryRva=next(e['rva'] for e in entries if e['name']=='DndPawnInitializationComplete1837'),PawnInitializationCompleteCallRva=0x68068fa,PawnInitializationCompleteOriginalRva=0x60b2dc0)
if role_skill_notify:
 manifest.update(SkillNotifyTrace=True,SkillNotifyEntryRva=next(e['rva'] for e in entries if e['name']=='DndSkillNotify2005'),SkillNotifyCallSiteRva=0x64911a6,SkillNotifyOriginalTargetRva=0x5b9feb0,SkillNotifyTraceRva=0x1452c200,SkillNotifyTraceBytes=2112,SkillNotifySourceSHA256=hashlib.sha256((root/'runtime/SkillNotifyTrace2005.hpp').read_bytes()).hexdigest())
 if any(e['name']=='DndSkillRecipient2026' for e in entries):manifest.update(SkillRecipientEntryRva=next(e['rva'] for e in entries if e['name']=='DndSkillRecipient2026'),SkillRecipientCallSiteRva=0x5b9ff1c,SkillRecipientOriginalTargetRva=0x5bfc8b0)
 if any(e['name']=='DndSkillExactCallback2033' for e in entries):manifest.update(SkillNotifyLayoutVersion=2033,SkillCallbackTraceRva=0x1452ca40,SkillCallbackTraceBytes=1472,SkillCallbackRowBytes=88,SkillCallbackEntries=[dict(branch=branch,callSiteRva=site,entryRva=next(e['rva'] for e in entries if e['name']==name)) for branch,site,name in [(1,0x5c03cfb,'DndSkillExactCallback2033'),(2,0x5c03ebd,'DndSkillContainerCallback2033')]])
 if '--role-skill-event-filter-2073' in sys.argv:manifest.update(SkillNotifyFilter='Event.Skill.Active.Notify',SkillRecipientSubtypeValidation=True)
 if any(e['name']=='DndSkillTaskQualification2190' for e in entries):manifest.update(SkillTaskQualificationEntryRva=next(e['rva'] for e in entries if e['name']=='DndSkillTaskQualification2190'),SkillTaskQualificationCallRva=0x654831d,SkillTaskQualificationOriginalRva=0x5ba33e0,SkillTaskASCObservationReusedFrom2178=True)
if tutorial:manifest.update(version=tutorial_version if tutorial_init else 3032 if tutorial_snapshot else 2997,CoreSourceSHA256=hashlib.sha256((root/(('runtime/TutorialInventoryCurrent3053.cpp' if tutorial_version>=3053 else 'runtime/TutorialInventoryInitialize3048.cpp' if tutorial_version>=3048 else 'runtime/TutorialInventoryNativeInit3044.cpp') if tutorial_init else 'runtime/TutorialInventoryRoundtrip3032.cpp' if tutorial_snapshot else 'runtime/TutorialInventoryInput2997.cpp')).read_bytes()).hexdigest(),State='relocatable_tutorial_inventory_core_only_not_deployed')
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(dict(CodeBytes=manifest['CodeBytes'],Relocations=len(relocations),RuntimeFunctions=len(rows),UnresolvedSymbols=0,GameBinaryModified=False)))






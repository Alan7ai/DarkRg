"""3744 variants of our local gameplay modules, generated only in the build workspace."""
from compile_gameplay import ROOT, HERE, once, section, read, actor_source, room_source
import re
import subprocess
import json

def layout_header(src):
    src='#include "HoardTrace3745.hpp"\n'+src
    src=once(src,'ModuleSpec plan[MaxModules];','''ModuleSpec plan[MaxModules];
    unsigned char colors[MaxModules];
    unsigned registering, inCrypt;
    Address lastGradeLevel;
    Address inventory, box[2], boxName[2];
    unsigned gradeRevision, gradeCatalog;
    unsigned gradeObservations[2][194];
    unsigned gradeCacheFloor;
    unsigned normalDungeon; // Uses the existing alignment gap before gradeNames.
    Address gradeNames[140];
    unsigned infernoGradeObservations[194];
    unsigned inInferno, infernoGradeRevision;
    unsigned char gradeSealDigest[32];
    HoardTrace3745 hoard;''')
    src=once(src,'static_assert(sizeof(NativeSource)', '''static_assert(__builtin_offsetof(State,gradeRevision)==29248);
static_assert(__builtin_offsetof(State,gradeCacheFloor)==30808);
static_assert(__builtin_offsetof(State,normalDungeon)==30812);
static_assert(__builtin_offsetof(State,gradeNames)==30816);
static_assert(__builtin_offsetof(LayoutInput,reserved)==52);
static_assert(__builtin_offsetof(State,infernoGradeObservations)==31936);
static_assert(__builtin_offsetof(State,infernoGradeRevision)==32716);
static_assert(__builtin_offsetof(State,hoard)==32752 && sizeof(State)==32768);
static_assert(sizeof(NativeSource)''')
    src=once(src,'0x3154554f59414c44ULL','0x3254554f59414c44ULL')
    src=once(src,'layout.count > MaxModules) || layout.reserved)',
             'layout.count > MaxModules) || (layout.reserved && layout.reserved!=2021))')
    src=once(src,'row.portalLayer >= 2 || row.reserved || !ValidPortal',
             'row.portalLayer >= 2 || (row.reserved!=1 && row.reserved!=2) || !ValidPortal')
    src=once(src,'return occupied == (1u << 25) - 1;','''unsigned red=0;
    for(unsigned i=0;i<layout.count;++i) red+=layout.rows[i].reserved==2;
    return red*2+1>=layout.count && red*2<=layout.count+1 && occupied == (1u << 25) - 1;''')
    src=once(src,'state.key = layout.key;','''if(!SameMatch(state.key,layout.key) || state.key.nonce!=layout.key.nonce) {
        state.inventory=state.box[0]=state.box[1]=state.boxName[0]=state.boxName[1]=0;
        state.registering=state.inCrypt=0;
        state.lastGradeLevel=0;
        state.gradeRevision=0;
        state.gradeCatalog=0;
        state.gradeCacheFloor=0;
        for(auto& floor : state.gradeObservations)
            for(volatile auto& count : floor) count=0;
        state.inInferno=0;
        state.infernoGradeRevision=0;
        for(volatile auto& count : state.infernoGradeObservations) count=0;
        for(volatile auto& digest : state.gradeSealDigest) digest=0;
        state.hoard={};
    }
    state.normalDungeon = layout.reserved == 2021;
    state.key = layout.key;''')
    src=once(src,'spec.portalActorNumber = row.portalActorNumber;',
             'spec.portalActorNumber = row.portalActorNumber;\n        state.colors[i]=row.reserved;')
    reader=src[src.index('inline bool ReadBoundFile'):src.index('inline bool ReadSource')]
    reader=once(reader,'ReadBoundFile','ReadVisitMarker')
    reader=once(reader,'length == expectedSize','length >= expectedSize && length <= 1048576')
    return once(src,'inline bool ReadSource',reader+'inline bool ReadSource')+'\n#include "DeathRound3744.hpp"\n'

def repeat_after_round_end(src):
    src=once(src,'        const bool completed = round.stage == ReadyForNativeSpawn && state.key.nonce &&',
        '''        const bool extracted3744 = state.key.nonce && OldRoundExtracted(image, state.key, oldWorld);
        const bool completed = round.stage == ReadyForNativeSpawn && state.key.nonce &&''')
    src=once(src,'            OldRoundExtracted(image, state.key, oldWorld);',
        '            (extracted3744 || ReadRoundEnd3745(image, state.key));')
    return once(src,'            auto clear = [](void* object, unsigned bytes) {',
        '''            if (completed && !extracted3744 &&
                !RetireRoundEnd3745(*reinterpret_cast<RoundRecords3744*>(image+0x1452c000),
                                    state.key,layout.key,oldWorld,travelWorld)) return;
            auto clear = [](void* object, unsigned bytes) {''')

def shrine_rows(src):
    # Reuse the gameplay module's existing, game-thread row copy. The slot
    # table covers all three floors, including the two Crypt A-layer sites.
    catalog=(HERE/'ShrineCatalog3745.hpp').read_text(encoding='utf-8')
    logic=(HERE/'ShrineGroups3745.hpp').read_text(encoding='utf-8')
    src=once(src,'struct LayoutAssets {',catalog+'\n'+logic+'\nstruct LayoutAssets {')
    src=once(src,'    portal_round::Block portals[ModuleCount];',
             '    portal_round::Block portals[ModuleCount];\n    shrine3745::Cache shrines;\n    Name hoardClass, hoardPackage;')
    src=once(src,'static_assert(sizeof(LayoutAssets) <= 0xC00);',
             '''static_assert(sizeof(LayoutAssets) <= 0xC00);
static_assert(__builtin_offsetof(LayoutAssets,shrines)==0x698);
static_assert(__builtin_offsetof(LayoutAssets,hoardClass)==0x9e8);
static_assert(__builtin_offsetof(LayoutAssets,hoardPackage)==0x9f0);
static_assert(__builtin_offsetof(shrine3745::Cache,notes)==4);
static_assert(sizeof(shrine3745::Cache::notes)==(40+6)*4);''')
    src=once(src,'    assets.qualifiedCopies = 0;',
             '''    shrine3745::prepare(assets.shrines,[&](const char16_t* text){return InternPlanName(image,text);});
    assets.hoardClass = InternPlanName(image,u"BP_Hoard01_N_C");
    assets.hoardPackage = InternPlanName(image,u"/Game/DungeonCrawler/Props/Common/Hoard/BP_Hoard01_N");
    assets.qualifiedCopies = 0;''')
    src=once(src,'    if (!match) return result;',
             '''    auto& refs=*reinterpret_cast<shrine3745::Refs*>(destination+0x38);
    const auto* shrine=shrine3745::identify(assets.shrines,refs);
    if (!match && !shrine) return result;''')
    # During a transition, outgoing and incoming streaming windows can
    # coexist. Leave the original portal stream bound unchanged.
    src=once(src,'    if (!Bounded(streams, StreamBound)) return result;',
             '    if (!Bounded(streams, shrine ? StreamBound + 2*25*4 : StreamBound)) return result;')
    return once(src,'    if (!source) return result;',
                '''    if (!source) return result;
    if (shrine) {
        const auto& layout=LayoutState(image);
        if (ValidKey(layout.key))
            shrine3745::filter(assets.shrines,layout.seed,source,name,*shrine,refs);
        return result;
    }''')

def portals(src):
    src=shrine_rows(src)
    original='names[0] = assets.pedestalPackage;\n            names[1] = assets.pedestalObject;'
    return once(src,original,'''const auto index=&portal-assets.portals;
            const auto& layout=LayoutState(image);
            if (index>=layout.count) return result;
            if (layout.colors[index]==2) {
                names[0]=portal_round::Intern(image,u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown");
                names[1]=portal_round::Intern(image,u"Id_Props_PedestalPortalScrollDown");
            } else {
                '''+original+'''
            }''')

def actor_adapter():
    src=read('runtime/TutorialMonsterAll3350.hpp','646EB999FDC64B3EF75861B07D3959727F2442FF420724F71276AE24E2EDFDEC')
    init=(ROOT/'runtime/TutorialMonsterClass3194.hpp').read_text(encoding='utf-8-sig')
    cfg=(ROOT/'tools/ruins-5x5-monster-capacity-build.py').read_text(encoding='utf-8-sig')
    address=re.search(r'OLD_TABLE, NEW_TABLE = \w+, (\w+)',cfg)[1]
    assert 'OLD_CAPACITY, NEW_CAPACITY = 256, 512' in cfg
    def struct(name,s=src):
        return re.search('struct alignas\\(8\\) '+name+r' \{.*?\n\};',s,re.S)[0]+'\n'
    records=struct('SwordNativeInit3194',init)+''.join(struct(k) for k in (
        'SwordBehavior3296','SwordPhase3320','SwordEntry3350','SwordTable3350'))
    return '''#include "DenseActors3744.hpp"
namespace local_actors {
using RoleU64=std::uint64_t;
'''+actor_source.weak_source(read,once).replace('#pragma once','')+'\n'+once(records,'entries[256]','entries[512]')+'''
static_assert(sizeof(SwordEntry3350)==512 && __builtin_offsetof(SwordTable3350,entries)==128);
static constexpr RoleU64 SwordTableRva3350='''+address+';\n'+src[src.index('static void SwordCopy3350'):src.index('static bool SwordThread3350')]+'''
static void onSpawn(RoleU64 image, RoleU64 world) {
    auto& t=*SwordTableAt3350(image);
    if(t.world!=world || t.count<128 || t.count>512) return;
    if(!SwordWeakIdentity3350(image,t.mode,t.modeKey)) return;
    if((++t.reserved[1]%16)!=1 && t.count<496) return;
    t.reserved[0]+=dnd::native::compactActors(t,[&](const SwordEntry3350& r){
        bool read=false;
        return !SwordWeakIdentity3350(image,r.init.actor,r.actorKey,&read) && read;
    },[](SwordEntry3350& dst,const SwordEntry3350& from){
        SwordCopy3350(&dst,&from,sizeof(dst));
    },[](SwordEntry3350& r){
        auto p=reinterpret_cast<volatile RoleU64*>(&r);
        for(unsigned i=0;i<sizeof(r)/sizeof(*p);++i) p[i]=0;
    });
}
}
'''

def grade_prelude():
    return '''#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"
#include "FloorGrades3744.hpp"
#include "GradeResource3744.hpp"
'''

def grade(src):
    src=once(src,'namespace ruins_hr {',grade_prelude()+actor_adapter()+'\nnamespace ruins_hr {')
    # Keep all of the original resource/array checks. Mixed and empty rows
    # exclude the blanket fallback, but must not hide a named catalog rule.
    src=once(src,'static bool MonsterResource(Address resource) {',
        '''using dnd_round3701::GradeInput;
static GradeInput SpawnerInput(Address resource) {''')
    src=once(src,'if (!resource) return false;', 'if (!resource) return GradeInput::Invalid;')
    src=once(src,'if (!rows || count <= 0 || count > 1024) return false;',
             'if (!rows || count <= 0 || count > 1024) return GradeInput::Invalid;')
    src=once(src,'Read<Address>(row, 0x90)) return false;',
             'Read<Address>(row, 0x90)) return GradeInput::ListedSpawner;')
    src=once(src,'    return true;\n}\n\nstatic int Grade(',
             '    return GradeInput::Monster;\n}\n\nstatic int Grade(')
    return once(src,'return getWorld(spawner) == world && MonsterResource(resource) ? 3021 : 0;',
        '''if(getWorld(spawner)!=world) return 0;
    local_actors::onSpawn(image,world);
    return dnd_round3701::ChooseGenerationGrade(image,resource,SpawnerInput(resource),0,Read<Address>(spawner,0x20));''')

def loot():
    src=read('tools/highroller-loot-3714.cpp','AE33021AB876E51722BA5CD1FE595D7D6084B0A46636B3D2C2C7379CB2B0DD93')
    return grade_prelude()+once(src,'const int actual = LocalWorld(image) ? 3021 : grade;',
        '''const int actual = asset && LocalWorld(image) && portal_round::GameThread(image)
        ? dnd_round3701::ChooseGenerationGrade(image,asset,dnd_round3701::GradeInput::Loot,grade,0) : grade;''')

def rgl_grade_config():
    policy=ROOT/'rglike/ruins/grade-policy.cjs'
    return json.loads(subprocess.check_output(['node',str(policy)],cwd=ROOT))

def grade_config(config=None):
    if config is None:
        config=json.loads(subprocess.check_output(['node',str(ROOT/'framework/generation/client-grades.cjs')],cwd=ROOT))
    config=dict(config)
    resources=config.pop('resources')
    catalog=config.pop('catalogHash')
    assert re.fullmatch('[0-9a-f]{64}',catalog)
    values=config.pop('settings')
    alternate=rgl_grade_config()
    assert re.fullmatch('[0-9a-f]{64}',alternate['catalogHash'])
    # The bit position in the run record is the position in the authored file,
    # concatenating the three floors. Do not rely on the resource sort order.
    floors=('ruins','crypt','inferno')
    special=json.loads((ROOT/'rglike/ruins/nightmare.json').read_bytes())['floors']
    assert set(special)==set(floors) and all(isinstance(special[f],list) for f in floors)
    pairs=[(f,name) for f in floors for name in special[f]]
    assert len(pairs)==len(set(pairs))==64 and len({name for _,name in pairs})==43
    indices={pair:i for i,pair in enumerate(pairs)}
    lines=['namespace gradeConfig {','struct Rule {unsigned short grade; unsigned char source; bool spawner; char id[64];};',
           'constexpr unsigned catalog=0x'+catalog[:8]+'u;',
           'constexpr unsigned rglCatalog=0x'+alternate['catalogHash'][:8]+'u;']
    for floor,settings in alternate['settings'].items():
        assert floor in ('ruins','crypt','inferno') and len(set(settings.values()))==1
        config['rgl'+floor.title()]=settings['monster']
    for floor,group in values.items():
        assert floor in ('ruins','crypt','inferno')
        kinds=['monster','boss','drop','chest','ground','treasure','corpse','destructible']
        assert set(group)==set(kinds)
        for name,level in group.items():
            config[floor+name.title()]=level
        config[floor+'Actor']=group['monster']
        config[floor+'Loot']=group['drop']
        assert 0<len(resources[floor])<=192
        lines.append('constexpr Rule '+floor+'Rules[]={')
        slots=[]
        for r in resources[floor]:
            assert re.fullmatch('[a-zA-Z0-9_]{1,63}',r['id'])
            assert r['grade'] in (0,group[r['source']])
            assert r['id'].lower().startswith(('id_spawner_', 'id_lootdropgroup_')), r['id']
            spawner = 'true' if r['id'].lower().startswith('id_spawner_') else 'false'
            bit=indices.pop((floor,r['id']),255)
            if bit!=255:
                assert spawner=='true' and r['source']=='monster' and r['grade']==3021+floors.index(floor),r
            slots.append(str(bit))
            lines.append('    {%d,%d,%s,"%s"},'%(r['grade'],kinds.index(r['source']),spawner,r['id']))
        lines.append('};')
        lines.append('constexpr unsigned char '+floor+'NightmareBits[]={'+','.join(slots)+'};')
    assert not indices,indices
    assert all(type(n) is int and n>0 for n in config.values())
    return '\n'.join(lines)+'\n'+''.join(f'constexpr unsigned {key}={n};\n' for key,n in config.items())+'}\n'

def courier():
    src=room_source()
    src='''#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"
#include "VisitBinding3744.hpp"
'''+src[src.index('namespace {',src.index('#include "../../tools/')):]
    src=section(src,'Address AcquireCourierBox(', 'bool OpenCourierBox(', '''using dnd_round3701::CourierStage;
using dnd_round3701::CourierTrace;

Address AcquireCourierBox(Address image, Address playerInventory, Address player,
                          Address courier, unsigned visit, CourierTrace& trace) {
    auto& owner=dnd_round3701::LayoutState(image);
    const auto find=Native<Address(*)(Address,std::uint8_t)>(image,0x64B9590);
    trace.mark(CourierStage::Permit);
    if(!player || !courier || owner.registering ||
       !dnd_round3701::VisitOpen(image,owner.key,visit)) return 0;
    trace.mark(CourierStage::Owner);
    if(owner.inventory && owner.inventory!=playerInventory) return 0;
    dnd_round3701::RegistrationScope guard(owner.registering);
    const unsigned slot=visit-1;
    const auto wanted=owner.box[slot];
    const auto previous=visit==2 ? owner.box[0] : 0;
    auto active=find(playerInventory,ExpressmanInventory);
    const auto boxes=Read<Address>(playerInventory,RegisteredBoxes);
    const auto count=Read<int>(playerInventory,RegisteredBoxCount);
    const auto capacity=Read<int>(playerInventory,RegisteredBoxCapacity);
    trace.mark(CourierStage::Scan);
    if(count<0 || count>capacity || (count>0 && !boxes)) return 0;
    trace.attempt.count=static_cast<unsigned>(count);
    trace.attempt.active=active ? 1 : 0;
    trace.attempt.wanted=wanted ? 1 : 0;
    trace.attempt.previous=previous ? 1 : 0;
    trace.attempt.wantedName=owner.boxName[slot];
    dnd::native::RegisteredBoxes visits{wanted};
    bool knownPrevious=false;
    for(int index=0;index<count;++index) {
        const auto box=Read<Address>(boxes,index*sizeof(Address));
        if(!IsCourierBox(image,box,playerInventory)) continue;
        const auto id=Read<std::uint8_t>(box,BoxInventoryId);
        const auto name=Read<portal_round::Name>(box,ObjectName);
        if(box==active) trace.attempt.activeName=name;
        if((id!=InactiveInventory && id!=ExpressmanInventory) ||
           (id==ExpressmanInventory && box!=active) ||
           (box==wanted && owner.boxName[slot]!=name) ||
           !visits.observe(box,box)) return 0;
        if(box==previous && owner.boxName[0]==name) knownPrevious=true;
    }
    // At visit 2 only, the current permit is issued after the first room's
    // confirmed seal. The former receiver must retain its own contents but
    // cannot remain the player's active Expressman destination. Perform the
    // same suspension as the room graph if it has not yet taken effect.
    if(active && active==previous && knownPrevious && active!=wanted) {
        trace.mark(CourierStage::PreviousStillOpen);
        if(dnd_round3701::VisitOpen(image,owner.key,1)) return 0;
        *reinterpret_cast<std::uint8_t*>(active+BoxInventoryId)=InactiveInventory;
        active=find(playerInventory,ExpressmanInventory);
    }
    const auto choice=visits.select(active);
    if(choice.action==dnd::native::BoxAction::Reject) {
        trace.mark(active ? CourierStage::ForeignActive : CourierStage::MissingOwnedBox);
        return 0;
    }
    if(choice.action==dnd::native::BoxAction::AlreadyActive) return choice.box;
    if(choice.action==dnd::native::BoxAction::Resume) {
        auto& id=*reinterpret_cast<std::uint8_t*>(choice.box+BoxInventoryId);
        id=ExpressmanInventory;
        if(find(playerInventory,ExpressmanInventory)==choice.box) return choice.box;
        id=InactiveInventory;
        trace.mark(CourierStage::Register);
        return 0;
    }
    trace.mark(CourierStage::Create);
    const auto create=Native<Address(*)(Address,std::uint8_t)>(image,0x66D5400);
    const auto box=create(playerInventory,ExpressmanInventory);
    if(!IsCourierBox(image,box,playerInventory) ||
       Read<std::uint8_t>(box,BoxInventoryId)!=ExpressmanInventory) {
        trace.mark(CourierStage::WrongBoxShape);
        return 0;
    }
    const auto name=Read<portal_round::Name>(box,ObjectName);
    trace.attempt.createdName=name;
    if(!name || box==owner.box[0] || box==owner.box[1] || name==owner.boxName[0] || name==owner.boxName[1]) {
        trace.mark(CourierStage::DuplicateCreated);
        return 0;
    }
    trace.mark(CourierStage::Register);
    Native<void(*)(Address,Address)>(image,0x64A9B70)(playerInventory,box);
    if(find(playerInventory,ExpressmanInventory)!=box) {
        *reinterpret_cast<std::uint8_t*>(box+BoxInventoryId)=InactiveInventory;
        return 0;
    }
    owner.inventory=playerInventory;
    owner.box[slot]=box;
    owner.boxName[slot]=name;
    return box;
}

''')
    src=once(src,'Address courier, Address page, unsigned visit) {',
             'Address courier, Address page, unsigned visit, CourierTrace& trace) {\n    trace.mark(CourierStage::WrongPage);')
    src=once(src,'AcquireCourierBox(image,playerInventory,player,courier,visit);',
             'AcquireCourierBox(image,playerInventory,player,courier,visit,trace);')
    src=once(src,'    const bool targetValid = true;',
             '    trace.mark(CourierStage::Bind);\n    const bool targetValid = true;')
    src=once(src,'    if (Read<Address>(receiver, BagWidgetInventory) == box) return true;',
             '''    if (Read<Address>(receiver, BagWidgetInventory) == box) {
        trace.mark(CourierStage::Bound);
        return true;
    }''')
    src=once(src,'        if (HasClassName(image, page, u"WB_IngameInventoryPage_C")) return page;', '''        if(!HasClassName(image,page,u"WB_IngameInventoryPage_C")) continue;
        const auto vtable=Read<Address>(page,0);
        if(!vtable) continue;
        const auto owningPlayer=Read<Address(*)(Address)>(vtable,InventoryPageOwningPlayerSlot);
        const auto storage=Read<Address>(page,InventoryPageExpressman);
        if(owningPlayer && owningPlayer(page)==controller && storage &&
           Read<Address>(storage,StorageBagWidget) && Read<Address>(page,InventoryPageCharacterLoot) &&
           Read<Address>(page,InventoryPageStorageLoot)) return page;''')
    src=once(src,'    const auto worldFor = Native<Address (*)(Address)>(image, 0x63E1D70);', '''    CourierTrace trace(image,dnd_round3701::LayoutState(image).key);
    trace.mark(CourierStage::World);
    const auto worldFor = Native<Address (*)(Address)>(image, 0x63E1D70);''')
    src=once(src,'    const auto level = Read<Address>(courier, InventoryOuter);',
             '    trace.mark(CourierStage::Room);\n    const auto level = Read<Address>(courier, InventoryOuter);')
    src=once(src,'    if (!visit) return;',
             '    if (!visit) return;\n    trace.attempt.visit=visit;\n    trace.mark(CourierStage::Controller);')
    src=once(src,'    if (const auto page = FindCourierPage(image, controller)) {',
             '    trace.mark(CourierStage::Page);\n    if (const auto page = FindCourierPage(image, controller)) {')
    return once(src,'OpenCourierBox(image, player, courier, page,visit);',
                'OpenCourierBox(image, player, courier, page,visit,trace);')

def start_action(src):
    # Reuse the local button's accepted role, selection and travel checks.
    # Only the source handoff moves from lobby login to an explicit click.
    src='#include "StartGate3745.hpp"\n'+src
    src=once(src,'bool HasUnconsumedSource(Address image) {','''bool HasUnconsumedSource(Address image) {
    const auto route=image+0x1452c500;
    if(Read<Address>(route,0)!=1)return false;
    const auto nonce=Read<Address>(route,8);
    const auto issued=local_start::request(nonce,
        reinterpret_cast<dnd_round3701::OpenFile>(Read<Address>(image,0xf697400)),
        reinterpret_cast<dnd_round3701::ReadFile>(Read<Address>(image,0xf6973c0)),
        reinterpret_cast<dnd_round3701::CloseFile>(Read<Address>(image,0xf697488)));
    if(!issued)return false;''')
    return once(src,'return key.generation > consumed &&',
        'return key.nonce==nonce && key.generation==issued && key.generation > consumed &&')

def prepare(tools):
    # Reuse the project's FName constructor with the actual resource name length.
    portal=tools/'two-module-portal-round.hpp'
    if portal.exists():
        body=portal.read_text(encoding='utf-8-sig')
        begin=body.index('static Name Intern(')
        end=body.index('\n}',begin)+2
        helper=once(body[begin:end],'Intern(Address image, const char16_t (&value)[Count])',
                    'GradeName(Address image, const char16_t* value, unsigned Count)')
        portal.write_bytes((body[:end]+'\n'+helper+body[end:]).encode())
    repeat=tools/'map-ui-3701-build-repeat.py'
    repeat.write_bytes(repeat_after_round_end(repeat.read_text(encoding='utf-8-sig')).encode())
    for name,change in (('highroller-entry-3713-r2.cpp',start_action),
                        ('map-ui-3701-round.hpp',layout_header),('ruins-5x5-runtime-assets.hpp',portals),
                        ('ruins-sky-hr-grade-3686.hpp',grade)):
        file=tools/name
        file.write_bytes(change(file.read_text(encoding='utf-8-sig')).encode())
    (tools/'floor-grades.generated.inc').write_bytes(grade_config().encode())
    (tools/'highroller-loot-3714.cpp').write_bytes(loot().encode())
    for name in ['DenseActors3744.hpp','VisitBinding3744.hpp','VisitSelection.hpp','FloorGrades3744.hpp','GradeResource3744.hpp','DeathRound3744.hpp']:
        profile=(ROOT/'runtime/lower-floor-3744/client-profile/Saved/SaveGames').as_posix()
        (tools/name).write_bytes((HERE/name).read_text(encoding='utf-8').replace('@PROFILE@',profile).encode())
    (tools/'StartGate3745.hpp').write_bytes((HERE/'StartGate3745.hpp').read_bytes())
    for file in ['HoardTrace3745.hpp','HoardStartup3745.cpp']:
        (tools/file).write_bytes((HERE/file).read_bytes())
    (tools/'native_courier_box.cpp').write_bytes(courier().encode())

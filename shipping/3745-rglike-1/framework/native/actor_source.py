"""Generate the 3744 actor lifecycle sources from pinned project baselines."""
import actor_catalog

def weak_source(read, once):
    s=read('runtime/SwordWeakIdentity3350.hpp','90123F074D5C36563ADA48782546C5F2FC91701ADEF229E8A23DD3C28D737FD4')
    # Split "could not read the object registry" from a confirmed stale UE
    # identity without reading a possibly destroyed actor.
    s=once(s,'RoleU64 key){','RoleU64 key,bool* readable=nullptr){\n if(readable)*readable=false;')
    return once(s,' return *reinterpret_cast',' if(readable)*readable=true;\n return *reinterpret_cast')

def actor_source(read, once, section):
    s=read('runtime/TutorialMonsterAll3350.hpp','646EB999FDC64B3EF75861B07D3959727F2442FF420724F71276AE24E2EDFDEC')
    s='#include "LiveSlots.hpp"\n'+s
    header='#include "SwordWeakIdentity3350.hpp"'
    s=once(s,header,header+'\n'+actor_catalog.configured_source(read,once))
    s=once(s,'!TutorialMonsterFamily3183(base,configuredClass,&family)',
             '!configured_3744::DndFixedConfiguredSpawnFamily3744(base,configuredClass,&family)')
    s=once(s,'entries[256]','entries[512]')
    # Own the table in this module, separate from storage in old clients.
    s=once(s,'SwordTableRva3350+sizeof(SwordTable3350)<','SwordTableRva3350+128+256*sizeof(SwordEntry3350)<')
    s=section(s,'static SwordTable3350* SwordTableAt3350','static bool SwordThread3350','''static SwordTable3350 DungeonActors3744{};
static SwordTable3350* SwordTableAt3350(RoleU64){return &DungeonActors3744;}
static void CollectDungeonActors3744(RoleU64 base,SwordTable3350* table){
 using namespace dnd::native;
 if(!table || !SwordWeakIdentity3350(base,table->mode,table->modeKey)) return;
 const auto retired=retireGone(*table,[&](const SwordEntry3350& item){
    bool readable=false;
    if(SwordWeakIdentity3350(base,item.init.actor,item.actorKey,&readable))return WeakState::Alive;
    return readable?WeakState::Gone:WeakState::Unknown;
 },[](SwordEntry3350& item){
    auto data=reinterpret_cast<volatile unsigned char*>(&item);
    for(unsigned j=0;j<sizeof(item);++j)data[j]=0;
 });
 table->reserved[0]+=retired;
}
extern "C" const SwordTable3350* DungeonActorStats3744(){return &DungeonActors3744;}
''')
    s=once(s,' if(table->count>=256){++table->overflow;return result;}',''' CollectDungeonActors3744(base,table);
 // Never change the configured class to a tutorial class when at capacity.
 // The initializer reports the actual overflow if the table is still full.
 if(dnd::native::availableSlot(*table)<0) ++table->reserved[1];''')
    s=once(s,' if(table->count>=256)return;',' if(table->count>512)return;')
    s=once(s,' auto entry=&table->entries[table->count++];',''' const int slot=dnd::native::availableSlot(*table);
 if(slot<0){++table->overflow;return;}
 auto entry=&table->entries[slot];
 if(static_cast<unsigned>(slot)==table->count) ++table->count;''')
    s=once(s,'for(unsigned i=0;i<table->count&&i<256;++i){','CollectDungeonActors3744(base,table);\n for(unsigned i=0;i<table->count&&i<512;++i){')
    s=once(s,'if(entry->phase.status)continue;','if(!entry->actorKey||entry->phase.status)continue;')
    s=section(s,'  if(entry->world!=world||entry->mode!=table->mode',
              '  RoleU64 actorWorld=', '''  if(entry->world!=world||entry->mode!=table->mode||entry->modeKey!=table->modeKey){
   entry->phase.status=14;++table->invalidated;continue;
  }
  bool readable=false;
  if(!SwordWeakIdentity3350(base,entry->init.actor,entry->actorKey,&readable)){
   if(readable){entry->phase.status=14;++table->invalidated;}
   continue;
  }
''')
    s+='''
// Host EndPlay callback. A notification from a previous round or an old
// incarnation of the same actor must leave the current row untouched.
extern "C" bool DungeonEndActor3744(RoleU64 round,RoleU64 actorKey){
 auto& table=DungeonActors3744;
 if(!round || !actorKey || table.round!=round || table.count>512)return false;
 const auto retired=dnd::native::retireGone(table,[&](const SwordEntry3350& e){
    return actorKey==e.actorKey?dnd::native::WeakState::Gone:dnd::native::WeakState::Unknown;
 },[](SwordEntry3350& item){
    auto data=reinterpret_cast<volatile unsigned char*>(&item);
    for(unsigned j=0;j<sizeof(item);++j)data[j]=0;
 });
 table.reserved[0]+=retired;
 return retired==1;
}
'''
    return s


def overrides(read, once, section):
    """Return the actor table, weak identity and its three compatibility users."""
    context_path = 'runtime/TutorialMonsterContext3372.hpp'
    context = read(context_path, 'F1EFBC57A76A946C47BF096B606BA94CF1E869D8922DE4AEFF1AC1E518A5FFE1')
    # Scene identity remains valid after all actor rows have been reclaimed.
    context = once(context, '||!table->count||', '||!table->round||')

    late_path = 'runtime/TutorialMonsterCandidate3420.cpp'
    late = read(late_path, 'BFC5FCE8680155ECDD99968F75FA502F907CC9C8080BA30562797C9805FD85EB')
    late = section(late, ' SwordEntry3350* entry=nullptr;', ' RoleU64 world=', ''' auto entry=dnd::native::findOccupiedSlot(*table,[&](const SwordEntry3350& candidate){
  return candidate.init.actor==a&&SwordWeakIdentity3350(base,a,candidate.actorKey);
 });
 if(!entry||entry->phase.status)return result;
''')

    async_path = 'runtime/TutorialMonsterCandidate3461.cpp'
    asynchronous = read(async_path, '94C3A1D20AC8E98076267AF7F6A1E08FFFD2D5812248CE7C7880B1E1E4793546')
    asynchronous = once(asynchronous, '!TutorialMonsterFamily3183(base,',
                         '!configured_3744::DndFixedConfiguredSpawnFamily3744(base,')
    # The old object reservation keeps its original bounds. The live table is
    # now owned by the gameplay module.
    asynchronous = once(asynchronous, 'SwordTableRva3350+sizeof(SwordTable3350)',
                        'SwordTableRva3350+128+256*sizeof(SwordEntry3350)')
    asynchronous = section(asynchronous, ' SwordEntry3350* entry=nullptr;', ' unsigned family=', ''' auto entry=dnd::native::findOccupiedSlot(*table,[&](const SwordEntry3350& row){
  return row.init.actor==a&&SwordWeakIdentity3350(base,a,row.actorKey);
 });
 if(!entry)return;
''')

    return {
        'runtime/TutorialMonsterAll3350.hpp': actor_source(read, once, section),
        actor_catalog.LEGACY_CATALOG: actor_catalog.source(read),
        'runtime/SwordWeakIdentity3350.hpp': weak_source(read, once),
        context_path: context,
        late_path: late,
        async_path: asynchronous,
    }

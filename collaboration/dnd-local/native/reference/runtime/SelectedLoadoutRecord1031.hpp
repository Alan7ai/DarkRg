#pragma once
#include "SelectedLoadout1020.hpp"
#include "NativeItems1027.hpp"
#include "SelectedUserItems1029.hpp"
struct RoleChoice1031 {RoleU32 index,units;unsigned short value[65];unsigned short reserved;};
struct alignas(8) RoleLoadoutRecord1031 {
 RoleU64 enable,nonce,attempts,status,sequence,accountSubmitted,userSubmitted;
 RoleU32 gender,wireBytes,expectedItems,version;
 RoleChoice1031 choices[6];unsigned char wire[32768];
};
static_assert(sizeof(RoleChoice1031)==140);
static_assert(__builtin_offsetof(RoleLoadoutRecord1031,choices)==0x48);
static_assert(__builtin_offsetof(RoleLoadoutRecord1031,wire)==0x390);
static_assert(sizeof(RoleLoadoutRecord1031)<=0x9000);
static constexpr RoleU64 RoleLoadoutRva1031=0x14523000;
static NativeItemsApi1027 NativeItems1031(RoleU64 base){
 return {reinterpret_cast<decltype(NativeItemsApi1027::constructMessage)>(base+0x6f72450),
 reinterpret_cast<decltype(NativeItemsApi1027::constructStream)>(base+0xa2f0c70),
 reinterpret_cast<decltype(NativeItemsApi1027::parse)>(base+0xa2e4380),
 reinterpret_cast<decltype(NativeItemsApi1027::destroyMessage)>(base+0x6f69870),
 reinterpret_cast<decltype(NativeItemsApi1027::allocate)>(base+0x1563bf0),
 reinterpret_cast<decltype(NativeItemsApi1027::free)>(base+0x1559a70),
 reinterpret_cast<decltype(NativeItemsApi1027::constructItem)>(base+0x603b390),
 reinterpret_cast<decltype(NativeItemsApi1027::convertItem)>(base+0x6946150),
 reinterpret_cast<decltype(NativeItemsApi1027::destroyItems)>(base+0x603ea30)};
}
static bool PrepareLoadout1031(RoleU64 base,RoleU64 nonce,const RoleProfile730* profile,
 RoleLoadout1020* output,RoleAbility1020* perks,RoleAbility1020* skills){
 auto r=reinterpret_cast<RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
 if(__atomic_load_n(&r->enable,__ATOMIC_ACQUIRE)!=1||r->nonce!=nonce||r->version!=1031)return false;
 if(__atomic_fetch_add(&r->attempts,1ull,__ATOMIC_SEQ_CST)!=0)return false;
 ++r->sequence;r->status=1000;
 if(r->gender<1||r->gender>2||r->wireBytes==0||r->wireBytes>32768||r->expectedItems>64){r->status=1001;++r->sequence;return false;}
 int np=0,ns=0;
 for(unsigned i=0;i<6;++i){auto& c=r->choices[i];
  if(c.index!=i+1||c.units>65){r->status=1002;++r->sequence;return false;}
  if(!c.units)continue;
  RoleAbility1020 a{c.index,0,{c.value,int(c.units),65}};
  if(!RoleText730(a.id)){r->status=1003;++r->sequence;return false;}
  if(i<4)perks[np++]=a;else skills[ns++]=a;
 }
 *output={{},{reinterpret_cast<const unsigned char*>(perks),np,np},{reinterpret_cast<const unsigned char*>(skills),ns,ns},r->gender};
 if(!LoadoutAbilities1020(output->perks,false,profile->level)||!LoadoutAbilities1020(output->skills,true,profile->level)){r->status=1004;++r->sequence;return false;}
 auto api=NativeItems1031(base);auto result=ConvertNativeItems1027(r->wire,r->wireBytes,r->expectedItems,&api,&output->items);
 r->status=1010+static_cast<RoleU64>(result);++r->sequence;
 return result==NativeItemsResult1027::Converted;
}

#ifdef DND_ROLE_PS_CLASS_COPY_INPUT
// Same native24-byte ability records, allocator, FString copy constructor and
// array destructors already used above/1020. No ability objects are fabricated
// or granted here. This supplies selected INPUT when a Session DTO is not ready.
static bool UserChoices1031(RoleU64 base,void* record,const RoleLoadoutRecord1031* r,RoleU64 nonce,RoleU32 level){
 if(!record||!r||__atomic_load_n(&r->enable,__ATOMIC_ACQUIRE)!=1||r->nonce!=nonce||r->version!=1031)return false;
 RoleAbility1020 borrowed[2][4];int counts[2]{};
 for(unsigned i=0;i<6;++i){auto& c=r->choices[i];
  if(c.index!=i+1||c.units>65)return false;if(!c.units)continue;
  auto kind=i<4?0:1;
  borrowed[kind][counts[kind]++]={c.index,0,{c.value,static_cast<int>(c.units),65}};
 }
 RoleArray1020 views[2]{{reinterpret_cast<const unsigned char*>(borrowed[0]),counts[0],counts[0]},
  {reinterpret_cast<const unsigned char*>(borrowed[1]),counts[1],counts[1]}};
 if(!LoadoutAbilities1020(views[0],false,level)||!LoadoutAbilities1020(views[1],true,level))return false;
 auto p=static_cast<unsigned char*>(record);auto old=reinterpret_cast<RoleArray1020*>(p+0x270);
 for(int kind=0;kind<2;++kind)if(old[kind].count<0||old[kind].count>(kind?2:4)||old[kind].capacity<old[kind].count||old[kind].capacity>64||(old[kind].count&&!old[kind].data))return false;
 auto memory=NativeItems1031(base);
 using Copy=void (*)(void*,const RoleString730*);auto copy=reinterpret_cast<Copy>(base+0x14e6df0);
 RoleUserArrayApi1020 destructors{reinterpret_cast<decltype(destructors.destroyPerks)>(base+0x603ebe0),reinterpret_cast<decltype(destructors.destroySkills)>(base+0x603ec60)};
 RoleArray1020 next[2]{};bool good=true;
 for(int kind=0;kind<2&&good;++kind){
  if(!counts[kind])continue;
  auto size=static_cast<RoleU64>(counts[kind])*sizeof(RoleAbility1020);
  auto data=static_cast<unsigned char*>(memory.allocate(size,8));if(!data){good=false;break;}
  //Every FString is zero-initialized before any native constructor can fail.
  for(RoleU64 i=0;i<size;++i)static_cast<volatile unsigned char*>(data)[i]=0;
  next[kind]={data,counts[kind],counts[kind]};auto rows=reinterpret_cast<RoleAbility1020*>(data);
  for(int i=0;i<counts[kind];++i){rows[i].index=borrowed[kind][i].index;copy(&rows[i].id,&borrowed[kind][i].id);
   if(!RoleEqual730(rows[i].id,borrowed[kind][i].id)){good=false;break;}}
 }
 good=good&&__atomic_load_n(&r->enable,__ATOMIC_ACQUIRE)==1&&r->nonce==nonce&&r->version==1031;
 if(good){
  //Both complete owning arrays exist BEFORE touching either old array.
  for(int kind=0;kind<2;++kind){auto destroy=kind?destructors.destroySkills:destructors.destroyPerks;
   destroy(const_cast<unsigned char*>(old[kind].data),old[kind].count);
   if(old[kind].data)memory.free(const_cast<unsigned char*>(old[kind].data));old[kind]=next[kind];next[kind]={};}
 }
 for(int kind=0;kind<2;++kind)if(next[kind].data){auto destroy=kind?destructors.destroySkills:destructors.destroyPerks;
  destroy(const_cast<unsigned char*>(next[kind].data),next[kind].count);memory.free(const_cast<unsigned char*>(next[kind].data));}
 return good;
}
#endif


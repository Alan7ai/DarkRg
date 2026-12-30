#pragma once
// Selected-loadout account adapter. Inputs are already native-converted arrays,
// borrowed for this synchronous call. This does NOT parse protobuf or publish
// manager records, and is not enabled in any current game candidate.
// Layout/copy contracts:251,252,703; setter/reacquisition:722,821.
struct RoleArray1020 {const unsigned char* data;int count,capacity;};
struct RoleAbility1020 {RoleU32 index,padding;RoleString730 id;};
struct RoleLoadout1020 {RoleArray1020 items,perks,skills;RoleU32 gender;};
static_assert(sizeof(RoleArray1020)==16 && sizeof(RoleAbility1020)==0x18);
static_assert(__builtin_offsetof(RoleAbility1020,id)==8);
enum class LoadoutResult1020:RoleU32 {InvalidInput,IdentityRejected,SubmittedArraysReadBack,ArraysNotObserved};
static bool LoadoutArray1020(const RoleArray1020& a,int max){return a.count>=0 && a.count<=max && a.capacity>=a.count && a.capacity<=max && (a.count==0 || a.data);}
static bool LoadoutAbilities1020(const RoleArray1020& a,bool skill,RoleU32 level){
 auto p=reinterpret_cast<const RoleAbility1020*>(a.data);
 for(int i=0;i<a.count;++i){
  if(!RoleText730(p[i].id))return false;
  auto n=p[i].index;
  if(skill?(n<5||n>6):(n<1||n>4||level<(n==1?1:(n-1)*5)))return false;
  for(int j=0;j<i;++j)if(p[j].index==n || RoleEqual730(p[j].id,p[i].id))return false;
 }
 return true;
}
static bool LoadoutSame1020(const RoleArray1020& a,const RoleArray1020& b,bool item){
 if(a.count!=b.count || !LoadoutArray1020(a,item?64:6))return false;
 for(int i=0;i<a.count;++i){
  auto x=a.data+i*(item?0x188:0x18),y=b.data+i*(item?0x188:0x18);
  if(item){
   if(*reinterpret_cast<const unsigned long long*>(x)!=*reinterpret_cast<const unsigned long long*>(y))return false;
   for(int o=0;o<3;++o)if(*reinterpret_cast<const RoleU32*>(x+0x18+o*4)!=*reinterpret_cast<const RoleU32*>(y+0x18+o*4))return false;
  }else if(*reinterpret_cast<const RoleU32*>(x)!=*reinterpret_cast<const RoleU32*>(y))return false;
  if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(x+8),*reinterpret_cast<const RoleString730*>(y+8)))return false;
 }
 return true;
}
static LoadoutResult1020 DndSelectedLoadout1020(bool callerContractVerified,void* session,
 RoleAccount730* current,const RoleProfile730* profile,const RoleLoadout1020* input,const RoleNative730* api,RoleResult730* identityResult=nullptr){
 if(!callerContractVerified||!session||!current||!profile||!input||!api||!api->findAccountMap||
   !LoadoutArray1020(input->items,64)||!LoadoutArray1020(input->perks,4)||!LoadoutArray1020(input->skills,2)||
   (input->gender!=1&&input->gender!=2)||
   !LoadoutAbilities1020(input->perks,false,profile->level)||!LoadoutAbilities1020(input->skills,true,profile->level))return LoadoutResult1020::InvalidInput;
 for(int i=0;i<input->items.count;++i){auto p=input->items.data+i*0x188;
  auto inventory=*reinterpret_cast<const RoleU32*>(p+0x18),count=*reinterpret_cast<const RoleU32*>(p+0x20);
  if(!*reinterpret_cast<const unsigned long long*>(p)||!RoleText730(*reinterpret_cast<const RoleString730*>(p+8))||
     (inventory!=2&&inventory!=3)||!count)return LoadoutResult1020::InvalidInput;
  for(int j=0;j<i;++j)if(*reinterpret_cast<const unsigned long long*>(input->items.data+j*0x188)==*reinterpret_cast<const unsigned long long*>(p))return LoadoutResult1020::InvalidInput;
 }
 // A read-only borrowed view, NEVER destroyed as an owner. Native645F180 in
 // existing730 constructs an owning clone of every field/array before mutation.
 RoleAccount730 borrowed;
 for(unsigned i=0;i<sizeof(borrowed);++i)borrowed.bytes[i]=current->bytes[i];
 *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0xe8)=input->items;
 *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0xf8)=input->perks;
 *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0x108)=input->skills;
 *reinterpret_cast<RoleU32*>(borrowed.bytes+0xd8)=input->gender;
 auto result=DndSelectedRole730(true,true,session,&borrowed,profile,api);
 if(identityResult)*identityResult=result;
 if(result!=RoleResult730::SubmittedAndReadBack)return LoadoutResult1020::IdentityRejected;
 auto refreshed=api->findAccountMap(reinterpret_cast<void*>(reinterpret_cast<unsigned long long>(session)+0x378),&profile->account);
 if(!refreshed||*reinterpret_cast<const RoleU32*>(refreshed->bytes+0xd8)!=input->gender)return LoadoutResult1020::ArraysNotObserved;
 return LoadoutSame1020(*reinterpret_cast<const RoleArray1020*>(refreshed->bytes+0xe8),input->items,true)&&
  LoadoutSame1020(*reinterpret_cast<const RoleArray1020*>(refreshed->bytes+0xf8),input->perks,false)&&
  LoadoutSame1020(*reinterpret_cast<const RoleArray1020*>(refreshed->bytes+0x108),input->skills,false)?LoadoutResult1020::SubmittedArraysReadBack:LoadoutResult1020::ArraysNotObserved;
}
// Called ONLY inside the existing synchronous6A650A0 manager mutation callback,
// after the same-key/current-record contract has been verified by850.
// 841 proves the per-element destructors used by the native270/280 assignments.
struct RoleUserArrayApi1020 {void (*destroyPerks)(void*,int);void (*destroySkills)(void*,int);};
static bool DndUserLoadoutArrays1020(bool callerContractVerified,void* record,
 const RoleAccount730* selected,const RoleNative730* api,const RoleUserArrayApi1020* arrays){
 if(!callerContractVerified||!record||!selected||!api||!api->copyAccount||!api->destroyAccount||!api->freeStringData||!arrays||!arrays->destroyPerks||!arrays->destroySkills)return false;
 auto p=static_cast<unsigned char*>(record);
 auto sourcePerks=reinterpret_cast<const RoleArray1020*>(selected->bytes+0xf8),sourceSkills=reinterpret_cast<const RoleArray1020*>(selected->bytes+0x108);
 if(!LoadoutArray1020(*sourcePerks,6)||!LoadoutArray1020(*sourceSkills,6))return false;
 for(int o=0x270;o<=0x280;o+=0x10)if(!LoadoutArray1020(*reinterpret_cast<RoleArray1020*>(p+o),64))return false;
 RoleAccount730 owned;api->copyAccount(&owned,selected);
 for(int i=0;i<2;++i){
  auto dst=reinterpret_cast<RoleArray1020*>(p+0x270+i*0x10),src=reinterpret_cast<RoleArray1020*>(owned.bytes+0xf8+i*0x10);
  auto destroy=i?arrays->destroySkills:arrays->destroyPerks;
  destroy(const_cast<unsigned char*>(dst->data),dst->count);
  if(dst->data)api->freeStringData(const_cast<unsigned char*>(dst->data));
  *dst=*src;*src={}; // Transfer exactly one owning clone; leave source account intact.
 }
 api->destroyAccount(&owned);
 return LoadoutSame1020(*reinterpret_cast<RoleArray1020*>(p+0x270),*sourcePerks,false)&&LoadoutSame1020(*reinterpret_cast<RoleArray1020*>(p+0x280),*sourceSkills,false);
}

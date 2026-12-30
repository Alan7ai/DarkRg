#pragma once
// 1122/1294-1299: original inventory path constructs1F0, converts188 with
// 6714DF0, consumes synchronously, then destroys with60461F0. V2 batch API
// 64AA020 consumes the same1F0 stride. No hand-built FNames or resource metadata.
struct NativeItemDataApi1300 {
 void* (*allocate)(unsigned long long,unsigned);
 void (*free)(void*);
 void (*construct)(void*); //635A2F0: zero1F0 + original6043730
 void* (*convert)(void*,const void*); //6714DF0: owning destination, borrowed188
 void (*destroy)(void*,int); //603F5A0: member destruction, storage separate
};
enum class ItemDataResult1300:unsigned {InvalidInput,AllocationRejected,ConversionRejected,Converted};
static void DestroyItemData1300(RoleArray1020* a,const NativeItemDataApi1300* api){
 if(a->data){api->destroy(const_cast<unsigned char*>(a->data),a->count);api->free(const_cast<unsigned char*>(a->data));}*a={};
}
static ItemDataResult1300 ConvertItemData1300(const RoleArray1020* old,unsigned inventory,
 const NativeItemDataApi1300* api,RoleArray1020* output){
 if(!old||!api||!output||output->data||output->count||output->capacity||
    !api->allocate||!api->free||!api->construct||!api->convert||!api->destroy||
    (inventory!=2&&inventory!=3)||old->count<0||old->count>64||old->capacity<old->count||old->capacity>4096||
    (old->count&&!old->data))return ItemDataResult1300::InvalidInput;
 unsigned count=0;
 for(int i=0;i<old->count;++i){auto p=old->data+i*0x188;
  auto inv=*reinterpret_cast<const RoleU32*>(p+0x18);
  if((inv!=2&&inv!=3)||!*reinterpret_cast<const RoleU64*>(p)||
     !*reinterpret_cast<const RoleU32*>(p+0x20)||!RoleText730(*reinterpret_cast<const RoleString730*>(p+8)))return ItemDataResult1300::InvalidInput;
  for(int j=0;j<i;++j)if(*reinterpret_cast<const RoleU64*>(old->data+j*0x188)==*reinterpret_cast<const RoleU64*>(p))return ItemDataResult1300::InvalidInput;
  if(inv==inventory)++count;
 }
 // A present, legally empty inventory stays empty; never substitute defaults.
 if(!count)return ItemDataResult1300::Converted;
 auto data=static_cast<unsigned char*>(api->allocate(count*0x1f0,8));
 if(!data)return ItemDataResult1300::AllocationRejected;
 *output={data,0,static_cast<int>(count)};
 for(int i=0;i<old->count;++i){auto src=old->data+i*0x188;
  if(*reinterpret_cast<const RoleU32*>(src+0x18)!=inventory)continue;
  auto dst=data+output->count*0x1f0;api->construct(dst);++output->count;
  auto returned=api->convert(dst,src);
  // Only documented scalar fields and the native primary-asset-id are checked.
  // Metadata validity/equipment creation is a separate native business result.
  bool same=returned==dst&&*reinterpret_cast<const RoleU64*>(dst)==*reinterpret_cast<const RoleU64*>(src)&&
   *reinterpret_cast<const RoleU64*>(dst+8)&&*reinterpret_cast<const RoleU64*>(dst+0x10);
  for(int o=0x18;o<=0x28;o+=4)if(*reinterpret_cast<const RoleU32*>(dst+o)!=*reinterpret_cast<const RoleU32*>(src+o))same=false;
  if(!same){DestroyItemData1300(output,api);return ItemDataResult1300::ConversionRejected;}
 }
 return ItemDataResult1300::Converted;
}

#pragma once
// Bounded native44 body -> native AccountDataItem array. All objects are built,
// parsed, copied and destroyed by existing game functions; no protobuf layouts
// are fabricated. Contracts:252/253; native item constructor:1024-1026.
struct NativeItemsApi1027 {
 void (*constructMessage)(void*,void*,bool); //6F72450, null arena, external20byte storage
 void (*constructStream)(void*,const void*,int,int); //A2F0C70,32byte borrowed stream
 bool (*parse)(void*,void*); //A2E4380; its success result is mandatory
 void (*destroyMessage)(void*,unsigned); //6F69870,flags0:do not free external storage
 void* (*allocate)(unsigned long long,unsigned); //1563BF0,size,alignment8
 void (*free)(void*); //1559A70
 void (*constructItem)(void*); //603B390:zero188 then native6041EF0
 void* (*convertItem)(void*,void*,const void*); //6946150,working,sret,native protobuf SItem
 void (*destroyItems)(void*,int); //603EA30 destroys members only; backing storage separate
};
enum class NativeItemsResult1027:unsigned {InvalidContract,ParseRejected,BusinessRejected,CountRejected,AllocationRejected,Converted};
static void DestroyNativeItems1027(RoleArray1020* a,const NativeItemsApi1027* api){
 if(a->data){api->destroyItems(const_cast<unsigned char*>(a->data),a->count);api->free(const_cast<unsigned char*>(a->data));}*a={};
}
static NativeItemsResult1027 ConvertNativeItems1027(const unsigned char* wire,unsigned bytes,unsigned expectedCount,
 const NativeItemsApi1027* api,RoleArray1020* output){
 if(!wire||!bytes||bytes>32768||expectedCount>64||!output||output->data||output->count||output->capacity||!api||
 !api->constructMessage||!api->constructStream||!api->parse||!api->destroyMessage||!api->allocate||!api->free||!api->constructItem||!api->convertItem||!api->destroyItems)return NativeItemsResult1027::InvalidContract;
 alignas(8) unsigned char message[32],stream[32];
 api->constructMessage(message,nullptr,false);api->constructStream(stream,wire,int(bytes),-1);
 NativeItemsResult1027 result=NativeItemsResult1027::ParseRejected;
 if(api->parse(message,stream)){
  auto proto=*reinterpret_cast<const unsigned char* const*>(message+0x10);
  if(*reinterpret_cast<const unsigned*>(message+0x18)!=1||!proto)result=NativeItemsResult1027::BusinessRejected;
  else{
   int count=*reinterpret_cast<const int*>(proto+0x18);auto repeated=*reinterpret_cast<const unsigned char* const*>(proto+0x20);
   if(count<0||unsigned(count)!=expectedCount||count>64||(count&&!repeated))result=NativeItemsResult1027::CountRejected;
   else{
    auto values=count?reinterpret_cast<const void* const*>(repeated+8):nullptr;bool valid=true;
    for(int i=0;i<count;++i)if(!values[i])valid=false;
    if(!valid)result=NativeItemsResult1027::CountRejected;
    else if(!count)result=NativeItemsResult1027::Converted; // Present, legal empty inventory.
    else{
     auto data=static_cast<unsigned char*>(api->allocate(unsigned(count)*0x188,8));
     if(!data)result=NativeItemsResult1027::AllocationRejected;
     else{
      *output={data,0,count};
      for(int i=0;i<count;++i){
       alignas(8) unsigned char working[0x188];api->constructItem(working);
       // The reviewed converter constructs the sret owning copy and returns it;
       // successful construction is the native function's contract, no fabricated
       // success flag or independent manual metadata initialization.
       api->convertItem(working,data+i*0x188,values[i]);++output->count;
       api->destroyItems(working,1);
      }
      result=NativeItemsResult1027::Converted;
     }
    }
   }
  }
 }
 api->destroyMessage(message,0);return result;
}

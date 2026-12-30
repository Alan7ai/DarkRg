#pragma once
// Existing6A4BC70 item subpath reproduced through its native operations only:
// native item ownership,6A5D010 per-item bookkeeping, native408 UID map.
// Exact source/data offsets and ABI arguments:841 linesBE52..BFA4.
struct RoleUserItemsApi1029 {
 void (*destroyItems)(void*,int); //603EA30
 void (*recordItem)(void*,void*); //6A5D010(record,item);1030 shows UID/record+4C0 branch, not proven metadata resolver
 void (*resetUidMap)(void*,int); //6A4E8B0(record+408,itemCount)
 void* (*allocateUidNode)(void*,void*); //17636D0(map,sret {index,padding,node}); native16byte node
 bool (*findUid)(void*,unsigned,const void*,const int*,void*); //1FF7FB0(...,0)
 void (*insertUid)(void*,unsigned,const void*,int); //1FF5230
};
static bool DndUserLoadoutItems1029(bool callerContractVerified,void* record,const RoleAccount730* selected,
 const RoleNative730* api,const RoleUserItemsApi1029* items){
 if(!callerContractVerified||!record||!selected||!api||!api->copyAccount||!api->destroyAccount||!api->freeStringData||!items||
 !items->destroyItems||!items->recordItem||!items->resetUidMap||!items->allocateUidNode||!items->findUid||!items->insertUid)return false;
 auto p=static_cast<unsigned char*>(record);auto dst=reinterpret_cast<RoleArray1020*>(p+0x260);
 auto source=reinterpret_cast<const RoleArray1020*>(selected->bytes+0xe8);
 if(!LoadoutArray1020(*dst,64)||!LoadoutArray1020(*source,64))return false;
 RoleAccount730 owned;api->copyAccount(&owned,selected);auto src=reinterpret_cast<RoleArray1020*>(owned.bytes+0xe8);
 items->destroyItems(const_cast<unsigned char*>(dst->data),dst->count);if(dst->data)api->freeStringData(const_cast<unsigned char*>(dst->data));
 *dst=*src;*src={};api->destroyAccount(&owned);
 for(int i=0;i<dst->count;++i)items->recordItem(record,const_cast<unsigned char*>(dst->data)+i*0x188);
 items->resetUidMap(p+0x408,dst->count);
 for(int i=0;i<dst->count;++i){auto item=dst->data+i*0x188;auto uid=*reinterpret_cast<const unsigned long long*>(item);unsigned hash=unsigned(uid)+unsigned(uid>>32)*23u;
  // 841/1075: find/insert receive a map-owned16byte node, NEVER the item.
  // insert writes node+8/+C; aliasing item would corrupt its owning FString.
  struct NodeResult {int index,padding;unsigned char* node;};NodeResult node{};
  items->allocateUidNode(p+0x408,&node);if(!node.node)return false;
  *reinterpret_cast<unsigned long long*>(node.node)=uid;
  *reinterpret_cast<int*>(node.node+8)=-1;
  int index=node.index;if(!items->findUid(p+0x408,hash,node.node,&index,nullptr))items->insertUid(p+0x408,hash,node.node,index);
 }
 return LoadoutSame1020(*dst,*source,true);
}


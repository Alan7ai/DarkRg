#include "PrepareCurrentInput524.cpp"
#include "SingleModuleSlot595.cpp"
// One module is a bounded causal diagnostic, never a normal random layout.
// Private record57600..57680 is disjoint from all inherited records571.
struct alignas(8) SingleModuleRecord597 {
 U64 enable,nonce,attempts,status,mode,state,module,thread;
 U64 generationBefore,generationAfter,slotsBefore,slotsAfter;
 U64 moduleTypeName,moduleObjectName,consumerReturned,sequence;
};
extern "C" U8 DndPrepareSingleModule597(U64 mode,U64 base,PrepareInput524* current) {
 U8 originalResult=DndPrepareCurrentInput524(mode,base,current);
 auto r=reinterpret_cast<SingleModuleRecord597*>(base+0x10a57600);
 if(r->enable!=1 || !r->nonce || r->nonce!=current->nonce || __atomic_fetch_add(&r->attempts,1ull,__ATOMIC_SEQ_CST)!=0)return originalResult;
 ++r->sequence;r->mode=mode;r->thread=current->thread;r->status=1;
 if(current->status!=108 || !current->submitted || originalResult!=1 || current->mode!=mode || current->priorMode!=mode || current->thread!=current->expectedThread){r->status=2;++r->sequence;return originalResult;}
 U64 gs=current->state;r->state=gs;
 if(!LiveObject(base,gs) || Q(mode,0x600)!=gs || Q(current->world,0x1b0)!=gs || Q(current->world,0x1a8)!=mode || At(gs)[0x168]!=3 || At(gs)[0x378]!=6 || Q(gs,0x740)!=current->resource){r->status=3;++r->sequence;return originalResult;}
 r->generationBefore=D(gs,0xb48);r->slotsBefore=D(gs,0xbc0);
 auto destination=reinterpret_cast<NativeSlotArray595*>(gs+0xbb8);
 // Zero storage, not just zero Count: never overwrite retained native capacity.
 if(destination->data || destination->count || destination->capacity || Q(gs,0xb58) || Q(gs,0xb60) || Q(gs,0xb78) || Q(gs,0xb80)) {r->status=4;++r->sequence;return originalResult;}
 if(D(current->resource,0xec)!=5 || At(current->resource)[0xf0]!=4){r->status=5;++r->sequence;return originalResult;}
 using Name=void (*)(void*,U32,const unsigned short*,U32);
 using Resolve=U64 (*)(void*,const void*);
 const unsigned short type[]={'D','u','n','g','e','o','n','M','o','d','u','l','e','D','a','t','a',0};
 const unsigned short id[]={'I','d','_','D','u','n','g','e','o','n','M','o','d','u','l','e','_','C','a','v','e','_','R','o','o','m','s',0};
 auto name=reinterpret_cast<Name>(base+0x16bfc70);
 name(&r->moduleTypeName,U32(sizeof(type)/sizeof(type[0])-1),type,1);
 name(&r->moduleObjectName,U32(sizeof(id)/sizeof(id[0])-1),id,1);
 U64 module=reinterpret_cast<Resolve>(base+0x6963e30)(At(current->manager),&r->moduleTypeName);r->module=module;
 if(!LiveObject(base,module) || Q(module,0x10)!=Q(base+0xe423d90) || Q(module,0x18)!=r->moduleObjectName || Q(module,0x38)!=r->moduleTypeName){r->status=6;++r->sequence;return originalResult;}
 //233 exact module descriptors: ModuleType78, Size(IntPoint)7C.
 if(At(module)[0x78]!=4 || D(module,0x7c)!=1 || D(module,0x80)!=1){r->status=10;++r->sequence;return originalResult;}
 NativeSlotArray595 temporary={};
 auto built=DndPrepareSingleModuleSlot595(true,true,At(module),5,0,0,At(base)[0xe2330d8]!=0,&temporary,
  reinterpret_cast<SlotInit595>(base+0x6163c30),reinterpret_cast<SlotCopy595>(base+0x6163c60),reinterpret_cast<SlotResize595>(base+0x14e5a00),reinterpret_cast<SlotFree595>(base+0x1559a70),reinterpret_cast<SlotReference595>(base+0x1957820));
 if(built!=SlotResult595::Prepared){r->status=100+U32(built);++r->sequence;return originalResult;}
 if(Q(mode,0x600)!=gs || At(gs)[0x378]!=6 || destination->data || destination->count || destination->capacity || D(gs,0xb48)!=r->generationBefore){reinterpret_cast<SlotFree595>(base+0x1559a70)(temporary.data);r->status=7;++r->sequence;return originalResult;}
 // Transfer the newly allocated native array to its reflected GS owner. Input
 // dimensions come from the verified NormalTrio asset, not a ready/spawn field.
 auto dimensions=reinterpret_cast<U32*>(gs+0x984);dimensions[0]=D(current->resource,0xec);dimensions[1]=dimensions[0];
 *destination=temporary;temporary={};r->status=8;
 // Original239 call uses RCX=GS and RDX=independent old24-byte-slot array.
 NativeSlotArray595 oldSlots={};
 using Consume=void (*)(void*,const NativeSlotArray595*);
 reinterpret_cast<Consume>(base+0x668c780)(At(gs),&oldSlots);
 r->consumerReturned=1;r->generationAfter=D(gs,0xb48);r->slotsAfter=D(gs,0xbc0);r->status=9;++r->sequence;
 // Never rewrite the original predicate result or any native phase/ready value.
 return originalResult;
}

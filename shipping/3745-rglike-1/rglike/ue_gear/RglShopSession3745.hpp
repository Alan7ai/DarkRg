#pragma once
#include "BoothPolicy3745.hpp"

// The local authority is also the local UI owner. The original merchant
// interaction normally hands off a selected target and a replicated snapshot
// to that UI owner. Keep the actual offers, purchase rules and inventory in
// the game's own merchant component. Sale submission is isolated in MarketSale3745.hpp.
namespace dnd::rglike::booth {
using portal_round::Address;
using portal_round::Name;
using portal_round::Intern;
using portal_round::Read;

struct SoftPath {
    Address weak;
    Name package,asset;
    const char* sub;
    int count,capacity;
};
struct List { Address data; int count,capacity; };
static_assert(sizeof(SoftPath)==40 && sizeof(List)==16 && sizeof(Lease)==12);

template<class Method>
static inline Method fn(Address image,unsigned offset) { return reinterpret_cast<Method>(image+offset); }

template<unsigned N>
static inline __attribute__((always_inline)) bool named(Address image,Address object,const char16_t (&name)[N]) {
    if (!SnapshotLive3031(image,object)) return false;
    const auto cls=Read<Address>(object,0x10);
    return cls && Read<Name>(cls,0x18)==Intern(image,name);
}

static inline __attribute__((always_inline)) Name existingName(Address image,Text text) {
    char16_t name[256];
    if (text.empty() || text.size()>=256) return 0;
    for (unsigned i=0;i<text.size();++i) name[i]=static_cast<unsigned char>(text[i]);
    name[text.size()]=0;
    Name found=0;
    fn<void (*)(Name*,unsigned,const char16_t*,unsigned)>(image,0x16bfc70)(&found,static_cast<unsigned>(text.size()),name,0);
    return found;
}

static inline __attribute__((always_inline)) Address resident(Address image,SoftPath& ref) {
    if (!ref.package || !ref.asset) return 0;
    // FSoftObjectPtr::Get, never a load. The temporary path borrows the
    // null-terminated ASCII string of this synchronous Events row.
    return fn<Address (*)(Address)>(image,0x1871250)(reinterpret_cast<Address>(&ref));
}

static inline __attribute__((always_inline)) Address station(const LocalBackpackContext3745& user,ActorPath path,unsigned& generation) {
    const Address image=user.image;
    const int units=static_cast<int>(path.sub.size())+1;
    SoftPath ref{0,existingName(image,path.package),existingName(image,path.asset),path.sub.data(),units,units};
    const auto npc=resident(image,ref);
    if (!named(image,npc,u"BP_GoblinSmuggler_C") || !SnapshotIsA3031(image,npc,0x6220d70) ||
        Read<unsigned char>(npc,0x168)!=3 || !SnapshotLive3031(image,npc,&generation) ||
        fn<Address (*)(Address)>(image,0x63e1d70)(npc)!=user.world) return 0;
    return npc;
}

// The same owner-filtered inventory-page listener used by the courier. A
// recycled page without a live local merchant component must not be activated.
static inline __attribute__((always_inline)) Address currentPage(Address image,Address controller) {
    const auto owner=fn<Address (*)(Address)>(image,0x68267d0)(controller);
    if (!owner || Read<Address>(owner,0xa8)!=controller) return 0;
    const auto list=Read<List>(owner,0xf0);
    if (!list.data || list.count<1 || list.count>list.capacity || list.count>1024) return 0;
    for (int i=list.count;i-->0;) {
        const auto entry=list.data+static_cast<Address>(i)*16;
        const auto listener=Read<Address>(entry,0);
        if (!listener || !Read<int>(entry,8) || Read<Address>(listener,0)!=image+0xc1d1c30 ||
            Read<Address>(listener,0x20)!=image+0x6b19ac0 || Read<int>(listener,0x28)!=0) continue;
        const auto page=fn<Address (*)(Address)>(image,0x18d93b0)(listener+0x18);
        if (!named(image,page,u"WB_IngameInventoryPage_C")) continue;
        const auto table=Read<Address>(page,0);
        if (!table) continue;
        const auto getOwner=Read<Address (*)(Address)>(table,0x2c8);
        if (getOwner && getOwner(page)==controller && named(image,Read<Address>(page,0x598),u"WB_GoblinSmuggler_C"))
            return page;
    }
    return 0;
}

struct Shelf {
    Address rows[Limit];
    int count;
};

static inline __attribute__((always_inline)) bool shelf(Address image,Shelf& out) {
    SoftPath path{0,Intern(image,u"/Game/DungeonCrawler/Data/Generated/V2/InGameMerchant/InGameMerchantSchedule/Id_InGameMerchantSchedule_GoblinSmuggler_Crypts_N"),
                  Intern(image,u"Id_InGameMerchantSchedule_GoblinSmuggler_Crypts_N"),nullptr,0,0};
    const auto schedule=resident(image,path);
    if (!SnapshotLive3031(image,schedule) || Read<Name>(schedule,0x18)!=path.asset) return false;
    const auto sources=Read<List>(schedule,0x90);
    if (!sources.data || sources.count!=Supplies || sources.count>sources.capacity) return false;
    const Name gold=Intern(image,u"Id_Item_GoldCoins");
    int buys=0;
    out.count=sources.count;
    for (int i=0;i<sources.count;++i) {
        auto ref=Read<SoftPath>(sources.data,i*sizeof(SoftPath));
        if (ref.count || !ref.asset) return false;
        const auto asset=resident(image,ref);
        if (!named(image,asset,u"DCInGameMerchantStockBuyDataAsset") || ref.asset!=Read<Name>(asset,0x18)) return false;
        const auto list=Read<List>(asset,0x68);
        if (!list.data || list.count!=1 || list.capacity<1) return false;
        const auto row=list.data;
        const auto& give=Read<SoftPath>(row,8);
        const auto& take=Read<SoftPath>(row,0x40);
        const auto uid=Read<std::uint64_t>(row,0);
        if (!give.package || !give.asset || !take.package || !take.asset || give.count || take.count ||
            !validRow(uid,Read<int>(row,0x30),Read<int>(row,0x34),Read<int>(row,0x38),Read<int>(row,0x68),
                      give.asset==gold,take.asset==gold)) return false;
        for (int j=0;j<i;++j) if (Read<std::uint64_t>(out.rows[j],0)==uid) return false;
        buys+=take.asset==gold;
        out.rows[i]=row;
    }
    return buys==Supplies;
}

constexpr unsigned OfferBytes=0x258;
static inline __attribute__((always_inline)) bool samePath(const SoftPath& a,const SoftPath& b) {
    return !a.count && !b.count && a.asset==b.asset && a.package==b.package;
}
static inline __attribute__((always_inline)) bool matches(const List& offers,const Shelf& expected) {
    if (!offers.data || offers.count!=expected.count || offers.count>offers.capacity) return false;
    for (int i=0;i<expected.count;++i) {
        const auto row=expected.rows[i];
        bool found=false;
        for (int j=0;j<offers.count;++j) {
            const auto offer=offers.data+j*OfferBytes;
            if (Read<std::uint64_t>(offer,0)!=Read<std::uint64_t>(row,0)) continue;
            if (!samePath(Read<SoftPath>(offer,8),Read<SoftPath>(row,8)) ||
                !samePath(Read<SoftPath>(offer,0x38),Read<SoftPath>(row,0x40)) ||
                Read<int>(offer,0x30)!=Read<int>(row,0x30) || Read<int>(offer,0x60)!=Read<int>(row,0x68) ||
                Read<int>(offer,0x34)<0 || Read<int>(offer,0x34)>Read<int>(row,0x38)) return false;
            found=true;
            break;
        }
        if (!found) return false;
    }
    return true;
}

// The initial purchase list and the single confirmed trade share exactly
// the same native row construction and ownership rules.
static inline __attribute__((always_inline)) Text makeList(Address image,const Shelf& expected,List& fresh) {
    if (expected.count<1 || expected.count>Limit) return "offer-shape";
    const auto memory=NativeItems1031(image);
    const auto total=static_cast<std::size_t>(expected.count)*OfferBytes;
    auto* block=static_cast<unsigned char*>(memory.allocate(total,8));
    if (!block) return "offer-alloc";
    for (std::size_t i=0;i<total;++i) block[i]=0;
    for (int i=0;i<expected.count;++i) {
        const auto row=expected.rows[i];
        const auto next=reinterpret_cast<Address>(block+i*OfferBytes);
        *reinterpret_cast<std::uint64_t*>(next)=Read<std::uint64_t>(row,0);
        // Only top-level soft references are allowed. Do not borrow any
        // owned string storage from an asset, or copy a weak serial cache.
        const auto& item=Read<SoftPath>(row,8);
        const auto& cost=Read<SoftPath>(row,0x40);
        *reinterpret_cast<SoftPath*>(next+8)={0,item.package,item.asset,nullptr,0,0};
        *reinterpret_cast<int*>(next+0x30)=Read<int>(row,0x30);
        *reinterpret_cast<int*>(next+0x34)=Read<int>(row,0x38);
        *reinterpret_cast<SoftPath*>(next+0x38)={0,cost.package,cost.asset,nullptr,0,0};
        *reinterpret_cast<int*>(next+0x60)=Read<int>(row,0x68);
        fn<void (*)(Address)>(image,0x6043730)(next+0x68);
    }
    fresh=List{reinterpret_cast<Address>(block),expected.count,expected.count};
    const auto destroy=fn<void (*)(Address,int)>(image,0x61b2b70);
    if (!matches(fresh,expected)) {
        destroy(fresh.data,fresh.count);
        memory.free(block);
        return "offer-rows";
    }
    return {};
}

static inline __attribute__((always_inline)) void freeList(Address image,List rows) {
    if (rows.count) fn<void (*)(Address,int)>(image,0x61b2b70)(rows.data,rows.count);
    if (rows.data) NativeItems1031(image).free(reinterpret_cast<void*>(rows.data));
}

// For the local, cooked one-entry stock assets the stock registry may have no
// server-side ID. Fill an uninitialised station from that resident schedule,
// only on the first visit to this exact actor. Reopening must retain stock.
static inline __attribute__((always_inline)) Text initOffers(Address image,Address npc,const Shelf& expected,bool first) {
    const auto getOffers=fn<Address (*)(Address)>(image,0x67cacd0);
    const auto source=getOffers(npc);
    if (source!=npc+0x1028) return "offer-owner";
    auto& offers=*reinterpret_cast<List*>(source);
    auto& ready=*reinterpret_cast<unsigned char*>(npc+0x1081);
    if (offers.count<0 || offers.count>offers.capacity || offers.capacity>4096 ||
        (offers.capacity>0)!=(offers.data!=0)) return "offer-shape";
    // With no replicated schedule, the lazy getter can return its own
    // empty array without marking it ready. The native refresh looks up
    // this same array again. Publish readiness only with a validated list.
    if (matches(offers,expected)) {
        if (!ready) {
            if (!first) return "offer-stale";
            ready=1;
        }
        return {};
    }
    if (!first) return "offer-stale";
    if (!ready && offers.count) return "offer-partial";
    // The NPC can already hold its ordinary dungeon menu at admission.
    // Replace that menu once, but never reset a partial station catalogue.
    for (int i=0;i<offers.count;++i) {
        const auto uid=Read<std::uint64_t>(offers.data+i*OfferBytes,0);
        if (uid>=374500000 && uid<374510000+Supplies-3) return "offer-partial";
    }
    List fresh{};
    const auto failure=makeList(image,expected,fresh);
    if (!failure.empty()) return failure;
    const auto previous=offers;
    offers=fresh;
    if (!ready) ready=1;
    freeList(image,previous);
    return {};
}

static inline __attribute__((always_inline)) void present(Address image,Address page,Address npc,unsigned char state) {
    // UE's normal notification handler on the current local inventory page.
    fn<void (*)(Address,const unsigned char*,Address)>(image,0x6b19910)(page,&state,npc);
}

// Keep only a monotonically increasing request number and an object identity.
// Never retain UObject pointers or references to any item between messages.
static inline __attribute__((always_inline)) Text handoff(const LocalBackpackContext3745& user,const Selection& action,Lease& lease) {
    const Address image=user.image;
    unsigned generation=0;
    const auto npc=station(user,action.path,generation);
    if (!npc) return "station";
    const auto index=Read<unsigned>(npc,0xc);
    if (!lease.available(index,generation)) return "ownership";
    const auto controller=SnapshotController3112(image,user.pawn);
    if (!controller) return "controller";
    const auto page=currentPage(image,controller);
    if (!page) return "page";
    const auto component=Read<Address>(page,0x5a8);
    const auto panel=Read<Address>(page,0x598);
    if (!SnapshotIsA3031(image,component,0x61ad050) || Read<Address>(component,0xa8)!=controller ||
        !SnapshotLive3031(image,Read<Address>(panel,0x3d0))) return "component";
    auto& target=*reinterpret_cast<Address*>(component+0xf0);
    if (target && target!=npc) return "foreign";
    if (!action.open) {
        // Closing a rejected attempt must not dismiss a different UI, nor
        // consume the open failure diagnostic saved for the current visit.
        if (!lease.matches(index,generation) || target!=npc) return {};
        present(image,page,npc,0);
        if (target==npc) target=0;
        return "closed";
    }
    Shelf expected;
    if (!shelf(image,expected)) return "shelf";
    const auto failure=initOffers(image,npc,expected,!lease.actorSerial);
    if (!failure.empty()) return failure;
    if (target && target!=npc) return "changed";
    // Only select the merchant. Refresh uses the game's real per-player
    // rules to populate target data, rolled display items and revision.
    lease.actorIndex=index;
    lease.actorSerial=generation;
    const auto revision=Read<unsigned char>(component,0x150);
    target=npc;
    fn<void (*)(Address)>(image,0x67d9ea0)(component);
    if (target!=npc || Read<unsigned char>(component,0x150)==revision ||
        !matches(Read<List>(component,0xf8),expected)) {
        if (target==npc) target=0;
        return "refresh";
    }
    present(image,page,npc,2);
    if (target!=npc || Read<Address>(panel,0x3c0)!=component) {
        if (target==npc) {
            present(image,page,npc,0);
            if (target==npc) target=0;
        }
        return "panel";
    }
    return "bound";
}
} // namespace dnd::rglike::booth

#include "MarketSale3745.hpp"

namespace dnd::rglike::save_bridge3745 {
static inline __attribute__((always_inline)) void acceptBooth(RoleU64 image,const RoleArray1020& saved,const char (&match)[33]) {
    Text request[9];
    SaveEventHeader header{};
    if (!readSaveEvents(saved.data,saved.count,request,9,&header) || request[0]!=booth::Request ||
        request[1]!=match || !RglCarryBound3745(image)) return;
    LocalBackpackContext3745 context{};
    if (!activeSource(image,request[1],request[2],context)) return;
    const auto slots=platformSlots(image);
    if (!slots.system) return;
    const auto memory=NativeItems1031(image);
    SaveBuffer deck(memory);
    if (!slots.load(u"DNDRglPlan3745",deck)) return;
    auto* storage=memory.allocate(sizeof(StageWorkspace),alignof(StageWorkspace));
    if (!storage) return;
    WorkspaceOwner<StageWorkspace> owner{memory.free,new (storage) StageWorkspace};
    auto& temp=*owner.state;
    if (!readSaveEvents(deck.bytes.data,deck.bytes.count,temp.deck,DeckSize)) return;
    auto& state=dnd_round3701::LayoutState(image).gradeSealDigest;
    static_assert(sizeof(state)>=4+sizeof(booth::Lease));
    booth::Lease lease{};
    // [0:2] belongs to the active room. The remaining bytes are unused
    // only in this RGL match. Ordinary 3745 never enters this branch.
    auto* bytes=reinterpret_cast<unsigned char*>(&lease);
    for (unsigned i=0;i<sizeof(lease);++i) bytes[i]=state[4+i];
    const auto selection=booth::admit(request,temp.deck,state[0],lease.serial);
    if (!selection.valid() || state[3]) return;
    if (state[2]!=selection.stage) lease.actorSerial=0;
    state[3]=1;
    lease.serial=selection.serial;
    booth::Answer answer;
    const auto result=(request[6]=="open" || request[6]=="close")
        ?booth::handoff(context,selection,lease)
        :booth::market(context,selection,lease,booth::order(request[6]),answer);
    state[2]=static_cast<unsigned char>(selection.stage);
    for (unsigned i=0;i<sizeof(lease);++i) state[4+i]=bytes[i];
    state[3]=0;
    if (result.empty()) return;
    char16_t slot[64];
    composeSlot(slot,u"DNDRglBoothAck3745_",match);
    const auto size=buildGearReceipt(saved.data,saved.count,header,request,result,temp.receipt,sizeof(temp.receipt),booth::Receipt);
    if (!size) return;
    const RoleArray1020 out{temp.receipt,static_cast<int>(size),static_cast<int>(size)};
    slots.save(slot,out);
}
} // namespace dnd::rglike::save_bridge3745

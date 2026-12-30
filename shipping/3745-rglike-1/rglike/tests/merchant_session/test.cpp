// The production supply parser, offer initialiser and page state machine are
// compiled against this neutral fixture. There are no engine headers or real
// players, and changing stock below only simulates the result of a trade.
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <new>
#include <string_view>
#include <string>
#include <vector>
#include "BoothPolicy3745.hpp"
#include "SaveEvents.hpp"

namespace dnd::rglike::booth {
using Address=std::uintptr_t;
using Name=std::uint64_t;
#include "types.inc"
struct LocalBackpackContext3745 { Address image,pawn,world; unsigned scope=1; };
struct Source { std::uint64_t uid; Name item; int amount,rate,stock; Name cost; int required,maximum; };
constexpr Source data[]={
#include "catalog.inc"
};
constexpr int count=sizeof(data)/sizeof(data[0]);
static_assert(count==2222);

struct alignas(16) Asset { unsigned char bytes[0x80]; };
static Asset definitions[Limit],transactions[Limit];
static SoftPath refs[Limit];
alignas(16) static std::array<unsigned char,0x1100> npcBytes;
alignas(16) static std::array<unsigned char,0x600> pageBytes;
alignas(16) static std::array<unsigned char,0x420> panelBytes;
alignas(16) static std::array<unsigned char,0x200> compBytes;
alignas(16) static std::array<unsigned char,0xb0> stockBytes;
static const Address npc=reinterpret_cast<Address>(npcBytes.data());
static const Address page=reinterpret_cast<Address>(pageBytes.data());
static const Address panel=reinterpret_cast<Address>(panelBytes.data());
static const Address component=reinterpret_cast<Address>(compBytes.data());
static const Address schedule=reinterpret_cast<Address>(stockBytes.data());
constexpr Address controller=40, tile=41;
static int created,freed,shown,closed,refreshed;
static bool nativeReady=true,allowBinding=true,allowRefresh=true,allowPanel=true;
static bool foreignList,corruptRow;
static int lookups,uncached;
static bool canAllocate=true,hasActor=true,hasPage=true;
static unsigned serial=123;
static constexpr LocalBackpackContext3745 local{1,2,3};

template<class T> static T& at(Address base,unsigned offset=0) {
    return *reinterpret_cast<T*>(base+offset);
}
template<class T> static const T& Read(Address base,unsigned offset) { return at<T>(base,offset); }
static Name Intern(Address,const char16_t* name) {
    return std::u16string_view(name)==u"Id_Item_GoldCoins" ? 1 : 2;
}
static Address resident(Address,SoftPath& path) {
    if (path.asset==2) return schedule;
    if (path.asset>=1000 && path.asset<1000+Limit)
        return reinterpret_cast<Address>(&definitions[path.asset-1000]);
    return 0;
}
static bool named(Address,Address asset,const char16_t* name) {
    return asset && std::u16string_view(name)==u"DCInGameMerchantStockBuyDataAsset";
}
static bool SnapshotLive3031(Address,Address obj) { return obj==schedule || (allowPanel && obj==tile); }
alignas(16) static unsigned char panels[2][0x460],bags[2][0x550],boxBytes[0x150],iconBytes[3][0x20],pairBytes[72];
static int inventoryOwner;
static const Address playerPanel=Address(panels[0]),lootPanel=Address(panels[1]);
static const Address playerBag=Address(bags[0]),lootBag=Address(bags[1]),playerBox=Address(boxBytes);
static const Address icons[]={Address(iconBytes[0]),Address(iconBytes[1]),Address(iconBytes[2])};
static const Address pairs=Address(pairBytes);
static bool SnapshotIsA3031(Address,Address obj,Address type) {
    if (type==0x612a740) return obj==playerPanel || obj==lootPanel;
    if (type==0x6115d40) return obj==playerBag || obj==lootBag;
    if (type==0x6114d10) return obj==playerBox;
    if (type==0x6115c50) return obj==icons[0] || obj==icons[1] || obj==icons[2];
    return obj==component;
}
static Address SnapshotController3112(Address,Address) { return controller; }
static Address currentPage(Address,Address who) { return hasPage && who==controller?page:0; }
static Address station(const LocalBackpackContext3745&,ActorPath,unsigned& out) {
    out=serial;
    return hasActor?npc:0;
}
static List& npcList() { return at<List>(npc,0x1028); }
static unsigned char& ready() { return at<unsigned char>(npc,0x1081); }
static Address mockGetOffers(Address who) {
    assert(who==npc);
    ++lookups;
    if (foreignList) return 0;
    // A station without a server schedule returns its own uninitialised
    // array. Subsequent lookups must respect a published cache.
    if (!ready()) {
        ++uncached;
        if (nativeReady) ready()=1;
    }
    return npc+0x1028;
}
static void mockInitItem(Address object) {
    assert(!at<std::uint64_t>(object));
    at<std::uint64_t>(object)=305;
    if (corruptRow) at<int>(object-0x68,0x60)=0;
    ++created;
}
static void mockDestroy(Address ptr,int n) {
    if (n) assert(ptr!=0);
    freed+=n;
}
static void mockPresent(Address holder,const unsigned char* state,Address object) {
    assert(holder==page && object==npc && (*state==0 || *state==2));
    if (*state==2) ++shown;
    else ++closed;
    at<Address>(panel,0x3c0)=allowBinding && *state==2 ? component:0;
}
static void mockRefresh(Address which) {
    assert(which==component && at<Address>(component,0xf0)==npc);
    ++refreshed;
    if (!allowRefresh) return;
    ++at<unsigned char>(component,0x150);
    // The fixture borrows the list only until the close. No separate purchase.
    const auto source=mockGetOffers(npc);
    if (ready()) at<List>(component,0xf8)=at<List>(source);
}
struct Memory {
    void* allocate(std::size_t len,unsigned) const { return canAllocate?std::malloc(len):nullptr; }
    static void free(void* ptr) { std::free(ptr); }
};
static Memory NativeItems1031(Address) { return {}; }

#include "session.inc"
#include "trade.inc"

static void arrange(int first,int n) {
    arrangeBag();
    assert(n>=0 && n<=Limit-Supplies && first>=Supplies && first+n<=count);
    const int total=Supplies+n;
    at<Name>(schedule,0x18)=2;
    at<List>(schedule,0x90)={reinterpret_cast<Address>(refs),total,total};
    at<unsigned>(npc,0xc)=7;
    at<Address>(component,0xa8)=controller;
    at<Address>(page,0x598)=panel;
    at<Address>(page,0x5a8)=component;
    at<Address>(panel,0x3d0)=tile;
    for(int i=0;i<total;++i) {
        auto& src=data[i<Supplies?i:first+i-Supplies];
        const auto asset=reinterpret_cast<Address>(&definitions[i]);
        const auto row=reinterpret_cast<Address>(&transactions[i]);
        refs[i]={0,900,static_cast<Name>(1000+i),nullptr,0,0};
        at<Name>(asset,0x18)=refs[i].asset;
        at<List>(asset,0x68)={row,1,1};
        at<std::uint64_t>(row)=src.uid;
        at<SoftPath>(row,8)={0,20,src.item,nullptr,0,0};
        at<int>(row,0x30)=src.amount;
        at<int>(row,0x34)=src.rate;
        at<int>(row,0x38)=src.stock;
        at<SoftPath>(row,0x40)={0,20,src.cost,nullptr,0,0};
        at<int>(row,0x68)=src.required;
    }
}
static void release() {
    auto& list=npcList();
    mockDestroy(list.data,list.count);
    std::free(reinterpret_cast<void*>(list.data));
    list={};
    ready()=0;
    at<List>(component,0xf8)={};
    assert(!at<Address>(component,0xf0));
}
static void tests() {
    const auto path=actorPath("/Game/A.A:PersistentLevel.BP_GoblinSmuggler_C_123");
    const Selection open{path,3,4,true},close{path,3,5,false};
    assert(open.valid());
    arrange(Supplies,0);
    Lease lease{};
    hasActor=false;
    assert(handoff(local,open,lease)=="station");
    hasActor=true;
    hasPage=false;
    assert(handoff(local,open,lease)=="page");
    hasPage=true;
    allowPanel=false;
    assert(handoff(local,open,lease)=="component");
    allowPanel=true;
    at<Address>(component,0xf0)=17;
    assert(handoff(local,open,lease)=="foreign" && handoff(local,close,lease)=="foreign");
    assert(at<Address>(component,0xf0)==17 && !created && !refreshed && !shown);
    at<Address>(component,0xf0)=0;
    const auto duplicate=refs[1];
    refs[1]=refs[0];
    assert(handoff(local,open,lease)=="shelf");
    refs[1]=duplicate;
    canAllocate=false;
    assert(handoff(local,open,lease)=="offer-alloc" && !npcList().data);
    canAllocate=true;
    assert(handoff(local,open,lease)=="bound" && at<Address>(component,0xf0)==npc);
    assert(created==Supplies && shown==1 && refreshed==1 && npcList().count==Supplies);
    unsigned stones=0;
    for (int i=0;i<Supplies;++i) {
        const auto offer=npcList().data+i*OfferBytes;
        const auto uid=at<std::uint64_t>(offer);
        if (uid<374510025 || uid>374510029) continue;
        assert(at<int>(offer,0x30)==1 && at<int>(offer,0x60)==50 && at<SoftPath>(offer,0x38).asset==1);
        ++stones;
    }
    assert(stones==5);
    ++serial;
    assert(handoff(local,close,lease)=="ownership" && at<Address>(component,0xf0)==npc);
    --serial;
    assert(handoff(local,close,lease)=="closed" && !at<Address>(component,0xf0));
    assert(closed==1);
    const auto old=npcList().data;
    at<int>(old,0x34)=79;
    assert(handoff(local,open,lease)=="bound" && npcList().data==old && created==Supplies);
    assert(at<int>(old,0x34)==79);
    assert(handoff(local,close,lease)=="closed");
    allowRefresh=false;
    assert(handoff(local,open,lease)=="refresh" && !at<Address>(component,0xf0));
    assert(handoff(local,close,lease).empty());
    allowRefresh=true;
    allowBinding=false;
    assert(handoff(local,open,lease)=="panel" && !at<Address>(component,0xf0));
    assert(handoff(local,close,lease).empty());
    allowBinding=true;
    assert(handoff(local,open,lease)=="bound");
    assert(handoff(local,close,lease)=="closed");
    release();

    // An offline first visit must reach the real refresh + presentation
    // path even when the native getter returned a cold, empty station.
    arrange(Supplies,0);
    lease={};
    nativeReady=false;
    foreignList=true;
    assert(handoff(local,open,lease)=="offer-owner" && !ready());
    foreignList=false;
    npcList()={0,0,8};
    assert(handoff(local,open,lease)=="offer-shape" && !ready());
    npcList()={};
    canAllocate=false;
    assert(handoff(local,open,lease)=="offer-alloc" && !npcList().data && !ready());
    canAllocate=true;
    corruptRow=true;
    assert(handoff(local,open,lease)=="offer-rows" && !npcList().data && !ready());
    assert(!lease.actorSerial && freed==created && !at<Address>(component,0xf0));
    corruptRow=false;
    lookups=uncached=0;
    const int before=created,views=shown;
    assert(handoff(local,open,lease)=="bound");
    assert(ready()==1 && lookups==2 && uncached==1 && shown==views+1);
    assert(npcList().count==Supplies && created==before+Supplies);
    const auto stock=npcList().data;
    assert(at<List>(component,0xf8).data==stock);
    assert(handoff(local,close,lease)=="closed");
    at<int>(stock,0x34)=0;
    at<int>(stock+OfferBytes,0x34)=2;
    assert(handoff(local,open,lease)=="bound" && npcList().data==stock);
    assert(lookups==4 && uncached==1 && created==before+Supplies);
    assert(!at<int>(stock,0x34) && at<int>(stock+OfferBytes,0x34)==2);
    assert(handoff(local,close,lease)=="closed");
    // A broken or expired list during the same visit must not be reseeded.
    --npcList().count;
    assert(handoff(local,open,lease)=="offer-stale" && npcList().data==stock);
    assert(handoff(local,close,lease).empty());
    assert(!at<int>(stock,0x34) && !at<Address>(component,0xf0));
    lease={};
    assert(handoff(local,open,lease)=="offer-partial" && ready() && npcList().data==stock);
    ready()=0;
    assert(handoff(local,open,lease)=="offer-partial" && !ready());
    ++npcList().count;
    assert(handoff(local,open,lease)=="bound" && ready() && npcList().data==stock);
    assert(at<int>(stock,0x34)==0 && created==before+Supplies);
    assert(handoff(local,close,lease)=="closed");
    release();
    nativeReady=true;

    // A genuinely different, preloaded dungeon menu is still replaced once.
    arrange(Supplies,0);
    lease={};
    auto *vanilla=std::calloc(1,OfferBytes);
    assert(vanilla);
    npcList()={reinterpret_cast<Address>(vanilla),1,1};
    at<std::uint64_t>(npcList().data)=800;
    ++created;
    const auto destroyed=freed;
    assert(handoff(local,open,lease)=="bound" && freed==destroyed+1);
    assert(npcList().count==Supplies && handoff(local,close,lease)=="closed");
    release();

    // Every cooked sale recipe is independent of the supplies exposed in the
    // UI. An old mixed shelf cannot enter the new session.
    arrange(Supplies,3);
    lease={};
    assert(handoff(local,open,lease)=="shelf" && !npcList().data);
    arrange(Supplies,0);
    assert(handoff(local,open,lease)=="bound");
    auto& supplyLeft=at<int>(npcList().data,0x34);
    supplyLeft=69;
    const auto permanent=npcList().data;
    auto user=local;
    Answer response{};
    auto run=[&](Text command) {
        return market(user,open,lease,order(command),response);
    };
    for(auto bad:{"pick|","pick|v2_WB_BagItem_C_2|foo","pick|other","quote|01|Id_Item_X",
        "quote|18446744073709551616|Id_Item_A","deal|1|Id_Item_../foo|1|10|374500010",
        "deal|1|Id_Item_Test|1|0|374500014","deal|1|Id_Item_Test|1|10|374500002",
        "deal|1|Id_Item_Test|1|10|374500010|99"}) assert(order(bad).step==Step::Invalid);
    constexpr Text origin="pick|v2_WB_BagItem_C_17";
    // BUG-037: both panels pass the same native type check. The searched
    // character panel is present but cannot supply a player's sale item.
    Text why;
    assert(picked(user,page,"v2_WB_BagItem_C_2147337333",why)==chosen-1);
    assert(picked(user,page,"v2_WB_BagItem_C_2147341297",why)==chosen-2);
    at<Address>(page,0x578)=0;
    assert(run(origin)=="pick-player");
    at<Address>(page,0x578)=lootPanel;
    assert(run(origin)=="pick-bag");
    arrangeBag();
    at<Address>(playerBox,0x140)=local.pawn+1;
    assert(run(origin)=="pick-bag");
    arrangeBag();
    at<Address>(playerBag,0x498)=lootBag;
    assert(run(origin)=="pick-bag");
    arrangeBag();
    assert(run("pick|v2_WB_BagItem_C_999")=="pick-name");
    at<Name>(icons[2],0x18)=iconName(17);
    assert(run(origin)=="pick-duplicate");
    arrangeBag();
    at<Address>(pairs,8)=0;
    assert(run(origin)=="pick-row");
    arrangeBag();
    at<int>(playerBag,0x4b8)=0;
    assert(run(origin)=="pick-map");
    arrangeBag();
    constexpr auto subject="18446744073709551431";
    unsigned stackRequests=0,stackable=0;
    for (recipeAt=Supplies;recipeAt<count;++recipeAt) {
        arrange(recipeAt,1);
        at<List>(schedule,0x90).count=Supplies;
        const auto& source=data[recipeAt];
        const std::string raw(marketNames[recipeAt-Supplies]);
        const std::string term=std::to_string(source.required)+"|"+std::to_string(source.amount)+"|"+std::to_string(source.uid);
        const auto item=std::string(subject)+"|"+raw;
        const auto deal="deal|"+item+"|"+term;
        const auto prev=requests;
        owned=source.required;
        equipped=true;
        assert(run(origin)=="ineligible");
        equipped=false; // newly unequipped gear was not in the opening stock
        assert(run(origin)=="item|"+item);
        assert(run("quote|"+item)=="quote|"+term);
        assert(run("quote|1|"+raw)=="missing");
        assert(run("pick|v2_WB_BagItem_C_19")=="pick-miss");
        assert(run("deal|"+item+"|"+std::to_string(source.required)+"|9999999|"+std::to_string(source.uid))=="changed");
        assert(requests==prev && owned==static_cast<unsigned>(source.required));
        equipped=true;
        assert(run(deal)=="ineligible" && requests==prev);
        equipped=false;
        if (source.required>1) {
            --owned;
            assert(run(deal)=="short" && requests==prev);
            ++owned;
        }
        const auto beforeGold=paid;
        assert(run(deal)=="sold" && requests==prev+1 && !owned && paid==beforeGold+source.amount);
        assert(npcList().data==permanent && npcList().count==Supplies && supplyLeft==69);
        assert(run(deal)=="missing" && requests==prev+1);
        const auto quote="quote|"+item;
        owned=source.maximum+1;
        assert(run(quote)=="ineligible" || owned%source.required!=0);
        if (source.maximum==1) continue;
        ++stackable;
        for (int quantity=1;quantity<=source.maximum;++quantity) {
            owned=quantity;
            if (quantity%source.required) {
                assert(run(quote)=="short");
                continue;
            }
            const unsigned batches=quantity/source.required;
            const unsigned sum=batches*source.amount;
            const auto terms=std::to_string(quantity)+"|"+std::to_string(sum)+"|"+std::to_string(source.uid);
            assert(run(quote)=="quote|"+terms);
            if (batches==1) continue;
            const auto frozen="deal|"+item+"|"+terms;
            const auto p=paid,n=requests;
            assert(run(deal)=="changed" && requests==n);
            owned-=source.required;
            assert(run(frozen)=="changed" && requests==n);
            owned=quantity;
            if (raw=="Id_Item_AntiquatedCoin" && quantity==source.maximum) {
                mode=3;
                assert(run(frozen)=="unknown" && paid==p+source.amount && requests==n+2 && owned==19);
                assert(run(frozen)=="changed" && requests==n+2);
                mode=0;
                stackRequests+=2;
                continue;
            }
            assert(run(frozen)=="sold" && paid==p+sum && !owned && requests==n+batches);
            assert(run(frozen)=="missing" && requests==n+batches);
            assert(npcList().data==permanent && npcList().count==Supplies && supplyLeft==69);
            stackRequests+=batches;
        }
    }
    recipeAt=Supplies;
    arrange(Supplies,1);
    at<List>(schedule,0x90).count=Supplies;
    const auto& source=data[Supplies];
    const auto deal=std::string("deal|")+subject+"|"+std::string(marketNames[0])+"|1|"+std::to_string(source.amount)+"|"+std::to_string(source.uid);
    owned=1;
    mode=1;
    assert(run(deal)=="declined" && owned==1 && supplyLeft==69);
    mode=2;
    assert(run(deal)=="unknown" && !owned && supplyLeft==69);
    owned=2;
    mode=0;
    assert(run(deal)=="ineligible" && owned==2);
    owned=1;
    const auto submitted=requests;
    allowRefresh=false;
    assert(run(deal)=="unknown" && requests==submitted && npcList().data==permanent && owned==1);
    allowRefresh=true;
    assert(handoff(local,close,lease)=="closed" && run(deal)=="closed" && requests==submitted);
    release();
    // Two same-template items, including a hole from another completed sale.
    alignas(8) unsigned char storage[80]{};
    alignas(8) unsigned char entries[24*3]{};
    const auto map=reinterpret_cast<Address>(storage);
    const auto memory=reinterpret_cast<Address>(entries);
    at<List>(map)={memory,3,4};at<int>(map,0x28)=3;at<int>(map,0x2c)=128;at<int>(map,0x34)=1;
    at<unsigned>(map,0x10)=5;
    at<std::uint64_t>(memory,0)=chosen-1;at<Address>(memory,8)=32;
    at<std::uint64_t>(memory,48)=chosen;at<Address>(memory,56)=33;
    auto select=[](Address item){return item==33;};
    assert(selectedKey(map,select,why)==chosen);
    unsigned flags[8]={5};
    at<Address>(map,0x20)=Address(flags);
    at<int>(map,0x2c)=256;
    at<unsigned>(map,0x10)=0;
    assert(selectedKey(map,select,why)==chosen);
    at<Address>(memory,8)=33;
    assert(!selectedKey(map,select,why) && why=="pick-duplicate");
    flags[0]=1;
    assert(!selectedKey(map,select,why) && why=="pick-bits");
    assert(stackable==280 && requests==2191+stackRequests && freed==created);
    std::printf("Collector: %u stackable offers, %u batch requests including partial decline.\n",stackable,stackRequests);
    std::puts("Station fixture passed: 33 purchase rows, 2189 independent sale recipes, exact UID, no refill, declined/unknown outcomes, re-equipping, ephemeral quantities, sparse keys. No client.");

}
} // namespace dnd::rglike::booth

// Fake only the local player and storage boundaries. The request decoder,
// admission, lease, station handoff and receipt encoder are production code.
namespace dnd::rglike::save_bridge3745 {
using namespace booth;
using RoleU64=Address;
struct RoleArray1020 { const unsigned char *data; int count,capacity; };
constexpr unsigned DeckSize=gear_mailbox::DeckLength;
#include "workspace.inc"
static constexpr char matchKey[]="11111111111111111111111111111111";
static bool RglCarryBound3745(Address image) { return image==local.image; }
static bool activeSource(Address,Text match,Text generation,LocalBackpackContext3745& out) {
    out=local;
    return match==matchKey && generation=="2";
}
namespace dnd_round3701 {
struct State { unsigned char gradeSealDigest[32]; };
static State& LayoutState(Address) { static State state{}; return state; }
}
struct SaveBuffer { RoleArray1020 bytes{}; explicit SaveBuffer(Memory) {} };
static std::vector<unsigned char> deckBytes,reply;
static unsigned writes;
struct Slots {
    bool system=true;
    bool load(std::u16string_view name,SaveBuffer& deck) const {
        assert(name==u"DNDRglPlan3745");
        const auto count=static_cast<int>(deckBytes.size());
        deck.bytes={deckBytes.data(),count,count};
        return count>0;
    }
    void save(std::u16string_view name,const RoleArray1020& data) const {
        assert(name==u"DNDRglBoothAck3745_11111111111111111111111111111111");
        reply.assign(data.data,data.data+data.count);
        ++writes;
    }
};
static Slots platformSlots(Address) { return {}; }
} // namespace dnd::rglike::save_bridge3745
#include "dispatch.inc"

namespace dnd::rglike::save_bridge3745 {
static void roundTrip() {
    std::ifstream input("plan.sav",std::ios::binary);
    assert(input);
    deckBytes.assign(std::istreambuf_iterator<char>(input),std::istreambuf_iterator<char>());
    constexpr auto capacity=sizeof(StageWorkspace::receipt);
    struct Trial { int stage,id,size,expected; unsigned char request[capacity],response[capacity]; };
    static constexpr Trial trials[]={
#include "wire.inc"
    };
    nativeReady=false;
    auto& state=dnd_round3701::LayoutState(local.image).gradeSealDigest;
    for (const auto& trial:trials) {
        if (state[0]!=trial.stage) {
            release();
            ++serial;
            arrange(Supplies,0);
            arrange(Supplies,1);
            at<List>(schedule,0x90).count=Supplies;
            owned=1;
            state[0]=static_cast<unsigned char>(trial.stage);
        }
        const auto previous=writes;
        const RoleArray1020 request{trial.request,trial.size,trial.size};
        corruptRow=trial.id==9;
        acceptBooth(local.image,request,matchKey);
        assert(!state[3]);
        if (trial.expected) {
            if(writes!=previous+1 || reply.size()!=static_cast<std::size_t>(trial.expected))
                std::fprintf(stderr,"Station trial %d at stage %d expected %d bytes, got %zu (%d writes)\n",trial.id,trial.stage,trial.expected,reply.size(),int(writes-previous));
            assert(writes==previous+1 && reply.size()==static_cast<std::size_t>(trial.expected));
            assert(std::memcmp(reply.data(),trial.response,reply.size())==0);
        } else assert(writes==previous);
        if (trial.id==11) at<int>(npcList().data,0x34)=0;
        if (trial.id==13) assert(at<int>(npcList().data,0x34)==0);
        if (trial.id==15) assert(at<int>(npcList().data,0x34)==100);
        const auto sent=writes;
        acceptBooth(local.image,request,matchKey);
        assert(writes==sent); // a duplicate request cannot reopen or trade
    }
    assert(created==freed && !npcList().count && writes==17);
    std::puts("Station save roundtrip passed: first rejection retained, retry, no refill, stages 3/6/9/12, stage 15 excluded.");
}
} // namespace dnd::rglike::save_bridge3745
int main() {
    dnd::rglike::booth::tests();
    dnd::rglike::save_bridge3745::roundTrip();
}

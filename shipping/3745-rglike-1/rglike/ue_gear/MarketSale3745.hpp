#pragma once

// Only the local rest-stop authority can be here. These routines do not
// implement inventory removal, payment, pricing or any network transport.
namespace dnd::rglike::booth {

// DCBagWidget.ItemWidgets is a sparse map of FDCItemId to DCBagItemWidget.
// The original iterator (6b1615b) supports both inline and heap bitsets.
// The normal lookup (6b17850) uses a 24-byte stride, with the widget at +8.
template<class Match>
static inline __attribute__((always_inline)) std::uint64_t selectedKey(Address map,Match&& match,Text& reason) {
    reason="pick-map";
    const auto entries=Read<List>(map,0);
    if (!entries.data || entries.count<=0 || entries.count>512 || entries.capacity<entries.count ||
        entries.capacity>4096) return 0;
    const int holes=Read<int>(map,0x34);
    if (holes<0 || holes>=entries.count || entries.count-holes>50) return 0;
    reason="pick-bits";
    const auto external=Read<Address>(map,0x20);
    const auto bits=Read<int>(map,0x2c);
    if (Read<int>(map,0x28)!=entries.count || bits<entries.count || bits>4096 ||
        (external ? (bits<=128 || (bits&31) || (external&3)) : bits!=128)) return 0;
    const Address flags=external?external:map+0x10;
    std::uint64_t result=0;
    int used=0;
    for (int i=0;i<entries.count;++i) {
        if (!(Read<unsigned>(flags,4*(i/32))&(1u<<(i%32)))) continue;
        ++used;
        const Address pair=entries.data+24*i;
        const auto key=Read<std::uint64_t>(pair,0);
        const auto widget=Read<Address>(pair,8);
        if (!key || !widget) {reason="pick-row";return 0;}
        if (!match(widget)) continue;
        if (result) {reason="pick-duplicate";return 0;}
        result=key;
    }
    if (used+holes!=entries.count) return 0;
    if (!result) reason="pick-miss";
    return result;
}

static inline __attribute__((always_inline)) std::uint64_t picked(LocalBackpackContext3745& user,Address page,
                                                                Text origin,Text& reason) {
    const auto image=user.image;
    // TargetCharacterWidget is the player's inventory. LootingCharacterWidget
    // (+0x580) is a different instance of the same class for searched bodies.
    reason="pick-player";
    const auto player=Read<Address>(page,0x578);
    if (!SnapshotIsA3031(image,player,0x612a740)) return 0;
    reason="pick-bag";
    const auto bag=Read<Address>(player,0x458);
    if (!SnapshotIsA3031(image,bag,0x6115d40)) return 0;
    // Resolve inventory 2 just as SnapshotInventory3031 does. A recycled
    // panel must still be bound to this pawn's actual backpack instance.
    const auto component=activeBackpack3745(&user,user.scope);
    if (!component) return 0;
    const auto inventory=fn<Address (*)(void*,unsigned char)>(image,0x64b9590)(component,2);
    if (!inventory || Read<Address>(bag,0x498)!=inventory || !SnapshotIsA3031(image,inventory,0x6114d10) ||
        Read<Address>(inventory,0x20)!=reinterpret_cast<Address>(component) ||
        Read<Address>(inventory,0x140)!=user.pawn || Read<unsigned char>(inventory,0x88)!=2) return 0;
    reason="pick-name";
    const Name expected=existingName(image,origin);
    if (!expected) return 0;
    bool invalid=false;
    const auto uid=selectedKey(bag+0x4b0,[&](Address widget){
        if (!SnapshotIsA3031(image,widget,0x6115c50)) {invalid=true;return false;}
        return Read<Name>(widget,0x18)==expected;
    },reason);
    if (invalid) {reason="pick-row";return 0;}
    return uid;
}

struct Holding {
    char item[128];
    std::uint64_t gold;
    unsigned count;
    bool carried,eligible;
};

// Capture just the selected item and the gold total. Reacquire the backpack
// both before a quote and before each actual sale. Neither a widget, nor a
// row pointer, nor the reward-time snapshot is kept between player actions.
static inline __attribute__((always_inline)) bool holding(LocalBackpackContext3745& user,std::uint64_t uid,Holding& out) {
    auto* inventory=activeBackpack3745(&user,user.scope);
    if (!uid || !inventory) return false;
    const auto image=user.image;
    const Name coins=Intern(image,u"Id_Item_GoldCoins");
    if (!coins || !shop::detail::namesReady(image)) return false;
    bool complete=false;
    const bool ok=readBackpack3745(&user,inventory,[&](const auto& frame) {
        if (frame.bagCount>50 || frame.bagCount>frame.itemCount || frame.itemCount!=frame.bagCount+frame.equipCount) return;
        for (unsigned i=0;i<frame.itemCount;++i) {
            const auto& row=frame.rows[i];
            if (row.inventory!=(i<frame.bagCount?2u:3u)) return;
            const Address data=reinterpret_cast<Address>(row.data);
            const Name id=Read<Name>(data,16);
            const unsigned count=Read<unsigned>(data,0x20);
            if (row.inventory==2 && id==coins) out.gold+=count;
            if (row.uid!=uid) continue;
            if (out.carried) return;
            out.carried=true;
            out.count=count;
            if (row.inventory!=2 || row.slot>=50 || !count || Read<unsigned>(data,0x28) ||
                itemAssetType3745(image,Read<Name>(data,8))==backpack_stack::ItemAssetType::Other ||
                !shop::detail::resolveName(image,id,out.item)) continue;
            const Text name(out.item);
            out.eligible=identifier(name,"Id_Item_") && !shop::detail::excludedCurrency(name) &&
                !(name=="Id_Item_BattleAxe_1001" && NativeLootState::read(row.data).loot==0);
        }
        complete=true;
    });
    return ok && complete;
}

// The original one-row price assets are loaded on demand by the ledger. Only
// the canonical recipe for the current item may be used; a quoted price is
// compared on confirmation, never used to create a price or a reward.
static inline __attribute__((always_inline)) Address recipe(Address image,Text item) {
    if (!identifier(item,"Id_Item_")) return 0;
    const Text suffix(item.data()+8,item.size()-8);
    Answer path;
    path.used=0;path.append("/Game/DNDLocal/Roguelike/Stock/");
    const unsigned cut=path.used;
    path.append("DA_RglTrade_");path.append(suffix);
    const auto package=path.finish();
    if (package.size()<=cut) return 0;
    const Text leaf(package.data()+cut,package.size()-cut);
    SoftPath ref{0,existingName(image,package),existingName(image,leaf),nullptr,0,0};
    const auto asset=resident(image,ref);
    if (!named(image,asset,u"DCInGameMerchantStockBuyDataAsset") || ref.asset!=Read<Name>(asset,0x18)) return 0;
    const auto list=Read<List>(asset,0x68);
    if (!list.data || list.count!=1 || list.capacity<1) return 0;
    const auto row=list.data;
    const auto& give=Read<SoftPath>(row,8);
    const auto& take=Read<SoftPath>(row,0x40);
    const auto gold=Intern(image,u"Id_Item_GoldCoins");
    if (!give.package || !give.asset || !take.package || !take.asset || give.count || take.count ||
        give.asset!=gold || take.asset!=existingName(image,item) ||
        !validRow(Read<std::uint64_t>(row,0),Read<int>(row,0x30),Read<int>(row,0x34),
                  Read<int>(row,0x38),Read<int>(row,0x68),true,false)) return 0;
    return row;
}

struct Counter {
    Address image,npc,page,panel,component;
    bool bound() const {
        return Read<Address>(component,0xf0)==npc && Read<Address>(page,0x598)==panel &&
               Read<Address>(page,0x5a8)==component && Read<Address>(panel,0x3c0)==component;
    }
    __attribute__((always_inline)) bool refresh(const Shelf& expected) const {
        const auto revision=Read<unsigned char>(component,0x150);
        fn<void (*)(Address)>(image,0x67d9ea0)(component);
        return bound() && Read<unsigned char>(component,0x150)!=revision &&
               matches(Read<List>(component,0xf8),expected);
    }
    void request(unsigned offer,std::uint64_t key) const {
        // UDCInGameMerchantComponent::RequestPurchase_Server on the already
        // admitted standalone authority. The original UHT wrapper copies the
        // FDCItemId, handles the revision and runs the normal exchange rules.
        const List locked{reinterpret_cast<Address>(&key),1,1};
        fn<void (*)(Address,std::uint64_t,unsigned char,const List*)>(image,0x61b9a80)
            (component,offer,Read<unsigned char>(component,0x150),&locked);
    }
};

// Synchronously lend the station one normal trade row. Keep its actual
// purchase list (including all depleted quantities) intact, and restore it
// even if the merchant declines the trade. No raw item change takes place here.
template<class Shop>
static inline __attribute__((always_inline)) bool exchange(const Shop& counter,const Order& request,
                                                           Address row,const Shelf& original) {
    const auto image=counter.image;
    auto& list=*reinterpret_cast<List*>(counter.npc+0x1028);
    if (!counter.bound() || !Read<unsigned char>(counter.npc,0x1081) || !matches(list,original)) return false;
    Shelf one;
    one.count=1;
    one.rows[0]=row;
    List temp{};
    if (!makeList(image,one,temp).empty()) return false;
    const List previous=list;
    list=temp;
    const bool offered=counter.refresh(one);
    if (offered) counter.request(request.offer,request.uid);
    const List closing=list;
    list=previous;
    // A normal refresh also updates the bound tile view with the current
    // quantities. Never release an array still owned by either view.
    const bool recovered=counter.bound() && counter.refresh(original);
    if (closing.data==temp.data && closing.count>=0 && closing.count<=1 &&
        Read<List>(counter.component,0xf8).data!=temp.data) freeList(image,closing);
    if (recovered) present(image,counter.page,counter.npc,2);
    return offered && recovered && counter.bound();
}

static inline __attribute__((always_inline)) Text settled(const Holding& before,const Holding& afterSale,const Order& r) {
    if (before.count<static_cast<unsigned>(r.required)) return "unknown";
    const unsigned left=before.count-static_cast<unsigned>(r.required);
    if (afterSale.count==before.count && afterSale.gold==before.gold) return "declined";
    if (afterSale.count!=left || (left && (!afterSale.eligible || Text(afterSale.item)!=r.name)) ||
        afterSale.gold!=before.gold+static_cast<unsigned>(r.gold)) return "unknown";
    return "sold";
}

static inline __attribute__((always_inline)) Text market(LocalBackpackContext3745& user,const Selection& action,
                                                       const Lease& lease,const Order& r,Answer& response) {
    const auto image=user.image;
    if (!lease.actorSerial || r.step==Step::Invalid) return "closed";
    unsigned generation=0;
    const auto npc=station(user,action.path,generation);
    if (!npc || !lease.matches(Read<unsigned>(npc,0xc),generation)) return "closed";
    const auto controller=SnapshotController3112(image,user.pawn);
    if (!controller) return "closed";
    const auto page=currentPage(image,controller);
    if (!page) return "closed";
    const auto component=Read<Address>(page,0x5a8);
    const auto panel=Read<Address>(page,0x598);
    const Counter counter{image,npc,page,panel,component};
    if (!SnapshotIsA3031(image,component,0x61ad050) || Read<Address>(component,0xa8)!=controller ||
        !SnapshotLive3031(image,Read<Address>(panel,0x3d0)) || !counter.bound()) return "closed";
    Text reason="origin";
    const auto key=r.step==Step::Pick?picked(user,page,r.name,reason):r.uid;
    if (!key) return reason;
    Holding before{};
    if (!holding(user,key,before)) return "busy";
    if (!before.carried) return "missing";
    if (!before.eligible) return "ineligible";
    if (r.step==Step::Pick) return response.pick(key,Text(before.item));
    if (r.name!=Text(before.item)) return "missing";
    const auto row=recipe(image,r.name);
    if (!row) return "ineligible";
    const auto price=Read<int>(row,0x30);
    const auto required=Read<int>(row,0x68);
    const auto offer=Read<std::uint64_t>(row,0);
    // Each trade asset represents one batch. Use the Collector's whole-stack
    // rule, including Saltvine recipes which consume 2, 3, 4 or 5 per batch.
    if (offer<374500004 || offer>=374500004+2189 || price<1 || required<1) return "ineligible";
    const auto batch=static_cast<unsigned>(required);
    if (before.count<batch || before.count%batch) return "short";
    if (before.count>1) {
        // Contiguous runs of stackable sale offers from native-inventory-shapes.v5.
        // merchant_session checks all 2189 limits by item, independently of this ordering.
        struct StackRun { std::uint16_t first; unsigned char length,maximum; };
        static constexpr StackRun runs[]={
            {18,6,2},{26,1,20},{33,7,10},{72,1,3},{80,6,3},{107,2,3},{117,1,2},
            {123,1,3},{125,1,2},{127,7,5},{137,1,3},{153,8,3},{162,6,2},{168,1,3},
            {179,2,3},{183,1,6},{184,1,5},{190,1,3},{210,1,3},{235,2,10},{238,2,3},
            {288,1,3},{291,6,3},{316,1,5},{319,1,6},{322,1,5},{336,1,5},{337,1,6},
            {338,1,5},{354,1,3},{363,1,2},{364,1,3},{407,1,10},{410,1,10},{418,1,3},
            {443,1,3},{482,2,3},{485,1,3},{488,7,3},{504,1,3},{531,1,3},{545,10,3},
            {561,1,3},{587,1,2},{604,1,3},{629,6,3},{646,1,5},{647,1,6},{648,1,5},
            {652,1,3},{677,1,3},{707,6,3},{714,2,3},{718,1,10},{737,1,3},{740,1,3},
            {870,1,5},{871,1,6},{872,1,5},{900,1,10},{901,1,3},{909,1,3},{940,3,3},
            {950,6,3},{1013,6,2},{1019,2,10},{1022,1,3},{1024,1,3},{1026,6,3},{1033,1,5},
            {1034,1,6},{1035,1,5},{1036,1,3},{1067,2,3},{1069,1,10},{1102,7,5},{1152,7,5},
            {1185,1,3},{1231,8,3},{1250,1,3},{1257,2,3},{1267,1,3},{1275,2,3},{1339,1,5},
            {1344,1,6},{1348,1,5},{1394,2,3},{1473,7,5},{1517,12,3},{1535,7,3},{1675,1,3},
            {1684,7,3},{1698,1,5},{1702,1,6},{1705,1,5},{1725,1,3},{1734,4,5},{1752,2,3},
            {1755,1,3},{1769,1,3},{1787,1,5},{1788,1,6},{1789,1,5},{1790,1,10},{1791,1,3},
            {1805,1,3},{1807,1,3},{1809,1,3},{1846,1,3},{1909,1,2},{1911,1,3},{1946,6,3},
            {1976,1,5},{1977,1,6},{1978,1,5},{1979,1,3},{1986,1,3},{1996,1,3},{2000,1,3},
            {2034,1,10},{2072,1,3},{2102,7,5},{2157,2,3},{2160,1,3},
        };
        const auto index=static_cast<unsigned>(offer-374500004);
        unsigned maximum=1;
        for (const auto& run:runs) {
            if (index<run.first) break;
            if (index-run.first<run.length) { maximum=run.maximum; break; }
        }
        if (before.count>maximum) return "ineligible";
    }
    const auto batches=before.count/batch;
    const auto total=static_cast<std::uint64_t>(price)*batches;
    if (total>INT32_MAX/8 || before.gold>UINT64_MAX-total) return "ineligible";
    if (r.step==Step::Quote) return response.quote(before.count,static_cast<unsigned>(total),static_cast<unsigned>(offer));
    if (r.step!=Step::Deal || static_cast<unsigned>(r.required)!=before.count ||
        r.gold!=static_cast<int>(total) || r.offer!=offer) return "changed";
    Order single=r;
    single.required=required;
    single.gold=price;
    Shelf original;
    if (!shelf(image,original)) return "unknown";
    // Every exchange is synchronous on the local game thread. A checked
    // result doubles as the next precondition. No retry after a partial sale.
    for (unsigned i=0;i<batches;++i) {
        if (!exchange(counter,single,row,original)) return "unknown";
        Holding afterSale{};
        if (!holding(user,key,afterSale)) return "unknown";
        const auto result=settled(before,afterSale,single);
        if (result!="sold") return i?Text("unknown"):result;
        if (!afterSale.count) return afterSale.carried?Text("unknown"):Text("sold");
        before.count=afterSale.count;
        before.gold=afterSale.gold;
    }
    return "unknown";
}
} // namespace dnd::rglike::booth

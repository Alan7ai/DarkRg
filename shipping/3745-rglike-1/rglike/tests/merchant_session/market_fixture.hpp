// Synthetic local backpack. Keep the production command, recipe validation,
// sparse key lookup, row construction, settlement and receipt paths intact.
constexpr std::uint64_t chosen=18446744073709551431ull;
constexpr Text marketNames[]={
#include "sell-names.inc"
};
static_assert(sizeof(marketNames)/sizeof(Text)==count-Supplies);
static int recipeAt=Supplies;
static unsigned owned,paid,requests,mode;
static bool equipped=false;
static constexpr Name iconName(unsigned suffix) {return (Name(suffix+1)<<32)|123;}
static Name existingName(Address,Text name) {
    if (name=="v2_WB_BagItem_C_17") return iconName(17);
    if (name=="v2_WB_BagItem_C_19") return iconName(19);
    if (name=="v2_WB_BagItem_C_2147337333") return iconName(2147337333);
    if (name=="v2_WB_BagItem_C_2147341297") return iconName(2147341297);
    const Text raw=marketNames[recipeAt-Supplies];
    if (name==raw) return data[recipeAt].cost;
    const auto leaf=std::string("DA_RglTrade_")+std::string(raw.substr(8));
    if (name==leaf) return 1000+Supplies;
    if (name==std::string("/Game/DNDLocal/Roguelike/Stock/")+leaf) return 900;
    return 0;
}
static void* activeBackpack3745(LocalBackpackContext3745* who,unsigned scope) {
    return who->pawn==local.pawn && scope==local.scope ? &inventoryOwner : nullptr;
}
static Address mockFindInventory(void* owner,unsigned char id) {
    assert(owner==&inventoryOwner && id==2);
    return playerBox;
}
static void arrangeBag() {
    at<Address>(page,0x578)=playerPanel;
    at<Address>(page,0x580)=lootPanel;
    at<Address>(playerPanel,0x458)=playerBag;
    at<Address>(lootPanel,0x458)=lootBag;
    at<Address>(playerBag,0x498)=playerBox;
    at<Address>(playerBox,0x20)=reinterpret_cast<Address>(&inventoryOwner);
    at<Address>(playerBox,0x140)=local.pawn;
    at<unsigned char>(playerBox,0x88)=2;
    const auto map=playerBag+0x4b0;
    at<List>(map)={pairs,3,3};
    at<int>(map,0x28)=3;
    at<int>(map,0x2c)=128;
    at<unsigned>(map,0x10)=7;
    constexpr unsigned suffixes[]={17,2147337333,2147341297};
    for(unsigned i=0;i<3;++i) {
        at<std::uint64_t>(pairs,24*i)=chosen-i;
        at<Address>(pairs,24*i+8)=icons[i];
        at<Name>(icons[i],0x18)=iconName(suffixes[i]);
    }
}
static bool holding(LocalBackpackContext3745&,std::uint64_t id,Holding& out) {
    out.gold=paid;
    if (id!=chosen || !owned) return true;
    const auto raw=marketNames[recipeAt-Supplies];
    assert(raw.size()<sizeof(out.item));
    std::memcpy(out.item,raw.data(),raw.size());
    out.carried=true;
    out.count=owned;
    out.eligible=!equipped;
    return true;
}
static void mockRequest(Address who,std::uint64_t id,unsigned char revision,const List* locked) {
    assert(who==component && at<Address>(who,0xf0)==npc && at<unsigned char>(who,0x150)==revision);
    const auto& expected=data[recipeAt];
    assert(id==expected.uid && locked->count==1 && locked->capacity==1 && at<std::uint64_t>(locked->data)==chosen);
    assert(npcList().count==1 && at<std::uint64_t>(npcList().data)==id);
    assert(at<SoftPath>(npcList().data,0x38).asset==expected.cost);
    assert(at<int>(npcList().data,0x30)==expected.amount && at<int>(npcList().data,0x60)==expected.required);
    ++requests;
    if (mode==1) return;
    if (mode==3) mode=1; // Finish one batch, then decline the next.
    assert(!equipped && owned>=static_cast<unsigned>(expected.required));
    owned-=static_cast<unsigned>(expected.required);
    if (mode!=2) paid+=static_cast<unsigned>(expected.amount);
    --at<int>(npcList().data,0x34);
}

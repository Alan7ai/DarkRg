#pragma once
#include "StageGrade3745.hpp"

namespace dnd::rglike::save_bridge3745 {

// Same synchronous SaveGame channel as equipment. No change to the ordinary
// game, player inventory or ordinary floor seals. Run before requesting layers.
static void acceptStage(RoleU64 image,const RoleArray1020& saved,const char (&match)[33]) {
    Text request[9];
    SaveEventHeader header{};
    if (!readSaveEvents(saved.data,saved.count,request,9,&header) ||
        request[0]!=stage_grade::RequestMagic || request[1]!=match || !RglCarryBound3745(image)) return;
    LocalBackpackContext3745 context{};
    if (!activeSource(image,request[1],request[2],context)) return;
    const auto slots=platformSlots(image);
    if (!slots.system) return;
    const auto memory=NativeItems1031(image);
    SaveBuffer deck(memory);
    if (!slots.load(u"DNDRglPlan3745",deck)) return;
    static_assert(stage_grade::DeckLength==DeckSize);
    auto* storage=memory.allocate(sizeof(StageWorkspace),alignof(StageWorkspace));
    if (!storage) return;
    WorkspaceOwner<StageWorkspace> owner{memory.free,new (storage) StageWorkspace};
    auto& temp=*owner.state;
    if (!readSaveEvents(deck.bytes.data,deck.bytes.count,temp.deck,DeckSize)) return;
    const auto plan=stage_grade::validate(request,temp.deck);
    auto& live=dnd_round3701::LayoutState(image);
    if (!stage_grade::apply(live,RglCarryBound3745(image),plan)) return;
    char16_t path[64];
    composeSlot(path,u"DNDRglFloorAck3745_",match);
    const auto bytes=buildGearReceipt(saved.data,saved.count,header,request,plan.code(),
                                      temp.receipt,sizeof(temp.receipt),stage_grade::ReceiptMagic);
    if (!bytes) return;
    const RoleArray1020 out{temp.receipt,static_cast<int>(bytes),static_cast<int>(bytes)};
    slots.save(path,out);
}

} // namespace dnd::rglike::save_bridge3745

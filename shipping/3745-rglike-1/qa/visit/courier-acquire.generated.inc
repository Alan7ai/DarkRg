using dnd_round3701::CourierStage;
using dnd_round3701::CourierTrace;

Address AcquireCourierBox(Address image, Address playerInventory, Address player,
                          Address courier, unsigned visit, CourierTrace& trace) {
    auto& owner=dnd_round3701::LayoutState(image);
    const auto find=Native<Address(*)(Address,std::uint8_t)>(image,0x64B9590);
    trace.mark(CourierStage::Permit);
    if(!player || !courier || owner.registering ||
       !dnd_round3701::VisitOpen(image,owner.key,visit)) return 0;
    trace.mark(CourierStage::Owner);
    if(owner.inventory && owner.inventory!=playerInventory) return 0;
    dnd_round3701::RegistrationScope guard(owner.registering);
    const unsigned slot=visit-1;
    const auto wanted=owner.box[slot];
    const auto previous=visit==2 ? owner.box[0] : 0;
    auto active=find(playerInventory,ExpressmanInventory);
    const auto boxes=Read<Address>(playerInventory,RegisteredBoxes);
    const auto count=Read<int>(playerInventory,RegisteredBoxCount);
    const auto capacity=Read<int>(playerInventory,RegisteredBoxCapacity);
    trace.mark(CourierStage::Scan);
    if(count<0 || count>capacity || (count>0 && !boxes)) return 0;
    trace.attempt.count=static_cast<unsigned>(count);
    trace.attempt.active=active ? 1 : 0;
    trace.attempt.wanted=wanted ? 1 : 0;
    trace.attempt.previous=previous ? 1 : 0;
    trace.attempt.wantedName=owner.boxName[slot];
    dnd::native::RegisteredBoxes visits{wanted};
    bool knownPrevious=false;
    for(int index=0;index<count;++index) {
        const auto box=Read<Address>(boxes,index*sizeof(Address));
        if(!IsCourierBox(image,box,playerInventory)) continue;
        const auto id=Read<std::uint8_t>(box,BoxInventoryId);
        const auto name=Read<portal_round::Name>(box,ObjectName);
        if(box==active) trace.attempt.activeName=name;
        if((id!=InactiveInventory && id!=ExpressmanInventory) ||
           (id==ExpressmanInventory && box!=active) ||
           (box==wanted && owner.boxName[slot]!=name) ||
           !visits.observe(box,box)) return 0;
        if(box==previous && owner.boxName[0]==name) knownPrevious=true;
    }
    // At visit 2 only, the current permit is issued after the first room's
    // confirmed seal. The former receiver must retain its own contents but
    // cannot remain the player's active Expressman destination. Perform the
    // same suspension as the room graph if it has not yet taken effect.
    if(active && active==previous && knownPrevious && active!=wanted) {
        trace.mark(CourierStage::PreviousStillOpen);
        if(dnd_round3701::VisitOpen(image,owner.key,1)) return 0;
        *reinterpret_cast<std::uint8_t*>(active+BoxInventoryId)=InactiveInventory;
        active=find(playerInventory,ExpressmanInventory);
    }
    const auto choice=visits.select(active);
    if(choice.action==dnd::native::BoxAction::Reject) {
        trace.mark(active ? CourierStage::ForeignActive : CourierStage::MissingOwnedBox);
        return 0;
    }
    if(choice.action==dnd::native::BoxAction::AlreadyActive) return choice.box;
    if(choice.action==dnd::native::BoxAction::Resume) {
        auto& id=*reinterpret_cast<std::uint8_t*>(choice.box+BoxInventoryId);
        id=ExpressmanInventory;
        if(find(playerInventory,ExpressmanInventory)==choice.box) return choice.box;
        id=InactiveInventory;
        trace.mark(CourierStage::Register);
        return 0;
    }
    trace.mark(CourierStage::Create);
    const auto create=Native<Address(*)(Address,std::uint8_t)>(image,0x66D5400);
    const auto box=create(playerInventory,ExpressmanInventory);
    if(!IsCourierBox(image,box,playerInventory) ||
       Read<std::uint8_t>(box,BoxInventoryId)!=ExpressmanInventory) {
        trace.mark(CourierStage::WrongBoxShape);
        return 0;
    }
    const auto name=Read<portal_round::Name>(box,ObjectName);
    trace.attempt.createdName=name;
    if(!name || box==owner.box[0] || box==owner.box[1] || name==owner.boxName[0] || name==owner.boxName[1]) {
        trace.mark(CourierStage::DuplicateCreated);
        return 0;
    }
    trace.mark(CourierStage::Register);
    Native<void(*)(Address,Address)>(image,0x64A9B70)(playerInventory,box);
    if(find(playerInventory,ExpressmanInventory)!=box) {
        *reinterpret_cast<std::uint8_t*>(box+BoxInventoryId)=InactiveInventory;
        return 0;
    }
    owner.inventory=playerInventory;
    owner.box[slot]=box;
    owner.boxName[slot]=name;
    return box;
}


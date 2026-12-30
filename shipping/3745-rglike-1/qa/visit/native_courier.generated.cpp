#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"
#include "VisitBinding3744.hpp"
namespace {

using portal_round::Address;
using portal_round::Read;

constexpr std::uint8_t ExpressmanInventory = 40;
constexpr std::uint8_t InactiveInventory = 0;
constexpr std::uint8_t Authority = 3;

constexpr unsigned InventoryOwner = 0xA8;
constexpr unsigned RegisteredBoxes = 0x190;
constexpr unsigned RegisteredBoxCount = 0x198;
constexpr unsigned RegisteredBoxCapacity = 0x19C;
constexpr unsigned CharacterInventory = 0xAE0;
constexpr unsigned ActorLocalRole = 0x168;
constexpr unsigned InventoryOuter = 0x20;
constexpr unsigned BoxInventoryId = 0x88;
constexpr unsigned BoxInventoryDataType = 0x148 + 0x108; // InventoryData.InventoryType
constexpr unsigned BoxSize = 0x2F8;
constexpr unsigned ObjectClass = 0x10;
constexpr unsigned ObjectName = 0x18;
constexpr unsigned PawnController = 0x2D8;
constexpr unsigned ControllerPawn = 0x2E8;
constexpr unsigned ControllerLocalPlayer = 0x348;
constexpr unsigned InventoryPageOwningPlayerSlot = 0x2C8;
constexpr unsigned InventoryPageCharacterLoot = 0x580;
constexpr unsigned InventoryPageStorageLoot = 0x588;
constexpr unsigned InventoryPageExpressman = 0x590;
constexpr unsigned StorageBagWidget = 0x448;
constexpr unsigned BagWidgetInventory = 0x498;

struct BoxDimensions {
    std::int32_t width;
    std::int32_t height;
};

template <typename Function>
Function Native(Address image, unsigned rva) {
    return reinterpret_cast<Function>(image + rva);
}

template<unsigned Length>
bool HasClassName(Address image, Address object, const char16_t (&className)[Length]) {
    if (!object) return false;
    const auto type = Read<Address>(object, ObjectClass);
    return type && Read<portal_round::Name>(type, ObjectName) == portal_round::Intern(image, className);
}

bool IsCourierBox(Address image, Address box, Address playerInventory) {
    if (!box || Read<Address>(box, InventoryOuter) != playerInventory) return false;

    const auto actualClass = Read<Address>(box, ObjectClass);
    const auto boxClass = Native<Address (*)(bool)>(image, 0x6114D10)(false);
    if (!actualClass || actualClass != boxClass) return false;

    const auto size = Read<BoxDimensions>(box, BoxSize);
    return size.width == 6 && size.height == 5 &&
        Read<std::uint8_t>(box, BoxInventoryDataType) == ExpressmanInventory;
}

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

bool OpenCourierBox(Address image, Address player, Address courier, Address page, unsigned visit, CourierTrace& trace) {
    trace.mark(CourierStage::WrongPage);
    if (!image || !player || !portal_round::GameThread(image) ||
        Read<std::uint8_t>(player, ActorLocalRole) != Authority ||
        !HasClassName(image, courier, u"BP_Expressman_C") ||
        !HasClassName(image, page, u"WB_IngameInventoryPage_C")) {
        return false;
    }

    const auto controller = Read<Address>(player, PawnController);
    const auto playerInventory = Read<Address>(player, CharacterInventory);
    if (!controller || Read<Address>(controller, ControllerPawn) != player ||
        !Read<Address>(controller, ControllerLocalPlayer) ||
        !playerInventory || Read<Address>(playerInventory, InventoryOwner) != player) {
        return false;
    }

    const auto pageVtable = Read<Address>(page, 0);
    const auto owningPlayer = Read<Address (*)(Address)>(pageVtable, InventoryPageOwningPlayerSlot);
    const auto storage = Read<Address>(page, InventoryPageExpressman);
    if (owningPlayer(page) != controller || !storage ||
        !Read<Address>(page, InventoryPageCharacterLoot) || !Read<Address>(page, InventoryPageStorageLoot)) {
        return false;
    }

    const auto receiver = Read<Address>(storage, StorageBagWidget);
    if (!receiver) return false;

    const auto box = AcquireCourierBox(image,playerInventory,player,courier,visit,trace);
    if (!box) return false;

    // Use the page's stock receiver for the courier/box pair. No replicated
    // packet or actor role change is needed for this local page update.
    trace.mark(CourierStage::Bind);
    const bool targetValid = true;
    Native<void (*)(Address, const bool*, Address, Address)>(image, 0x6B19AC0)(page, &targetValid, courier, box);
    if (Read<Address>(receiver, BagWidgetInventory) == box) {
        trace.mark(CourierStage::Bound);
        return true;
    }
    *reinterpret_cast<std::uint8_t*>(box + BoxInventoryId) = InactiveInventory;
    return false;
}

// The page constructor subscribes to this list on its owning controller.
// Resolve its weak object on each open because a closed page can be rebuilt.
Address FindCourierPage(Address image, Address controller) {
    const auto component = Native<Address (*)(Address)>(image, 0x68267D0)(controller);
    if (!component || Read<Address>(component, InventoryOwner) != controller) return 0;
    const auto entries = Read<Address>(component, 0xF0);
    const int count = Read<int>(component, 0xF8);
    const int capacity = Read<int>(component, 0xFC);
    if (!entries || count < 1 || count > capacity) return 0;
    for (int i = count; i-- > 0;) {
        const auto entry = entries + static_cast<Address>(i) * 16;
        const auto listener = Read<Address>(entry, 0);
        if (!listener || !Read<int>(entry, 8) || Read<Address>(listener, 0) != image + 0xC1D1C30 ||
            Read<Address>(listener, 0x20) != image + 0x6B19AC0 || Read<int>(listener, 0x28) != 0) continue;
        const auto page = Native<Address (*)(Address)>(image, 0x18D93B0)(listener + 0x18);
        if(!HasClassName(image,page,u"WB_IngameInventoryPage_C")) continue;
        const auto vtable=Read<Address>(page,0);
        if(!vtable) continue;
        const auto owningPlayer=Read<Address(*)(Address)>(vtable,InventoryPageOwningPlayerSlot);
        const auto storage=Read<Address>(page,InventoryPageExpressman);
        if(owningPlayer && owningPlayer(page)==controller && storage &&
           Read<Address>(storage,StorageBagWidget) && Read<Address>(page,InventoryPageCharacterLoot) &&
           Read<Address>(page,InventoryPageStorageLoot)) return page;
    }
    return 0;
}

} // namespace

// NPC ability activation after the stock hit and interacting player are set.
extern "C" void DndFixedLocalCourierInteraction3740(Address ability) {
    Address peb;
    asm("movq %%gs:0x60,%0" : "=r"(peb));
    const auto image = Read<Address>(peb, 0x10);
    if (!ability || !portal_round::GameThread(image)) return;
    const auto player = Read<Address>(ability, 0x698);
    const auto courier = Read<Address>(ability, 0x690);
    if (!player || !HasClassName(image, courier, u"BP_Expressman_C") ||
        Read<std::uint8_t>(player, ActorLocalRole) != Authority) return;

    CourierTrace trace(image,dnd_round3701::LayoutState(image).key);
    trace.mark(CourierStage::World);
    const auto worldFor = Native<Address (*)(Address)>(image, 0x63E1D70);
    const auto world = worldFor(player);
    if (!world || worldFor(courier) != world) return;
    const auto gameMode = Read<Address>(world, 0x1A8);
    if (!gameMode || Read<Address>(gameMode, 0) != image + 0xBFCE240) return;
    trace.mark(CourierStage::Room);
    const auto level = Read<Address>(courier, InventoryOuter);
    const auto roomWorld = level ? Read<Address>(level, InventoryOuter) : 0;
    if (!roomWorld) return;
    const auto room=Read<portal_round::Name>(roomWorld,ObjectName);
    const unsigned visit=room==portal_round::Intern(image,u"Crypt_DownRooms") ? 1 :
                         room==portal_round::Intern(image,u"Inferno_DownRooms") ? 2 : 0;
    if (!visit) return;
    trace.attempt.visit=visit;
    trace.mark(CourierStage::Controller);

    const auto controller = Read<Address>(player, PawnController);
    if (!controller || Read<Address>(controller, ControllerPawn) != player ||
        !Read<Address>(controller, ControllerLocalPlayer)) return;
    trace.mark(CourierStage::Page);
    if (const auto page = FindCourierPage(image, controller)) {
        OpenCourierBox(image, player, courier, page,visit,trace);
    }
}

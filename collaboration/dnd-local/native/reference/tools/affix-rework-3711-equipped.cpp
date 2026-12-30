#define DND_AFFIX_3711_HELPERS_ONLY
#include "affix-rework-3711-native.cpp"

namespace {

Address ModuleBase() {
    Address peb;
    asm("movq %%gs:0x60,%0" : "=r"(peb));
    return Read<Address>(peb, 0x10);
}

bool IsEquipmentInventory(Address image, Address inventory) {
    if (!Live(image, inventory) || Read<std::uint8_t>(inventory, 0x88) != 3) return false;
    const auto type = Read<Address>(inventory, 0x10);
    const auto nativeType = Native<Address (*)(bool)>(image, 0x6175290)(false);
    if (!Live(image, type) || !Live(image, nativeType)) return false;
    const auto depth = Read<int>(nativeType, 0x38);
    const auto hierarchy = Read<Address>(type, 0x30);
    return depth >= 0 && depth <= 64 && depth <= Read<int>(type, 0x38) && Pointer(hierarchy) &&
        Read<Address>(hierarchy, 8 * depth) == nativeType + 0x30;
}

void RefreshSocketEquipment(Address image, Address inventorySet) {
    if (!portal_round::GameThread(image) || !NamedClass(image, inventorySet, u"WB_InventorySet_C")) return;
    const auto tree = Read<Address>(inventorySet, 0x20);
    if (!NamedClass(image, tree, u"WidgetTree")) return;
    const auto page = Read<Address>(tree, 0x20);
    if (!NamedClass(image, page, u"WB_MerchantPage_C") || Read<Address>(page, 0x588) != inventorySet) return;
    const auto service = Read<Address>(page, 0x670);
    const auto controller = Read<Address>(page, 0x6E8);
    if (!NamedClass(image, service, u"WB_MerchantDealTableItemSocket_C") ||
        Read<Address>(page, 0x5D8) != service || !Live(image, controller) ||
        Read<std::uint8_t>(controller, 0x579) != 10) return;

    const auto switcher = Read<Address>(inventorySet, 0x480);
    const auto frame = Live(image, switcher) ? Native<Address (*)(Address)>(image, 0x4A10770)(switcher) : 0;
    if (!NamedClass(image, frame, u"WB_FramedCharacterInventory_C")) {
        Trace(image, 8, 0);
        return;
    }
    const auto equipment = Read<Address>(frame, 0x450);
    const auto manager = Read<Address>(inventorySet, 0x4C8);
    unsigned flags = 1;
    if (NamedClass(image, equipment, u"v2_WB_Equipment_C")) flags |= 2;
    if (Live(image, manager)) flags |= 4;
    if (flags != 7) {
        Trace(image, 8, flags);
        return;
    }
    const auto provider = Native<Address (*)(Address, std::uint8_t)>(image, 0x64B9590)(manager, 3);
    if (!IsEquipmentInventory(image, provider)) {
        Trace(image, 8, flags);
        return;
    }
    flags |= 8;
    const int slots = Read<int>(provider, 0xF8) - Read<int>(provider, 0x124);
    if (slots < 1 || slots > 128) {
        Trace(image, 8, flags, slots);
        return;
    }
    if (Read<Address>(equipment, 0x450) == provider) {
        flags |= 16;
        Native<void (*)(Address)>(image, 0x6B18E80)(equipment);
        flags |= 64;
    } else if (Native<bool (*)(Address, Address)>(image, 0x6B22850)(equipment, provider)) {
        flags |= 32;
    }
    if (Read<Address>(equipment, 0x450) == provider) flags |= 128;
    Trace(image, 8, flags, slots);
}

} // namespace

// The Blueprint native thunk tail-jumps here after advancing its bytecode
// frame. Preserve its original call before refreshing the scoped EquipWidget.
extern "C" __attribute__((noinline)) void DndFixedAffixEquipment(Address inventorySet) {
    const auto image = ModuleBase();
    Native<void (*)(Address)>(image, 0x6B26C40)(inventorySet);
    RefreshSocketEquipment(image, inventorySet);
}

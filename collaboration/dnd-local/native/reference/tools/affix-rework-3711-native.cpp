#include "jeweler-ui-3703-wire.hpp"
#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Name;
using portal_round::Read;
using jeweler3703::NativeRequest;
using jeweler3703::NativeString;

namespace {

template <typename F>
F Native(Address image, unsigned rva) {
    return reinterpret_cast<F>(image + rva);
}

template <typename T>
T& Field(Address object, unsigned offset) {
    return *reinterpret_cast<T*>(object + offset);
}

bool Pointer(Address value) {
    return value >= 0x10000 && value < 0x0000800000000000ULL && (value & 7) == 0;
}

bool Live(Address image, Address object) {
    if (!Pointer(object)) return false;
    const auto index = Read<unsigned>(object, 0xC);
    if (index >= Read<unsigned>(image, 0xE230008)) return false;
    const auto chunks = Read<Address>(image, 0xE230000);
    if (!Pointer(chunks)) return false;
    const auto chunk = Read<Address>(chunks, 8 * (index >> 16));
    if (!Pointer(chunk)) return false;
    const auto entry = chunk + 24 * (index & 0xFFFF);
    return Read<Address>(entry, 8) == object &&
        !(Read<unsigned>(entry, 4) & 0x10200000) && !(Read<unsigned>(object, 8) & 0x30);
}

Name Intern(Address image, const char16_t* text) {
    unsigned length = 0;
    while (text[length]) ++length;
    Name name = 0;
    Native<void (*)(Name*, unsigned, const char16_t*, unsigned)>(image, 0x16BFC70)(&name, length, text, 1);
    return name;
}

bool NamedClass(Address image, Address object, const char16_t* name) {
    if (!Live(image, object)) return false;
    const auto type = Read<Address>(object, 0x10);
    return Live(image, type) && Read<Name>(type, 0x18) == Intern(image, name);
}

struct PrimaryAssetId {
    Name type;
    Name name;
};

struct PropertyRow {
    std::uint64_t header;
    PrimaryAssetId id;
    std::uint8_t remaining[0x20];
};
static_assert(sizeof(PropertyRow) == 0x38 && offsetof(PropertyRow, id) == 8);

struct SoftPath {
    Name package;
    Name asset;
    NativeString subPath;
};

struct AssetData {
    Name package, directory, asset, shortClass, classPackage, className;
    int chunkIndex;
    unsigned flags;
    Address tags, bundles, bundleReference;
};

#include "affix-rework-3711-operations.hpp"

constexpr int OperationCount = sizeof(AffixOperations) / sizeof(AffixOperations[0]);
static_assert(OperationCount > 0 && OperationCount <= 255);

template <typename T>
struct Array {
    T* data;
    int count;
    int capacity;
};

struct Candidate {
    Address property;
    int minimum;
    int maximum;
    Address stone;
};

struct Family {
    int group;
    int padding;
    Array<Candidate> entries;
};

struct Text {
    Address data;
    unsigned flags;
    unsigned padding;
};

static_assert(sizeof(SoftPath) == 0x20 && sizeof(AssetData) == 0x50);
static_assert(sizeof(Candidate) == 0x18 && sizeof(Family) == 0x18 && sizeof(Text) == 0x10);

struct Selection {
    std::uint64_t targetUid;
    std::uint8_t originalProperty[0x38];
    Candidate candidate;
};
static_assert(sizeof(Selection) == 0x58 && offsetof(Selection, candidate) == 0x40);

// Historical machine-specific diagnostic sink is intentionally not exported.
void Trace(Address, unsigned, unsigned, int = 0) {}

void Free(Address image, const void* pointer) {
    if (pointer) Native<void (*)(const void*)>(image, 0x1559A70)(pointer);
}

bool AssetPath(Address image, Address manager, const PrimaryAssetId& id, Name package, bool& absent) {
    SoftPath path{};
    Native<void (*)(Address, SoftPath*, const PrimaryAssetId*)>(image, 0x2CA4E60)(manager, &path, &id);
    const bool match = path.package == package && path.asset == id.name && !path.subPath.count;
    absent = !path.package && !path.asset && !path.subPath.count;
    Free(image, path.subPath.data);
    return match;
}

void RegisterAsset(Address image, Address manager, const PrimaryAssetId& donor, const PrimaryAssetId& id,
                   Name donorPackage, Name package, Name directory, Name nativeClass, unsigned packageFlags) {
    bool absent;
    if (!AssetPath(image, manager, donor, donorPackage, absent) ||
        AssetPath(image, manager, id, package, absent) || !absent) return;
    const AssetData data{
        package, directory, id.name, nativeClass, Intern(image, u"/Script/DungeonCrawler"), nativeClass,
        -1, packageFlags, 0, 0, 0
    };
    Native<bool (*)(Address, const PrimaryAssetId*, const AssetData*)>(image, 0x2CAFF00)(manager, &id, &data);
}

void RegisterMaterial(Address image, Address manager, const AffixOperation& operation, bool current) {
    const auto type = Intern(image, current ? u"ItemData" : u"DesignDataItem");
    const auto nativeClass = Intern(image, current ? u"DCItemDataAsset" : u"DesignDataAssetItem");
    const auto directory = Intern(image, current ? u"/Game/DungeonCrawler/Data/Generated/V2/Item/Item"
                                                 : u"/Game/DungeonCrawler/Data/Generated/DT_Item/Item");
    const PrimaryAssetId donor{type, Intern(image, operation.donorAssetName)};
    const PrimaryAssetId id{type, Intern(image, operation.assetName)};
    RegisterAsset(image, manager, donor, id, Intern(image, operation.donorPaths[current]),
                  Intern(image, operation.assetPaths[current]), directory, nativeClass, 0x80042200U);
}

#ifdef DND_CRAFT_STONES_3712
void RegisterMaterialArt(Address image, Address manager, const AffixOperation& operation) {
    const auto type = Intern(image, u"ArtDataItem");
    const PrimaryAssetId donor{type, Intern(image, operation.donorArtName)};
    const PrimaryAssetId id{type, Intern(image, operation.artName)};
    RegisterAsset(image, manager, donor, id, Intern(image, operation.donorArtPath), Intern(image, operation.artPath),
                  Intern(image, u"/Game/DungeonCrawler/Item/Misc/Gems"), Intern(image, u"ArtDataMisc"), 0x80002200U);
}
#endif

const AffixOperation* FindOperation(Address image, Address stone) {
    if (!NamedClass(image, stone, u"DCItemDataAsset")) return nullptr;
    const auto name = Read<Name>(stone, 0x18);
    for (const auto& operation : AffixOperations) {
        if (name == Intern(image, operation.assetName)) return &operation;
    }
    return nullptr;
}

unsigned OperationFlags(const AffixOperation* operation) {
    if (!operation) return 0;
    const unsigned ordinal = static_cast<unsigned>(operation - AffixOperations) + 1;
    // Keep the existing first two trace codes and reserve bits 2 through 4 for flags.
    return ordinal < 4 ? ordinal : ordinal << 5;
}

Address ResolveStone(Address image, Address manager, const AffixOperation& operation) {
    const PrimaryAssetId id{Intern(image, u"ItemData"), Intern(image, operation.assetName)};
    const auto asset = Native<Address (*)(Address, const PrimaryAssetId*)>(image, 0x6963E30)(manager, &id);
    return NamedClass(image, asset, u"DCItemDataAsset") && Read<Name>(asset, 0x18) == id.name ? asset : 0;
}

template <typename T>
bool ResizeArray(Address image, Array<T>& array, int count) {
    if (!array.data || array.capacity < count) {
        Native<void (*)(int, int, int, int, T**, int, int*)>(image, 0x14E5A00)(
            sizeof(T), alignof(T), count, 0, &array.data, count, &array.capacity);
    }
    array.count = array.data && array.capacity >= count ? count : 0;
    return array.count != 0;
}

bool ValidProperties(const Array<PropertyRow>& rows) {
    return rows.count >= 0 && rows.count <= 128 && rows.capacity >= rows.count &&
        (!rows.count || Pointer(reinterpret_cast<Address>(rows.data)));
}

Address ResolveProperty(Address image, const PrimaryAssetId& id) {
    if (!id.type || !id.name) return 0;
    const auto property = Native<Address (*)(const PrimaryAssetId*)>(image, 0x6997CC0)(&id);
    return Live(image, property) ? property : 0;
}

Address ResolvePrimaryProperty(Address image, Address item, PrimaryAssetId& id) {
    const auto rows = Read<Array<PropertyRow>>(item, 0xD8);
    if (!ValidProperties(rows)) return 0;
    for (int index = 0; index < rows.count; ++index) {
        id = rows.data[index].id;
        if (const auto property = ResolveProperty(image, id)) return property;
    }
    return 0;
}

bool AnyOperationFor(int secondaryCount) {
    for (const auto& operation : AffixOperations) {
        if (operation.minimumSecondaryCount <= secondaryCount) return true;
    }
    return false;
}

void ShowOperations(Address image, Address page, Address item, Address parent) {
    if (!portal_round::GameThread(image) || !Live(image, parent) ||
        !NamedClass(image, page, u"WB_MerchantDealTableItemSocket_C") ||
        Read<Address>(parent, 0x670) != page || !Pointer(item) ||
        !Read<std::uint64_t>(page, 0x370)) return;
    const auto options = Read<Address>(parent, 0x5C0);
    if (!Live(image, options)) return;
    const auto rows = Read<Array<PropertyRow>>(item, 0xE8);
    if (!ValidProperties(rows) || !AnyOperationFor(rows.count)) return;

    // The native VM needs a real property identity. The stone request uses
    // only the equipment UID and operation token.
    PrimaryAssetId id{};
    Address property;
    if (rows.count) {
        id = rows.data[0].id;
        property = ResolveProperty(image, id);
    } else {
        property = ResolvePrimaryProperty(image, item, id);
    }
    if (!property) return;
    const auto manager = Native<Address (*)()>(image, 0x6965CF0)();
    if (!Live(image, manager) || Read<Address>(manager, 0) != image + 0xBCABC88) return;
    Array<Candidate> entries{};
    Array<Family> families{};
    if (ResizeArray(image, entries, OperationCount) && ResizeArray(image, families, OperationCount)) {
        int resolved = 0;
        bool complete = true;
        for (const auto& operation : AffixOperations) {
            if (operation.minimumSecondaryCount > rows.count) continue;
            const auto stone = ResolveStone(image, manager, operation);
            if (!stone) {
                complete = false;
                break;
            }
            auto* entry = entries.data + resolved;
            *entry = {property, 0, 0, stone};
            families.data[resolved++] = {operation.nativeGroupKey, 0, {entry, 1, 1}};
        }
        if (complete && resolved) {
            families.count = resolved;
            Field<PrimaryAssetId>(page, 0x380) = id;
            Native<void (*)(Address, const Array<Family>*)>(image, 0x6C94170)(options, &families);
            Field<std::uint8_t>(parent, 0x75B) = static_cast<std::uint8_t>(resolved);
            Trace(image, 1, 1, rows.count);
        }
    }
    Free(image, families.data);
    Free(image, entries.data);
}

void MakeLabel(Address image, Text* text, const AffixOperation& operation) {
    NativeString owned{};
    Native<void (*)(NativeString*, const char16_t*, int)>(image, 0x14EEAF0)(
        &owned, operation.displayName, operation.displayLength);
    Native<void (*)(Text*, NativeString*)>(image, 0x15986C0)(text, &owned);
    Free(image, owned.data);
}

} // namespace

#ifndef DND_AFFIX_3711_HELPERS_ONLY
#ifdef DND_CRAFT_STONES_3712
extern "C" __attribute__((noinline)) bool DndFixedAffixTargetEligible(Address item) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6CBC42A;
    if (!Pointer(item)) return false;
    const auto rows = Read<Array<PropertyRow>>(item, 0xE8);
    if (!ValidProperties(rows)) return false;
    if (rows.count) return true;
    PrimaryAssetId id{};
    return AnyOperationFor(0) && portal_round::GameThread(image) && ResolvePrimaryProperty(image, item, id);
}
#endif

extern "C" __attribute__((noinline)) void DndFixedAffixRegister(Address manager) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x2C9E575;
    if (Live(image, manager) && Read<Address>(manager, 0) == image + 0xBCABC88 && portal_round::GameThread(image)) {
        for (const auto& operation : AffixOperations) {
#ifdef DND_CRAFT_STONES_3712
            RegisterMaterialArt(image, manager, operation);
#endif
            RegisterMaterial(image, manager, operation, false);
            RegisterMaterial(image, manager, operation, true);
        }
    }
    reinterpret_cast<void (*)(Address)>(Read<Address>(Read<Address>(manager, 0), 0x588))(manager);
}

extern "C" __attribute__((noinline)) void DndAffixPlacedContext(Address page, Address item, Address parent) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6CBC44F;
    Native<void (*)(Address, Address)>(image, 0x6CC4A70)(page, item);
    ShowOperations(image, page, item, parent);
}

extern "C" __attribute__((naked)) void DndFixedAffixPlaced() {
    asm volatile("mov %rdi, %r8\njmp DndAffixPlacedContext");
}

extern "C" __attribute__((noinline)) void DndFixedIgnoreOldSocket() {}

extern "C" __attribute__((noinline)) void DndFixedAffixLabel(Address element, const Candidate* candidate) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6C85C14;
    Native<void (*)(Address, const Candidate*)>(image, 0x6B23E80)(element, candidate);
    const auto operation = FindOperation(image, candidate->stone);
    if (!operation) return;

    // This Blueprint binds ValueText.Text to Get Stat Text. Address the
    // cooked WidgetTree child by its exact name, then use its original setter
    // to clear just the Text binding and update its Slate widget.
    unsigned flags = OperationFlags(operation);
    if (NamedClass(image, element, u"WB_ItemSocketProperty_EnchantList_C")) {
        flags |= 4;
        const auto name = Intern(image, u"ValueText");
        const auto textBlock = Native<Address (*)(Address, const Name*)>(image, 0x4A11AF0)(element, &name);
        if (Live(image, textBlock) && Read<Address>(textBlock, 0) == image + 0xB5F93F0) {
            flags |= 8;
            Text text{};
            MakeLabel(image, &text, *operation);
            const auto ownedText = text.data;
            Native<void (*)(Address, Text*)>(image, 0x49EE5F0)(textBlock, &text);
            if (ownedText && Read<Address>(textBlock, 0x1A0) == ownedText &&
                !Read<Name>(textBlock, 0x1B8)) flags |= 16;
        }
    }
    Trace(image, 7, flags);
}

extern "C" __attribute__((noinline)) Array<Address>* DndFixedAffixRequirements(
    Address merchant, Array<Address>* output, const Candidate* selected
) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6CC6532;
    auto& canonical = Field<Array<Address>>(merchant, 0x940);
    canonical.count = 0;
    *output = {};
    const auto operation = selected ? FindOperation(image, selected->stone) : nullptr;
    if (!operation) return output;
    const auto outer = Native<Address (*)()>(image, 0x18093D0)();
    const auto requirement = Native<Address (*)(Address)>(image, 0x6743B10)(outer);
    if (!Live(image, requirement) || !ResizeArray(image, canonical, 1)) return output;
    Field<std::uint8_t>(requirement, 0x49) = 0;
    Native<void (*)(Address, Address, int, bool)>(image, 0x6CC2630)(
        requirement, selected->stone, operation->materialCount, false);
    canonical.data[0] = requirement;
    if (ResizeArray(image, *output, 1)) output->data[0] = requirement;
    Trace(image, 2, OperationFlags(operation), output->count);
    return output;
}

extern "C" __attribute__((noinline)) bool DndFixedAffixConfirmGate(const Selection* selection) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6CB8CA8;
    const auto ready = Native<bool (*)(const Selection*)>(image, 0x6728050)(selection);
    const auto id = reinterpret_cast<Address>(selection);
    const unsigned flags = (selection->targetUid ? 1 : 0) | (Read<Name>(id, 0x10) ? 2 : 0) |
        (Read<Name>(id, 0x18) ? 4 : 0) | (Live(image, selection->candidate.property) ? 8 : 0) |
        (FindOperation(image, selection->candidate.stone) ? 16 : 0) | (ready ? 32 : 0);
    Trace(image, 3, flags);
    return ready;
}

extern "C" __attribute__((noinline)) bool DndFixedAffixDispatch(
    Address merchant, const Selection* selection, Address materials
) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6CB8D6B;
    // Keep the selected stone stable through the original validation and its
    // material-widget callbacks. Native owns all preflight checks and messages.
    const auto captured = *selection;
    const auto accepted = Native<bool (*)(Address, const Selection*, Address)>(image, 0x6770ED0)(
        merchant, &captured, materials);
    Trace(image, 4, accepted ? 1 : 0);
    return accepted;
}

extern "C" __attribute__((noinline)) bool DndFixedAffixValidate(
    Address merchant, Address scratch, Address materials, jeweler3703::NativeMaterials* outgoing, Address error
) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x677117E;
    const auto accepted = Native<bool (*)(Address, Address, Address, jeweler3703::NativeMaterials*, Address)>(
        image, 0x674F610)(merchant, scratch, materials, outgoing, error);
    unsigned flags = accepted ? 1 : 0;
    if (accepted && outgoing->count == 1 && outgoing->data) {
        if (outgoing->data[0].itemCount == 1) flags |= 2;
        if (outgoing->data[0].itemContentsCount == 1) flags |= 4;
    }
    Trace(image, 5, flags, outgoing->count);
    return accepted;
}

extern "C" __attribute__((noinline)) void DndAffixWireContext(
    Address connection, const NativeRequest* request, const Selection* selection
) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x67711DC;
    const auto operation = FindOperation(image, selection->candidate.stone);
    const auto& list = request->materialItemList;
    const bool target = request->targetItemId && request->targetItemId == selection->targetUid;
    const auto flags = OperationFlags(operation);
    if (!operation || !target || !list.data || list.count != 1 || list.capacity < 1) {
        Trace(image, 6, flags | (target ? 4 : 0), list.count);
        return;
    }
    const auto& row = list.data[0];
    if (!row.itemUniqueId || row.itemUniqueId == request->targetItemId || row.itemCount != operation->materialCount ||
        row.itemContentsCount) {
        Trace(image, 6, flags | 4, list.count);
        return;
    }
    const NativeString mode{operation->wireToken, operation->wireLength, operation->wireLength};
    NativeRequest local{request->targetItemId, {}, mode, list};
    Native<void (*)(Address, const NativeRequest*)>(image, 0x6DA8640)(connection, &local);
    Trace(image, 6, flags | 12, list.count);
}

extern "C" __attribute__((naked)) void DndFixedAffixWire() {
    asm volatile("mov %rsi, %r8\njmp DndAffixWireContext");
}
#endif

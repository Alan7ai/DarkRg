#pragma once

// Include after LocalBackpack3745.hpp in the existing native save translation unit.
#include <cstdint>
#include <string_view>

namespace dnd::rglike::shop {

struct Inventory {
    unsigned count;
    char names[50][128];
};

namespace detail {

constexpr std::string_view ItemPrefix = "Id_Item_";
constexpr unsigned BagSlots = 50;
constexpr unsigned NamePageBytes = 0x20000;

inline bool namesReady(RoleU64 image) {
    return *reinterpret_cast<const unsigned char*>(image + 0xe164108) != 0;
}

inline bool formatName(const unsigned char* page, unsigned offset, std::uint32_t number, char (&out)[128]) {
    if (offset > NamePageBytes - 2 || (offset & 1)) return false;
    const auto* entry = page + offset;
    const unsigned header = entry[0] | unsigned(entry[1]) << 8;
    const unsigned length = header >> 6;
    const unsigned stride = (header & 1) ? 2 : 1;
    if (length <= ItemPrefix.size() || length >= sizeof(out) ||
        length * stride > NamePageBytes - offset - 2) return false;
    const auto* text = entry + 2;
    for (unsigned i = 0; i < length; ++i) {
        const unsigned character = text[i * stride];
        if ((stride == 2 && text[i * stride + 1]) ||
            !((character >= 'A' && character <= 'Z') || (character >= 'a' && character <= 'z') ||
              (character >= '0' && character <= '9') || character == '_')) return false;
        out[i] = static_cast<char>(character);
    }
    if (std::string_view(out, ItemPrefix.size()) != ItemPrefix) return false;

    unsigned end = length;
    if (number) {
        // Native FName uses zero for no number and stores the display suffix plus one.
        char digits[10];
        unsigned count = 0;
        auto suffix = number - 1;
        do {
            digits[count++] = static_cast<char>('0' + suffix % 10);
            suffix /= 10;
        } while (suffix);
        if (end + 1 + count >= sizeof(out)) return false;
        out[end++] = '_';
        while (count) out[end++] = digits[--count];
    }
    out[end] = '\0';
    return true;
}

inline bool resolveName(RoleU64 image, std::uint64_t name, char (&out)[128]) {
    // Same bounded FName pool layout as itemAssetType3745 and the inventory decoder.
    const auto id = static_cast<unsigned>(name);
    const auto block = id >> 16;
    if (!id || block > 8191 || !namesReady(image)) return false;
    const auto page = *reinterpret_cast<const RoleU64*>(image + 0xe164390 + 8 * block);
    if (page < 0x10000) return false;
    return formatName(reinterpret_cast<const unsigned char*>(page), 2 * (id & 0xffff),
                      static_cast<std::uint32_t>(name >> 32), out);
}

inline bool excludedCurrency(std::string_view name) {
    const auto separator = name.find_last_of('_');
    if (separator != std::string_view::npos && separator + 1 < name.size()) {
        auto end = separator + 1;
        while (end < name.size() && name[end] >= '0' && name[end] <= '9') ++end;
        if (end == name.size()) name.remove_suffix(name.size() - separator);
    }
    return name == "Id_Item_GoldCoins" || name == "Id_Item_GoldCoinBag" ||
           name == "Id_Item_GoldCoinChest" || name == "Id_Item_GoldCoinPouch" ||
           name == "Id_Item_GoldCoinPurse" || name == "Id_Item_SpectralCoinbag";
}

template<class Frame, class Resolve>
inline bool collect(const Frame& frame, Resolve&& resolve, Inventory& out) {
    if (frame.itemCount > sizeof(frame.rows) / sizeof(frame.rows[0]) || frame.bagCount > BagSlots ||
        frame.bagCount > frame.itemCount || frame.equipCount != frame.itemCount - frame.bagCount) return false;

    std::uint64_t occupied = 0;
    for (unsigned i = 0; i < frame.bagCount; ++i) {
        const auto& row = frame.rows[i];
        if (row.inventory != 2 || row.slot >= BagSlots) return false;
        const auto cell = std::uint64_t{1} << row.slot;
        if (occupied & cell) return false;
        occupied |= cell;
    }
    for (unsigned i = frame.bagCount; i < frame.itemCount; ++i) {
        if (frame.rows[i].inventory != 3) return false;
    }

    for (unsigned i = 0; i < frame.bagCount; ++i) {
        const auto& row = frame.rows[i];
        if (*reinterpret_cast<const RoleU32*>(row.data + 0x28)) continue;
        char name[128];
        if (!resolve(row, name)) continue;
        const std::string_view key(name);
        if (excludedCurrency(key) || (key == "Id_Item_BattleAxe_1001" && NativeLootState::read(row.data).loot == 0)) {
            continue;
        }
        unsigned existing = 0;
        while (existing < out.count && key != out.names[existing]) ++existing;
        if (existing < out.count) continue;
        auto& accepted = out.names[out.count++];
        for (unsigned j = 0; j <= key.size(); ++j) accepted[j] = name[j];
    }
    return true;
}

} // namespace detail

// Call on the admitted round's authority game thread. Only rows below count
// are initialized, and a rejected capture leaves count at zero.
inline bool scan(LocalBackpackContext3745& context, Inventory& out) {
    out.count = 0;
    if (!context.image || !context.scope.valid()) return false;
    auto* inventory = activeBackpack3745(&context, context.scope);
    if (!inventory || !detail::namesReady(context.image)) return false;
    bool collected = false;
    const bool complete = readBackpack3745(&context, inventory, [&](const auto& frame) {
        collected = detail::collect(frame, [&](const auto& row, char (&name)[128]) {
            const auto* asset = reinterpret_cast<const RoleU64*>(row.data);
            return itemAssetType3745(context.image, asset[1]) != backpack_stack::ItemAssetType::Other &&
                   detail::resolveName(context.image, asset[2], name);
        }, out);
    });
    if (complete && collected) return true;
    out.count = 0;
    return false;
}

} // namespace dnd::rglike::shop

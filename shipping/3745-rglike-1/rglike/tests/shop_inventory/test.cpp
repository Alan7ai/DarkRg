#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <limits>
#include <string>
#include <string_view>
#include <vector>

using RoleU32 = std::uint32_t;
using RoleU64 = std::uint64_t;

namespace dnd::rglike {

struct NativeLootState {
    unsigned loot;
    static NativeLootState read(const unsigned char* data) { return {data[0x2d]}; }
};

namespace backpack_stack {
enum class ItemAssetType { Other, DesignDataItem, ItemData };
}

struct MockScope {
    bool accepted = true;
    bool valid() const { return accepted; }
};

struct MockFrame {
    unsigned bagCount = 0;
    unsigned equipCount = 0;
    unsigned itemCount = 0;
    struct Row {
        unsigned inventory;
        unsigned slot;
        alignas(8) unsigned char data[0x1f0];
    } rows[70]{};
};

struct LocalBackpackContext3745 {
    RoleU64 image;
    MockScope scope{};
    bool active = true;
    bool complete = true;
    MockFrame frame{};
};

static void* activeBackpack3745(LocalBackpackContext3745* context, MockScope scope) {
    return scope.valid() && context->active ? context : nullptr;
}

template<class Read>
static bool readBackpack3745(LocalBackpackContext3745* context, void* owned, Read&& read) {
    if (owned != context || !context->complete) return false;
    read(context->frame);
    return true;
}

static backpack_stack::ItemAssetType itemAssetType3745(RoleU64, RoleU64 type) {
    using backpack_stack::ItemAssetType;
    if (type == 1) return ItemAssetType::DesignDataItem;
    if (type == 2) return ItemAssetType::ItemData;
    return ItemAssetType::Other;
}

} // namespace dnd::rglike

#include "../../ue_gear/ShopInventory3745.hpp"
#include "../../ue_gear/SaveEvents.hpp"

namespace {
using namespace dnd::rglike;

constexpr RoleU64 PoolReady = 0xe164108;
constexpr RoleU64 PoolPages = 0xe164390;
constexpr std::string_view StockMagic = "DND3745.RglShop.Stock.1";

struct Names {
    alignas(8) unsigned char metadata[PoolPages - PoolReady + sizeof(RoleU64)]{};
    unsigned char page[shop::detail::NamePageBytes]{};
    unsigned offset = 2;

    Names() {
        metadata[0] = 1;
        const auto address = reinterpret_cast<RoleU64>(page);
        std::memcpy(metadata + (PoolPages - PoolReady), &address, sizeof(address));
    }

    RoleU64 image() const { return reinterpret_cast<RoleU64>(metadata) - PoolReady; }

    RoleU64 add(const std::string& base, RoleU32 number = 0, bool wide = false) {
        const auto id = offset / 2;
        const unsigned stride = wide ? 2 : 1;
        const auto header = static_cast<unsigned>(base.size() << 6) | unsigned(wide);
        page[offset] = static_cast<unsigned char>(header);
        page[offset + 1] = static_cast<unsigned char>(header >> 8);
        for (unsigned i = 0; i < base.size(); ++i) page[offset + 2 + i * stride] = base[i];
        offset += 2 + static_cast<unsigned>(base.size()) * stride;
        if (offset & 1) ++offset;
        return (RoleU64(number) << 32) | id;
    }
};

void append(MockFrame& frame, unsigned inventory, unsigned slot, RoleU64 type, RoleU64 name,
            unsigned loot = 2, RoleU32 contents = 0) {
    auto& row = frame.rows[frame.itemCount++];
    if (inventory == 2) ++frame.bagCount;
    if (inventory == 3) ++frame.equipCount;
    row.inventory = inventory;
    row.slot = slot;
    std::memcpy(row.data + 8, &type, sizeof(type));
    std::memcpy(row.data + 16, &name, sizeof(name));
    std::memcpy(row.data + 0x28, &contents, sizeof(contents));
    row.data[0x2d] = static_cast<unsigned char>(loot);
}

void verifyNames(Names& names) {
    using shop::detail::resolveName;
    char out[128];
    assert(resolveName(names.image(), names.add("Id_Item_Bandage", 3002, true), out));
    assert(std::string_view(out) == "Id_Item_Bandage_3001");
    assert(resolveName(names.image(), names.add("Id_Item_Bandage", 1), out));
    assert(std::string_view(out) == "Id_Item_Bandage_0");
    assert(resolveName(names.image(), names.add("Id_Item_Bandage", std::numeric_limits<RoleU32>::max()), out));
    assert(std::string_view(out) == "Id_Item_Bandage_4294967294");
    assert(!resolveName(names.image(), names.add("Id_Item_" + std::string(119, 'X'), 1), out));
    assert(resolveName(names.image(), names.add("Id_Item_" + std::string(119, 'X')), out));
    assert(std::string_view(out).size() == 127);
    assert(!resolveName(names.image(), names.add("Id_Item_" + std::string(120, 'X')), out));
    assert(!resolveName(names.image(), names.add("Id_Item_Name/Other"), out));
    assert(!resolveName(names.image(), names.add("Id_Item_Bad\x80"), out));
    assert(!resolveName(names.image(), names.add("Item_NotAnAsset"), out));
    assert(!resolveName(names.image(), names.add("Id_Item_"), out));
    auto* end = names.page + sizeof(names.page) - 2;
    end[0] = 0xc0;
    end[1] = 0x7;
    assert(!resolveName(names.image(), 0xffff, out));
    assert(!resolveName(names.image(), 0x20000000, out));
    names.metadata[0] = 0;
    assert(!resolveName(names.image(), 1, out));
    names.metadata[0] = 1;
}

shop::Inventory verifyInventory(Names& names) {
    LocalBackpackContext3745 context{names.image()};
    auto& frame = context.frame;
    shop::Inventory out{};
    const auto axe = names.add("Id_Item_BattleAxe", 1002);
    append(frame, 2, 0, 1, names.add("Id_Item_Bandage", 3002));
    append(frame, 2, 1, 2, names.add("Id_Item_Bandage_3001")); // Same template, two native asset encodings.
    append(frame, 2, 2, 2, axe, 0); // Reserved gray starter.
    append(frame, 2, 3, 2, names.add("Id_Item_GoldCoins"));
    append(frame, 2, 4, 2, names.add("Id_Item_SpectralCoinbag"));
    append(frame, 2, 5, 1, names.add("Id_Item_GoldCoinPouch", 1));
    append(frame, 2, 6, 2, names.add("Id_Item_Casket"), 2, 1);
    append(frame, 2, 7, 3, names.add("Id_Item_UnknownAssetType"));
    append(frame, 2, 8, 2, names.add("Id_Item_Illegal Name"));
    append(frame, 2, 49, 2, axe); // A looted item of the same template stays eligible.
    append(frame, 3, 3, 2, names.add("Id_Item_VikingSword", 2002));
    assert(shop::scan(context, out));
    assert(out.count == 2 && std::string_view(out.names[0]) == "Id_Item_Bandage_3001" &&
           std::string_view(out.names[1]) == "Id_Item_BattleAxe_1001");

    context.active = false;
    assert(!shop::scan(context, out) && out.count == 0);
    context.active = true;
    context.complete = false;
    assert(!shop::scan(context, out) && out.count == 0);
    context.complete = true;
    names.metadata[0] = 0;
    assert(!shop::scan(context, out) && out.count == 0);
    names.metadata[0] = 1;
    context.scope.accepted = false;
    assert(!shop::scan(context, out) && out.count == 0);
    context.scope.accepted = true;
    frame.rows[1].slot = 0;
    assert(!shop::scan(context, out) && out.count == 0);
    frame.rows[1].slot = 1;
    frame.rows[0].inventory = 3;
    assert(!shop::scan(context, out) && out.count == 0);
    frame.rows[0].inventory = 2;
    frame.bagCount = 60;
    assert(!shop::scan(context, out) && out.count == 0);
    frame = {};
    assert(shop::scan(context, out) && out.count == 0);
    for (unsigned i = 0; i < 49; ++i) append(frame, 2, i, 2, names.add("Id_Item_Stock", i + 1));
    const auto longest = "Id_Item_" + std::string(119, 'X');
    append(frame, 2, 49, 2, names.add(longest));
    assert(shop::scan(context, out) && out.count == 50 && out.names[49] == longest);
    return out;
}

void verifyStockReceipts(const char* requestPath, const char* fullPath, const char* emptyPath,
                         const shop::Inventory& stock) {
    std::ifstream input(requestPath, std::ios::binary);
    assert(input);
    const std::vector<unsigned char> request{std::istreambuf_iterator<char>(input),
                                             std::istreambuf_iterator<char>()};
    std::string_view requestFields[9];
    SaveEventHeader header{};
    assert(readSaveEvents(request.data(), request.size(), requestFields, 9, &header));
    assert(requestFields[0] == "DND3745.RglGear.Request.1");

    std::array<unsigned char, 16 * 1024> output{};
    const auto build = [&](const char (*names)[128], unsigned count, std::size_t capacity,
                           std::string_view type = StockMagic, std::string_view result = "ready") {
        return buildGearReceipt(request.data(), request.size(), header, requestFields, result,
                                output.data(), capacity, type, names, count);
    };
    const auto check = [&](const char* receiverPath, unsigned count) {
        const auto length = build(stock.names, count, output.size());
        assert(length > 0);
        std::string_view receipt[60];
        assert(readSaveEvents(output.data(), length, receipt, 10 + count));
        assert(receipt[0] == StockMagic && receipt[9] == "ready");
        for (unsigned field = 1; field < 9; ++field) assert(receipt[field] == requestFields[field]);
        for (unsigned row = 0; row < count; ++row) assert(receipt[10 + row] == stock.names[row]);
        assert(!readSaveEvents(output.data(), length, receipt, count == 0 ? 11 : 10));
        assert(!readSaveEvents(output.data(), length - 1, receipt, 10 + count));

        output.fill(0xA5);
        assert(build(stock.names, count, length - 1) == 0);
        assert(output[length - 1] == 0xA5);
        assert(build(stock.names, count, length) == length);
        assert(output[length] == 0xA5);
        std::ofstream result(receiverPath, std::ios::binary);
        result.write(reinterpret_cast<const char*>(output.data()), length);
        result.close();
        assert(result);
    };

    check(fullPath, stock.count);
    check(emptyPath, 0);
    assert(build(nullptr, 0, output.size()) > 0);
    assert(build(stock.names, 51, output.size()) == 0);
    assert(build(nullptr, 1, output.size()) == 0);
    assert(build(stock.names, 1, output.size(), "DND3745.RglGear.Receipt.1") == 0);
    assert(build(stock.names, 0, output.size(), StockMagic, "") == 0);
    char invalid[1][128]{};
    assert(build(invalid, 1, output.size()) == 0);
    std::memset(invalid, 'X', sizeof(invalid));
    assert(build(invalid, 1, output.size()) == 0);
    assert(!buildGearReceipt(request.data(), header.trailerAt - 1, header, requestFields, "ready",
                             output.data(), output.size(), StockMagic, stock.names, stock.count));
    const SaveEventHeader misplaced{header.bodyAt, header.bodyAt, header.trailerAt};
    assert(!buildGearReceipt(request.data(), request.size(), misplaced, requestFields, "ready",
                             output.data(), output.size(), StockMagic, stock.names, stock.count));
}
} // namespace

int main(int argc, char** argv) {
    assert(argc == 4);
    Names names;
    verifyNames(names);
    const auto stock = verifyInventory(names);
    verifyStockReceipts(argv[1], argv[2], argv[3], stock);
}

#pragma once

#include <cstddef>
#include <cstdint>
#include <string_view>

namespace dnd::rglike {

constexpr unsigned DefaultSaveBytes = 256 * 1024;
// 252 rows with up to 1024 wire bytes as hex, plus identifiers and GVAS headers.
constexpr unsigned GearPlanSaveBytes = 576 * 1024;
constexpr unsigned MaxSaveEvents = 2226;

struct SaveEventHeader {
    std::size_t sizeAt;
    std::size_t bodyAt;
    std::size_t trailerAt;
};

// GVAS v3, UE 5.8, BP_CryptTransitRecord.Events. The source owns the backing
// bytes of the returned views. Wide localized display strings are skipped since
// all fields used by the reward compatibility layer are ASCII by contract.
struct SaveEventReader {
    const unsigned char* data;
    std::size_t bytes;
    std::size_t offset{};
    bool valid = true;

    bool skip(std::size_t length) {
        if (!valid || length > bytes - offset) return valid = false;
        offset += length;
        return true;
    }

    std::uint32_t word(unsigned width = 4) {
        const auto start = offset;
        if (!skip(width)) return 0;
        std::uint32_t result = 0;
        for (unsigned i = 0; i < width; ++i) result |= std::uint32_t(data[start + i]) << (8 * i);
        return result;
    }

    std::string_view string() {
        const auto signedCount = word();
        if (!signedCount) return {};
        const bool wide = (signedCount >> 31) != 0;
        const std::uint64_t count = wide ? std::uint32_t(0u - signedCount) * 2ull : signedCount;
        const auto start = offset;
        if (!skip(count)) return {};
        if (data[offset - 1] || (wide && data[offset - 2])) {
            valid = false;
            return {};
        }
        if (wide) return {};
        for (auto i = start; i + 1 < offset; ++i) {
            if (data[i] == 0 || data[i] > 127) {
                valid = false;
                return {};
            }
        }
        return {reinterpret_cast<const char*>(data + start), static_cast<std::size_t>(count) - 1};
    }
};

inline bool readSaveEvents(const unsigned char* data, std::size_t bytes, std::string_view* out,
                           std::size_t expected, SaveEventHeader* header = nullptr,
                           unsigned maxBytes = DefaultSaveBytes) {
    if (!data || !out || bytes > maxBytes || expected > MaxSaveEvents) return false;
    SaveEventReader reader{data, bytes};
    if (reader.word() != 0x53415647 || reader.word() != 3 || !reader.skip(8) ||
        reader.word(2) != 5 || reader.word(2) != 8 || !reader.skip(6)) return false;
    reader.string();
    if (reader.word() != 3) return false;
    const auto versions = reader.word();
    if (versions > 1024 || !reader.skip(versions * 20u) ||
        reader.string() != "/Game/DNDLocal/LowerFloor/BP_CryptTransitRecord.BP_CryptTransitRecord_C" ||
        reader.word(1) != 0) return false;
    const auto field = reader.string();
    if ((field != "Events" && field != "events") || reader.string() != "ArrayProperty" ||
        reader.word() != 1 || reader.string() != "StrProperty" || reader.word() != 0) return false;

    const auto sizeAt = reader.offset;
    const auto size = reader.word();
    const auto flags = reader.word(1);
    if (size < 4 || (flags & ~0x0bu) || ((flags & 1) && reader.word() != 0) ||
        ((flags & 2) && !reader.skip(16))) return false;
    const auto bodyAt = reader.offset;
    if (!reader.skip(size)) return false;
    const auto trailerAt = reader.offset;
    if (reader.string() != "None" || reader.word() != 0 || !reader.valid || reader.offset != bytes) return false;

    SaveEventReader rows{data + bodyAt, size};
    if (rows.word() != expected) return false;
    for (std::size_t i = 0; i < expected; ++i) out[i] = rows.string();
    if (!rows.valid || rows.offset != size) return false;
    if (header) *header = {sizeAt, bodyAt, trailerAt};
    return true;
}

inline std::size_t buildGearReceipt(const unsigned char* request, std::size_t requestBytes, const SaveEventHeader& header,
                                   const std::string_view (&requestEvents)[9], std::string_view result,
                                   unsigned char* output, std::size_t capacity,
                                   std::string_view receiptType = "DND3745.RglGear.Receipt.1",
                                   const char (*stockNames)[128] = nullptr, unsigned stockCount = 0) {
    if (stockCount > 50 || (stockCount && (!stockNames || receiptType != "DND3745.RglShop.Stock.1"))) return 0;
    if (!request || !output || result.empty() || header.sizeAt + 4 > header.bodyAt ||
        header.bodyAt > header.trailerAt || header.trailerAt > requestBytes || header.bodyAt > capacity) return 0;
    const auto trailerBytes = requestBytes - header.trailerAt;
    if (trailerBytes > capacity - header.bodyAt) return 0;
    const auto end = capacity - trailerBytes;
    for (std::size_t i = 0; i < header.bodyAt; ++i) output[i] = request[i];
    auto writeWord = [&](std::size_t at, std::uint32_t value) {
        for (unsigned i = 0; i < 4; ++i) output[at + i] = static_cast<unsigned char>(value >> (8 * i));
    };
    auto offset = header.bodyAt;
    if (end - offset < 4) return 0;
    writeWord(offset, 10 + stockCount);
    offset += 4;
    for (unsigned i = 0; i < 10 + stockCount; ++i) {
        auto word = i == 0 ? receiptType : i < 9 ? requestEvents[i] : result;
        if (i >= 10) {
            const auto* name = stockNames[i - 10];
            unsigned length = 0;
            while (length < 128 && name[length]) ++length;
            if (length == 128) return 0;
            word = std::string_view(name, length);
        }
        if (word.empty() || word.size() > 1024 || end - offset < word.size() + 5) return 0;
        writeWord(offset, static_cast<std::uint32_t>(word.size()) + 1);
        offset += 4;
        for (const auto character : word) output[offset++] = static_cast<unsigned char>(character);
        output[offset++] = 0;
    }
    writeWord(header.sizeAt, static_cast<std::uint32_t>(offset - header.bodyAt));
    for (std::size_t i = 0; i < trailerBytes; ++i) output[offset + i] = request[header.trailerAt + i];
    return offset + trailerBytes;
}

} // namespace dnd::rglike

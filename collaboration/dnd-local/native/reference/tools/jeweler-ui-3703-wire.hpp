#pragma once

#include <cstddef>
#include <cstdint>
#include <type_traits>

namespace jeweler3703 {

enum class Mode : std::uint8_t {
    Reroll = 1,
    Replace = 2,
    Add = 3
};

struct NativeString {
    const char16_t* data;
    std::int32_t count;
    std::int32_t capacity;
};

// The material row and array are borrowed. Native sender RVA 0x6DA8640
// copies them before enqueueing and leaves the source request intact.
struct NativeMaterial {
    std::uint64_t itemUniqueId;
    std::uint32_t itemCount;
    std::uint32_t itemContentsCount;
};

struct NativeMaterials {
    const NativeMaterial* data;
    std::int32_t count;
    std::int32_t capacity;
};

struct NativeRequest {
    std::uint64_t targetItemId;
    NativeString targetPropertyTypeId;
    NativeString replacePropertyTypeId;
    NativeMaterials materialItemList;
};

static_assert(sizeof(NativeString) == 0x10);
static_assert(sizeof(NativeMaterial) == 0x10);
static_assert(sizeof(NativeMaterials) == 0x10);
static_assert(sizeof(NativeRequest) == 0x38);
static_assert(offsetof(NativeRequest, targetPropertyTypeId) == 0x08);
static_assert(offsetof(NativeRequest, replacePropertyTypeId) == 0x18);
static_assert(offsetof(NativeRequest, materialItemList) == 0x28);
static_assert(std::is_trivially_copyable_v<NativeRequest>);

struct VerifiedSelection {
    // The caller obtains both UIDs from native UI-owned inventory objects.
    Mode mode;
    std::uint64_t targetItemId;
    std::uint64_t crystalItemId;
};

inline bool IsValidProperty(const NativeString& field) {
    return field.data && field.count >= 2 && field.count <= 128 && field.capacity >= field.count &&
        field.data[field.count - 1] == u'\0';
}

inline bool SameProperty(const NativeString& left, const NativeString& right) {
    if (left.count != right.count) return false;
    for (int i = 0; i < left.count - 1; ++i) {
        if (left.data[i] != right.data[i]) return false;
    }
    return true;
}

inline bool BuildCrystalRequest(
    const NativeRequest& nativeRequest, const VerifiedSelection& selection, NativeRequest& output
) {
    if (!selection.targetItemId || !selection.crystalItemId ||
        selection.targetItemId != nativeRequest.targetItemId || selection.targetItemId == selection.crystalItemId) {
        return false;
    }

    const auto& materials = nativeRequest.materialItemList;
    if (!materials.data || materials.count < 1 || materials.count > 16 || materials.capacity < materials.count) {
        return false;
    }
    unsigned crystalRows = 0;
    for (int i = 0; i < materials.count; ++i) {
        const auto& material = materials.data[i];
        if (material.itemUniqueId == selection.crystalItemId) {
            if (material.itemCount != 1 || material.itemContentsCount != 0) return false;
            ++crystalRows;
        }
    }
    if (crystalRows != 1) return false;

    auto next = nativeRequest;
    switch (selection.mode) {
    case Mode::Reroll:
        if (!IsValidProperty(next.targetPropertyTypeId)) return false;
        next.replacePropertyTypeId = next.targetPropertyTypeId;
        break;
    case Mode::Replace:
        if (!IsValidProperty(next.targetPropertyTypeId) || !IsValidProperty(next.replacePropertyTypeId) ||
            SameProperty(next.targetPropertyTypeId, next.replacePropertyTypeId)) return false;
        break;
    case Mode::Add:
        if (!IsValidProperty(next.replacePropertyTypeId)) return false;
        next.targetPropertyTypeId = {};
        break;
    default:
        return false;
    }
    output = next;
    return true;
}

} // namespace jeweler3703

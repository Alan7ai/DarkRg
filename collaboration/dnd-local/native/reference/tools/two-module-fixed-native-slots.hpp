#pragma once
#include "../runtime/SingleModuleSlot595.cpp"

// Builds a temporary native-owned array. The caller must establish module
// identity/liveness and hold both resources until ownership is transferred.
inline SlotResult595 PrepareFixedRuinsSlots(
    void* bath, void* stables, int bathX, int stablesX,
    NativeSlotArray595& output, SlotInit595 init, SlotCopy595 copy,
    SlotResize595 resize, SlotFree595 release) {
    if (!bath || !stables || bath == stables || !init || !copy || !resize || !release) {
        return SlotResult595::InvalidContract;
    }
    if (output.data || output.count || output.capacity) {
        return SlotResult595::TargetNotEmpty;
    }
    if (!((bathX == 0 && stablesX == 1) || (bathX == 1 && stablesX == 0))) {
        return SlotResult595::InvalidEdgePosition;
    }
    NativeLayoutSlot595 slots[2]{};
    for (auto& slot : slots) {
        init(&slot);
        if (slot.module || slot.x != -1 || slot.y != -1 || slot.rotation || slot.exitDisabled) {
            return SlotResult595::NativeInitMismatch;
        }
        slot.y = 0;
    }
    slots[0].module = reinterpret_cast<SlotU64>(bath);
    slots[0].x = bathX;
    slots[1].module = reinterpret_cast<SlotU64>(stables);
    slots[1].x = stablesX;

    resize(24, 8, 2, 0, &output, 2, &output.capacity);
    if (!output.data || output.capacity < 2) {
        if (output.data) release(output.data);
        output = {};
        return SlotResult595::AllocationFailed;
    }
    bool valid = copy(output.data, slots, 2) != 0;
    for (int index = 0; valid && index < 2; ++index) {
        const auto& expected = slots[index];
        const auto& actual = output.data[index];
        valid = actual.module == expected.module && actual.x == expected.x &&
                actual.y == 0 && actual.rotation == 0 && actual.exitDisabled == 0;
    }
    if (!valid) {
        release(output.data);
        output = {};
        return SlotResult595::CopyFailed;
    }
    output.count = 2;
    return SlotResult595::Prepared;
}

// Local dungeon host only. BP_HoardBase::ReceiveBeginPlay already collects
// the mesh groups. Its server arm then chooses Off or On from IsLinkerSet
// and calls InitCulculationVariables. Let that graph run in its own order.
#include <cstdint>
#include "HoardTrace3745.hpp"

namespace hoard3745 {
using Word = std::uint64_t;
using Address = std::uintptr_t;
constexpr unsigned Beginning = 0x08, Begun = 0x10;
using Trace = HoardTrace3745;
static_assert(sizeof(Trace) == 16);

static void note(Trace& trace, unsigned lane) {
    const Word unit = Word(1) << (lane * 8);
    if ((trace.counts & (unit * 255)) != unit * 255) trace.counts += unit;
}

// Use the same scope as local generation. The context pin of this one
// Blueprint call is Self. Check the class and package before actor fields.
template<class Host>
static unsigned phase(const Host& h, Address self) {
    if (!self || !h.gameThread() || !h.active()) return 0;
    const auto cls = h.type(self);
    if (!cls || !h.expectedClass() || h.name(cls) != h.expectedClass()) return 0;
    const auto pkg = h.outer(cls);
    if (!pkg || !h.expectedPackage() || h.name(pkg) != h.expectedPackage()) return 0;
    const unsigned flags = h.beginPlay(self) & 0x18;
    if ((flags != Beginning && flags != Begun) || h.world(self) != h.localWorld()) return 0;
    return flags;
}

template<class Host>
static bool startup(const Host& h, Address self, bool original) {
    if (original || phase(h, self) != Beginning) return original;
    note(h.trace(), 0);
    return true;
}

// Observe only the original getter, including unexpected or unlimited
// results. Never change the returned value or the component's counter.
template<class Host>
static int observe(const Host& h, Address target, int remaining) {
    if (!target) return remaining;
    const auto actor = h.owner(target);
    const auto state = phase(h, actor);
    if (!state) return remaining;
    auto& t = h.trace();
    if (state == Beginning) {
        note(t, remaining == 3 ? 1 : remaining == 5 ? 2 :
                remaining == 6 ? 3 : remaining == 9 ? 4 : 5);
    } else {
        note(t, 6);
        if (remaining == 0) note(t, 7);
        const Word id = h.name(actor) >> 32;
        const Word floor = h.floor();
        if (!id || floor < 1 || floor > 3) return remaining;
        const Word old = t.last;
        const bool same = unsigned(old) == id && ((old >> 50) & 3) == floor;
        Word mask = same ? ((old >> 32) & 1023) : 0;
        const bool valid = remaining >= 0 && remaining <= 9;
        if (valid) mask |= Word(1) << remaining;
        const Word value = valid ? unsigned(remaining) : remaining == -1 ? 255 : 254;
        if ((old >> 52) == 4095) return remaining;
        const Word sequence = (old >> 52) + 1;
        t.last = id | (mask << 32) | (value << 42) | (floor << 50) | (sequence << 52);
    }
    return remaining;
}
}

#ifndef DND_HOARD_TEST
#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"
namespace hoard3745 {
using portal_round::Read;
struct Local {
    Address image;
    const dnd_round3701::State& layout() const { return dnd_round3701::LayoutState(image); }
    Address localWorld() const { return Read<Address>(image, 0x14562308); }
    bool gameThread() const { return portal_round::GameThread(image); }
    bool active() const {
        const auto stage = Read<unsigned>(image, 0x14562300);
        return stage >= 2 && stage <= 4 && localWorld() &&
               layout().key.nonce && layout().key.generation;
    }
    Word expectedClass() const { return Read<Word>(image, 0x14562400 + 0x9e8); }
    Word expectedPackage() const { return Read<Word>(image, 0x14562400 + 0x9f0); }
    Word name(Address object) const { return Read<Word>(object, 0x18); }
    Address type(Address object) const { return Read<Address>(object, 0x10); }
    Address outer(Address object) const { return Read<Address>(object, 0x20); }
    Address owner(Address component) const { return Read<Address>(component, 0xa8); }
    unsigned beginPlay(Address actor) const { return Read<unsigned char>(actor, 0x5d); }
    Address world(Address actor) const {
        return reinterpret_cast<Address (*)(Address)>(image + 0x63e1d70)(actor);
    }
    unsigned floor() const { return layout().inInferno ? 3 : layout().inCrypt ? 2 : 1; }
    Trace& trace() const { return dnd_round3701::LayoutState(image).hoard; }
};
}

extern "C" __attribute__((noinline)) bool DndFixedHoardBegin3745(hoard3745::Address context) {
    using namespace hoard3745;
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6376cd2;
    const bool original = reinterpret_cast<bool(*)(Address)>(image + 0x63e5860)(context);
    return startup(Local{image}, context, original);
}

extern "C" __attribute__((noinline)) int DndFixedHoardReading3745(hoard3745::Address component) {
    using namespace hoard3745;
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x63763e3;
    const int value = reinterpret_cast<int(*)(Address)>(image + 0x66cf800)(component);
    return observe(Local{image}, component, value);
}
#endif

// Two project-local callbacks in the existing selected-role adapter. The first
// supplies the borrowed memory lists to the owning account copy. The second
// keeps the same lists when the native player manager initializes its record.
#define DND_ROLE_CLASS_INPUT
#define DND_TUTORIAL_FULL_NICKNAME
#include "SelectedRole730.cpp"
#include "SelectedLoadout1020.hpp"
using RoleU64 = unsigned long long;
#include "SelectedRoleUser850.hpp"
#include "AccountWithPreparations3745.hpp"

namespace local_preparations {
struct Row {
    RoleU32 slot, sequence, units;
    unsigned short name[66];
};
struct Book {
    RoleU32 magic, version, mask, counts[3];
    Row rows[16];
};
struct Choice {
    RoleU32 slot, sequence;
    RoleString730 name;
};
struct Lists {
    RoleArray1020 groups[3];
    Choice choices[16];
};
static_assert(sizeof(Row) == 144 && sizeof(Book) == 2328);
static_assert(sizeof(Choice) == 24 && __builtin_offsetof(Choice, name) == 8);
static_assert(__builtin_offsetof(UserContext850,selected)==24);
constexpr unsigned tail = 0x390 + 32768;
static_assert(tail + sizeof(Book) < 0x8e40);
constexpr unsigned maxCount = 10;
static bool starts(const RoleString730& id, const char16_t* prefix) {
    int i = 0;
    for (; prefix[i]; ++i)
        if (i >= id.count-1 || id.data[i] != prefix[i]) return false;
    return i < id.count-1;
}
static bool classIs(const RoleString730& id,const char16_t* name) {
    int i = 0;
    while (name[i] && i < id.count-1 && id.data[i] == name[i]) ++i;
    return !name[i] && i == id.count-1;
}
static RoleU32 maskFor(const RoleString730& id) {
    if (!RoleText730(id)) return 0;
    if (classIs(id,u"DesignDataPlayerCharacter:Id_PlayerCharacter_Bard")) return 2;
    if (classIs(id,u"DesignDataPlayerCharacter:Id_PlayerCharacter_Druid")) return 5;
    if (classIs(id,u"DesignDataPlayerCharacter:Id_PlayerCharacter_Cleric") ||
        classIs(id,u"DesignDataPlayerCharacter:Id_PlayerCharacter_Warlock") ||
        classIs(id,u"DesignDataPlayerCharacter:Id_PlayerCharacter_Wizard") ||
        classIs(id,u"DesignDataPlayerCharacter:Id_PlayerCharacter_Sorcerer")) return 1;
    return 0;
}
static bool unpack(const Book& book, RoleU32 mask, Lists& lists) {
    if (book.magic != 0x35534c43 || book.version != 1 || !mask || book.mask != mask) return false;
    unsigned start = 0;
    for (unsigned k=0;k<3;++k) {
        const unsigned n = book.counts[k];
        if (n > maxCount || n + start > 16 || (n && !(mask & (1u<<k)))) return false;
        RoleU32 slots = 0, sequence = 0;
        for (unsigned j=0;j<n;++j) {
            const Row& entry = book.rows[start+j];
            if (entry.slot >= maxCount || entry.sequence >= n || entry.units < 2 || entry.units > 65 ||
                (slots & (1u<<entry.slot)) || (sequence & (1u<<entry.sequence))) return false;
            slots |= 1u<<entry.slot;
            sequence |= 1u<<entry.sequence;
            RoleString730 id{entry.name, int(entry.units), 65};
            if (!RoleText730(id) || !starts(id, k==0 ? u"DesignDataSpell:Id_Spell_" :
                (k==1 ? u"DesignDataMusic:Id_Music_" : u"DesignDataShapeShift:Id_ShapeShift_"))) return false;
            for (unsigned prev=0;prev<j;++prev)
                if (RoleEqual730(lists.choices[start+prev].name,id)) return false;
            lists.choices[start+j] = {entry.slot,entry.sequence,id};
        }
        lists.groups[k] = {n ? reinterpret_cast<unsigned char*>(lists.choices+start) : nullptr,int(n),int(n)};
        start += n;
    }
    return true;
}
static bool sameRows(const RoleArray1020& a,const RoleArray1020& b) {
    if (a.count!=b.count || !LoadoutArray1020(a,64) || !LoadoutArray1020(b,64)) return false;
    auto x = reinterpret_cast<const Choice*>(a.data);
    auto y = reinterpret_cast<const Choice*>(b.data);
    for (int i=0;i<a.count;++i) {
        if (x[i].slot != y[i].slot || x[i].sequence != y[i].sequence ||
            !RoleEqual730(x[i].name,y[i].name)) return false;
    }
    return true;
}
static unsigned userOffset(unsigned k) {
    // Manager ordering is spell, shape shift, music. Account ordering differs.
    return k==0 ? 0x290 : k==1 ? 0x2b0 : 0x2a0;
}
static bool transfer(const RoleAccount730& selected, void* record, RoleU32 mask,
                     const Lists& expected, const TutorialAccountCopyApi2787& api) {
    auto user = static_cast<unsigned char*>(record);
    if (!user || !api.constructCopy || !api.destroy) return false;
    for (unsigned k=0;k<3;++k) if (mask & (1u<<k)) {
        const auto& src = *reinterpret_cast<const RoleArray1020*>(selected.bytes + 0x118 + k*16);
        const auto& dst = *reinterpret_cast<const RoleArray1020*>(user + userOffset(k));
        if (!sameRows(src,expected.groups[k]) || !LoadoutArray1020(dst,64) ||
            (dst.data && dst.data == src.data)) return false;
    }
    // Only the native copy owns the incoming arrays. Validate every category
    // before transferring any of them. The native account destructor releases
    // the displaced arrays and the rest of the temporary clone exactly once.
    RoleAccount730 owned;
    api.constructCopy(&owned,&selected);
    bool ok = true;
    for (unsigned k=0;k<3;++k) if (mask & (1u<<k)) {
        const auto& src = *reinterpret_cast<const RoleArray1020*>(owned.bytes + 0x118 + k*16);
        if (!sameRows(src,expected.groups[k])) ok = false;
    }
    if (ok) for (unsigned k=0;k<3;++k) if (mask & (1u<<k)) {
        auto& src = *reinterpret_cast<RoleArray1020*>(owned.bytes + 0x118 + k*16);
        auto& dst = *reinterpret_cast<RoleArray1020*>(user + userOffset(k));
        const RoleArray1020 old=dst;
        dst=src;
        src=old;
    }
    api.destroy(&owned);
    return ok;
}

static const Book& current(RoleU64 base) {
    // Loaded by the original generation/nonce-checked current-input reader.
    return *reinterpret_cast<const Book*>(base + 0x14523000 + tail);
}
}

#ifndef LOCAL_PREPARATION_TEST
extern "C" TutorialAccountResult2787 DndFixedPrepareClass3745(
    RoleAccount730* account, const RoleProfile730* role, const RoleLoadout1020* input,
    const TutorialAccountCopyApi2787* api) {
    using namespace local_preparations;
    if (!api || !api->constructCopy || !role) return TutorialAccountResult2787::InvalidInput;
    const auto base = reinterpret_cast<RoleU64>(api->constructCopy) - 0x645f180;
    const auto mask = maskFor(role->design);
    if (!mask) {
        auto prior = reinterpret_cast<decltype(&DndFixedPrepareClass3745)>(base + 0x15001e40);
        return prior(account, role, input, api);
    }
    Lists lists;
    if (!unpack(current(base),mask,lists)) return TutorialAccountResult2787::InvalidInput;
    return PrepareTutorialAccount2787(true,true,account,role,input,api,lists.groups,mask);
}

extern "C" void DndFixedApplyClass3745(UserContext850* context,void* record) {
    using namespace local_preparations;
    auto prior = reinterpret_cast<decltype(&DndFixedApplyClass3745)>(context->base + 0x15003190);
    prior(context,record);
    const auto mask = maskFor(context->profile->design);
    auto log = context->trace;
    if (!mask || log->callbacks!=1 || log->code!=0 || log->record!=reinterpret_cast<RoleU64>(record)) return;
    Lists lists;
    TutorialAccountCopyApi2787 api{
        reinterpret_cast<decltype(api.constructCopy)>(context->base+0x645f180),
        reinterpret_cast<decltype(api.destroy)>(context->base+0x6045730)};
    if (!context->selected || !unpack(current(context->base),mask,lists) ||
        !transfer(*context->selected,record,mask,lists,api)) log->code=718;
}
#endif

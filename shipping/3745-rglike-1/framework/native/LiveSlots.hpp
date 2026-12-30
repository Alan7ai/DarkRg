#pragma once

// Capacity counts live actors, not the number of spawns since entering the
// dungeon. Completeness of a weak-object read is a separate bit: a failed
// read, a sleeping actor or a dead actor that can get back up is not Gone.
namespace dnd::native {
enum class WeakState { Unknown, Alive, Gone };
template<class Table, class Probe, class Erase>
inline unsigned retireGone(Table& table, Probe probe, Erase erase) {
    constexpr unsigned capacity=sizeof(table.entries)/sizeof(table.entries[0]);
    if (!table.count || table.count>capacity) return 0;
    unsigned retired=0;
    for (unsigned i=0;i<table.count;++i) {
        auto& e=table.entries[i];
        if (!e.actorKey || e.world!=table.world || e.mode!=table.mode ||
            e.modeKey!=table.modeKey) continue;
        if (probe(e)!=WeakState::Gone) continue;
        erase(e);
        ++retired;
    }
    while (table.count && !table.entries[table.count-1].actorKey) --table.count;
    return retired;
}

template<class Table>
inline int availableSlot(const Table& table) {
    constexpr unsigned capacity=sizeof(table.entries)/sizeof(table.entries[0]);
    if (table.count>capacity) return -1;
    for (unsigned i=0;i<table.count;++i)
        if (!table.entries[i].actorKey) return static_cast<int>(i);
    return table.count<capacity ? static_cast<int>(table.count) : -1;
}

template<class Table, class Match>
inline auto* findOccupiedSlot(Table& table, Match matches) {
    constexpr unsigned capacity = sizeof(table.entries) / sizeof(table.entries[0]);
    for (unsigned i = 0; i < table.count && i < capacity; ++i) {
        auto& entry = table.entries[i];
        if (entry.actorKey && entry.world == table.world && entry.mode == table.mode &&
            entry.modeKey == table.modeKey && matches(entry)) {
            return &entry;
        }
    }
    return static_cast<decltype(&table.entries[0])>(nullptr);
}
} // namespace dnd::native

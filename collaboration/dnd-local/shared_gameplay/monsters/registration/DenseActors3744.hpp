#pragma once
// The runtime observer and the existing class selector both consume a contiguous
// prefix. Compact only between spawn requests on the game thread, never inside
// an initializer. Missing registry data is not evidence of destruction.
namespace dnd::native {
template<class Table, class Gone, class Move, class Clear>
unsigned compactActors(Table& table, Gone gone, Move move, Clear clear) {
    const auto count=table.count;
    if (count>sizeof(table.entries)/sizeof(table.entries[0])) return 0;
    unsigned dst=0;
    for(unsigned src=0;src<count;++src) {
        auto& entry=table.entries[src];
        if(gone(entry)) continue;
        if(src!=dst) move(table.entries[dst],entry);
        ++dst;
    }
    table.count=dst;
    for(unsigned i=dst;i<count;++i) clear(table.entries[i]);
    return static_cast<unsigned>(count)-dst;
}
}

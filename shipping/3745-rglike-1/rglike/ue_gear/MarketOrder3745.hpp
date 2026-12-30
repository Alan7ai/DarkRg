#pragma once
#include "GearMailbox.hpp"

// The ledger transports decimal strings, never a float or an array index.
// It holds no rights to an item. All terms are checked against the current
// local inventory, the active station and its cooked stock at confirmation.
namespace dnd::rglike::booth {
enum class Step : unsigned char { Invalid, Pick, Quote, Deal };
struct Order {
    Step step;
    Text name;
    std::uint64_t uid;
    int required, gold;
    unsigned offer;
};

static inline __attribute__((always_inline)) bool identifier(Text s,Text prefix) {
    if (s.size()<=prefix.size() || s.size()>127 || Text(s.data(),prefix.size())!=prefix) return false;
    for (const char ch:s)
        if (ch!='_' && !(ch>='0'&&ch<='9') && !(ch>='A'&&ch<='Z') && !(ch>='a'&&ch<='z')) return false;
    return true;
}

static inline __attribute__((always_inline)) Order order(Text command) {
    if (command.size()>220) return {};
    Text words[6];
    unsigned start=0,n=0;
    for (unsigned end=0;end<=command.size();++end) {
        if (end<command.size() && command[end]!='|') continue;
        if (n==6 || start==end) return {};
        words[n++]=Text(command.data()+start,end-start);
        start=end+1;
    }
    if (n==2 && words[0]=="pick" && identifier(words[1],"v2_WB_BagItem_C"))
        return {Step::Pick,words[1],0,0,0,0};
    if ((n!=3 && n!=6) || !identifier(words[2],"Id_Item_")) return {};
    const auto uid=gear_mailbox::number(words[1],UINT64_MAX);
    if (!uid) return {};
    if (n==3 && words[0]=="quote") return {Step::Quote,words[2],uid,0,0,0};
    if (n!=6 || words[0]!="deal") return {};
    const int required=static_cast<int>(gear_mailbox::number(words[3],INT32_MAX));
    const int gold=static_cast<int>(gear_mailbox::number(words[4],INT32_MAX));
    const auto offer=static_cast<unsigned>(gear_mailbox::number(words[5],374509999));
    if (required<=0 || gold<=0 || offer<374500004) return {};
    return {Step::Deal,words[2],uid,required,gold,offer};
}

struct Answer {
    char data[192];
    unsigned used;
    void append(Text part) {
        if (used>=sizeof(data) || part.size()>=sizeof(data)-used) {used=sizeof(data);return;}
        for (const auto ch:part) data[used++]=ch;
    }
    void digits(std::uint64_t number) {
        char digits[20];
        unsigned start=20;
        do {
            digits[--start]=static_cast<char>('0'+number%10);
            number/=10;
        } while(number);
        append(Text(digits+start,20-start));
    }
    Text finish() {
        if (used>=sizeof(data)) return "invalid";
        data[used]=0;
        return Text(data,used);
    }
    __attribute__((always_inline)) Text pick(std::uint64_t uid,Text id) {
        used=0;append("item|");digits(uid);append("|");append(id);return finish();
    }
    __attribute__((always_inline)) Text quote(unsigned required,unsigned amount,unsigned id) {
        used=0;append("quote|");digits(required);append("|");digits(amount);append("|");digits(id);return finish();
    }
};
} // namespace dnd::rglike::booth

#pragma once
#include "GearMailbox.hpp"

namespace dnd::rglike::stage_grade {

constexpr char RequestMagic[] = "DND3745.RglFloor.Request.1";
constexpr char ReceiptMagic[] = "DND3745.RglFloor.Receipt.1";
constexpr char Bands[] = "202120222023";
constexpr char HighBands[] = "302130223023";
constexpr unsigned Width = gear_mailbox::DeckStageWidth;
constexpr unsigned DeckLength = gear_mailbox::DeckLength;
constexpr unsigned FinalStage = RewardStages + 1;

struct Admission {
    unsigned stage;
    unsigned option;
    unsigned floor;
    unsigned tier=1;
    Text code() const {
        return floor>=1 && floor<=3 && tier>=1 && tier<=3
            ? Text((tier==1 ? Bands : HighBands)+4*(floor-1),4) : Text();
    }
};

inline __attribute__((always_inline)) unsigned floorTier(Text value,unsigned floor) {
    if (!floor || floor>3) return 0;
    const Text base=floor==1 ? Text("ruins",5) : floor==2 ? Text("crypt",5) : Text("inferno",7);
    const auto n=base.size();
    if (value.size()!=n && value.size()!=n+3) return 0;
    if (Text(value.data(),n)!=base) return 0;
    if (value.size()==n) return 1;
    if (value[n]!=':' || value[n+1]!='T') return 0;
    return value[n+2]=='2' ? 2u : value[n+2]=='3' ? 3u : 0u;
}

// Bind the room card to the same immutable deck already consumed by rewards.
// Each card must agree on the run tier and reference its own floor.
inline Admission validate(const Text (&fields)[9],const Text (&deck)[DeckLength]) {
    using namespace gear_mailbox;
    if (fields[0] != RequestMagic || deck[0] != DeckMagic || deck[1] != fields[1] ||
        deck[2] != fields[2] || deck[3] != fields[3] || deck[4] != fields[8] || deck[5] != "15" ||
        !token(fields[1]).valid() || !number(fields[2],INT32_MAX) || !hex(fields[3],64) ||
        !hex(fields[8],64) || !token(fields[5]).valid()) return {};
    const unsigned stage=static_cast<unsigned>(number(fields[4],FinalStage));
    const unsigned option=static_cast<unsigned>(number(fields[6],3));
    if (!stage || !option || fields[7].empty()) return {};
    const auto* row=deck+6+(stage-1)*Width;
    const unsigned floor=1+(stage-1)/5;
    const unsigned tier=floorTier(row[2],floor);
    if (!tier) return {};
    for (unsigned i=0; i<FinalStage; ++i)
        if (floorTier(deck[6+i*Width+2],1+i/5)!=tier) return {};
    const bool terminal = stage == FinalStage;
    const Text kind = terminal ? "boss" : stage % 5 == 0 ? "choice" : "normal";
    if (row[0]!=fields[5] || row[1]!=fields[4] || row[3]!=kind || row[7+(option-1)*17]!=fields[7]) return {};
    if (terminal) {
        if (option!=1) return {};
        // Only one arena. Reserved preparation fields and both padding
        // slots must be empty, even if an older three-room deck was left.
        for (unsigned i=7+14; i<7+3*17; ++i) if (!row[i].empty()) return {};
    } else if (row[7].empty() || row[24].empty() || row[41].empty() ||
               row[7]==row[24] || row[7]==row[41] || row[24]==row[41]) return {};
    return {stage,option,floor,tier};
}

template<class State>
inline __attribute__((always_inline)) bool apply(State& live,bool sameRun,const Admission& plan) {
    if (!sameRun || !plan.stage || plan.stage>FinalStage || !plan.option || plan.option>3 ||
        (plan.stage==FinalStage && plan.option!=1) || plan.floor!=1+(plan.stage-1)/5 ||
        plan.tier<1 || plan.tier>3) return false;
    // StorePlan resets this per run. Bytes 2..15 belong to the shop session.
    auto& last=live.gradeSealDigest[0];
    auto& choice=live.gradeSealDigest[1];
    auto& tier=live.gradeSealDigest[31];
    if (tier && tier!=plan.tier) return false;
    if (last>plan.stage || (last==plan.stage && choice!=plan.option)) return false;
    last=static_cast<unsigned char>(plan.stage);
    choice=static_cast<unsigned char>(plan.option);
    tier=static_cast<unsigned char>(plan.tier);
    live.inCrypt=plan.floor>=2;
    live.inInferno=plan.floor==3;
    return true;
}

} // namespace dnd::rglike::stage_grade

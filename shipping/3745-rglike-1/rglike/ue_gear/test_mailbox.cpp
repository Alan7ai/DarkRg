#include <array>
#include <cassert>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include "GearMailbox.hpp"
#include "SaveEvents.hpp"
#include "BoothPolicy3745.hpp"

using namespace dnd::rglike;

static std::vector<unsigned char> bytesFrom(const char* file) {
    std::ifstream input(file, std::ios::binary);
    assert(input.good());
    return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

static void verifyBooth(const Text (&deck)[gear_mailbox::DeckLength]) {
    using namespace booth;
    constexpr Text actor="/Game/DungeonCrawler/Maps/L_Live.L_Live:PersistentLevel.BP_GoblinSmuggler_C_2147481832";
    const auto where=actorPath(actor);
    assert(where.valid() && where.package=="/Game/DungeonCrawler/Maps/L_Live" && where.asset=="L_Live");
    for (auto malformed:{"", "/Game/X.X:PersistentLevel.BP_GoblinSmuggler_C_",
        "/Game/X.X:PersistentLevel.BP_GoblinSmuggler_C_0.foo", "/Game/X.X:PersistentLevel.BP_Expressman_C_1",
        "/Game/X.X:PersistentLevel.BP_GoblinSmuggler_C_1/0","/Game/X.X:PersistentLevel.BP_GoblinSmuggler_C_><"})
        assert(!actorPath(malformed).valid());
    for (unsigned number=1;number<=15;++number) {
        const auto* row=deck+6+(number-1)*gear_mailbox::DeckStageWidth;
        Text request[9]={Request,deck[1],deck[2],deck[3],row[1],row[0],"open",actor,"9"};
        const auto first=admit(request,deck,number,8);
        assert(first.valid()==(number%3==0 && number<15));
        if (!first.valid()) continue;
        assert(first.open && first.serial==9);
        assert(!admit(request,deck,number,9).valid());
        assert(!admit(request,deck,number+1,8).valid());
        request[6]="close";
        const auto close=admit(request,deck,number,8);
        assert(close.valid() && !close.open);
        request[6]="purchase";
        assert(!admit(request,deck,number,8).valid());
        request[6]="open";
        for (unsigned field=0;field<9;++field) {
            auto original=request[field];
            request[field]="invalid";
            assert(!admit(request,deck,number,8).valid());
            request[field]=original;
        }
    }
    assert(!validRow(374500002,1,1000,100,6,false,true));
    assert(validRow(374500003,1,1000,100,6,false,true));
    assert(validRow(374510024,1,1000,100,70,false,true));
    assert(validRow(374500004,8,1000,100,1,true,false));
    assert(!validRow(374500004,8,1000,100,1,false,true));
    for (unsigned uid=374510025;uid<=374510029;++uid) {
        assert(validRow(uid,1,1000,100,50,false,true));
        assert(!validRow(uid,2,1000,100,50,false,true));
        assert(!validRow(uid,1,1000,100,49,false,true));
        assert(!validRow(uid,1,1000,100,50,true,false));
    }
    assert(!validRow(374510030,1,1000,100,50,false,true));
    assert(!validRow(374510024,1,1000,100,0,false,true));
    assert(!validRow(374500003,1,1000,100,6,true,true));
    assert(!validRow(374500003,1,1000,99,6,false,true));
    const Lease empty{}, current{5,40,33};
    assert(empty.available(40,33) && !empty.matches(40,33));
    assert(current.available(40,33) && current.matches(40,33));
    assert(!current.available(40,34) && !current.available(41,33));
}

static void verifySaveEvents(const char* requestFile, const char* deckFile) {
    using namespace gear_mailbox;
    const auto request = bytesFrom(requestFile);
    const auto deck = bytesFrom(deckFile);
    Text events[9];
    Text deckEvents[gear_mailbox::DeckLength];
    SaveEventHeader header{};
    assert(readSaveEvents(request.data(), request.size(), events, 9, &header));
    assert(events[0] == "DND3745.RglGear.Request.1" && events[6] == "18" && events[8] == "9");
    assert(readSaveEvents(deck.data(), deck.size(), deckEvents, gear_mailbox::DeckLength));
    assert(deckEvents[0] == DeckMagic && deckEvents[1] == events[1] && deckEvents[6] == events[5]);
    verifyBooth(deckEvents);
    assert(deckEvents[10].empty()); // Localized stage title never enters item authorization.
    assert(deckEvents[6 + DeckStageWidth - 4] == events[7]);
    unsigned char reply[16384];
    const auto length = buildGearReceipt(request.data(), request.size(), header, events, "granted", reply, sizeof(reply));
    Text receipt[10];
    assert(readSaveEvents(reply, length, receipt, 10));
    assert(receipt[0] == "DND3745.RglGear.Receipt.1" && receipt[9] == "granted");
    for (unsigned i = 1; i < 9; ++i) assert(receipt[i] == events[i]);
    assert(!readSaveEvents(reply, length - 1, receipt, 10));
    assert(!readSaveEvents(reply, length, receipt, 9));
    assert(!buildGearReceipt(request.data(), request.size(), header, events, "granted", reply, 15));
}

static void verifyGearSave(const char* file, bool fullWire) {
    using namespace gear_mailbox;
    const auto gear = bytesFrom(file);
    Text plan[PlanLength];
    assert(readSaveEvents(gear.data(), gear.size(), plan, PlanLength) != fullWire);
    assert(readSaveEvents(gear.data(), gear.size(), plan, PlanLength, nullptr, GearPlanSaveBytes));
    assert(number(plan[9], INT64_MAX) == INT64_MAX);
    const Scope scope{token(plan[1]), number(plan[2], UINT64_MAX), 17};
    GearMailbox mailbox;
    assert(mailbox.bind({scope, plan[1], plan[3], plan[4]}, plan, PlanLength));
    const auto row = plan + PlanLength - 6;
    const GearSelection last{RewardStages, token(row[1]), RewardOptions, row[4]};
    assert(mailbox.examine(scope, last, [&](const Offer& offer, const NativeItem& item) {
        return offer.uid == INT64_MAX - PlanRowCount + 1 && Text(item.itemId) == row[4] &&
               (fullWire ? item.wireBytes == 1024 : item.wireBytes < 1024);
    }));
}

int main(int argc, char** argv) {
    assert(argc == 5);
    verifySaveEvents(argv[1], argv[2]);
    verifyGearSave(argv[3], false);
    verifyGearSave(argv[4], true);
    using namespace gear_mailbox;
    std::array<std::string, PlanLength> owned{
        std::string(PlanMagic), std::string(32, '1'), "7", std::string(64, '2'), std::string(64, '3'),
        std::to_string(PlanRowCount)
    };
    for (unsigned i = 0; i < PlanRowCount; ++i) {
        auto row = owned.begin() + 6 + i * 6;
        row[0] = std::to_string(i / RewardOptions + 1);
        row[1] = std::string(32 - row[0].size(), '0') + row[0];
        row[2] = std::to_string(i % RewardOptions + 1);
        row[3] = std::to_string(3000000000ull + i);
        row[4] = "DesignDataItem:Id_Item_Synthetic_" + row[2];
        row[5] = "0801";
    }
    owned[PlanLength - 3] = "9223372036854775807";
    std::array<Text, PlanLength> plan{};
    for (unsigned i = 0; i < plan.size(); ++i) plan[i] = owned[i];
    Scope scope{token(plan[1]), 7, 17};
    GearPlanBinding binding{scope, plan[1], plan[3], plan[4]};
    GearMailbox mailbox;
    assert(!mailbox.bind(binding, plan.data(), plan.size() - 1));
    auto rejects = [&](unsigned field, Text replacement) {
        const auto original = plan[field];
        plan[field] = replacement;
        assert(!mailbox.bind(binding, plan.data(), plan.size()));
        plan[field] = original;
    };
    rejects(0, "DND3745.RglGear.Plan.2");
    rejects(5, "84");
    rejects(PlanLength - 5, plan[7]);
    rejects(PlanLength - 4, "19");
    rejects(PlanLength - 3, plan[9]);
    rejects(PlanLength - 3, "2147483647");
    rejects(PlanLength - 3, "9223372036854775808");
    rejects(PlanLength - 2, plan[PlanLength - 8]);
    rejects(PlanLength - 1, "80aaefg");
    assert(mailbox.bind(binding, plan.data(), plan.size()));
    assert(!mailbox.bind(binding, plan.data(), plan.size()));

    std::array<Text, 9> request{"DND3745.RglGear.Request.1", plan[1], plan[2], plan[3]};
    GearSelection selection{};
    const Text* selectedRow{};
    auto select = [&](unsigned stage, unsigned card, Text requestId) {
        selectedRow = plan.data() + 6 + 6 * ((stage - 1) * RewardOptions + card - 1);
        request[4] = selectedRow[0];
        request[5] = selectedRow[1];
        request[6] = selectedRow[2];
        request[7] = selectedRow[4];
        request[8] = requestId;
        selection = {static_cast<std::uint8_t>(stage), token(request[5]), static_cast<std::uint8_t>(card), request[7]};
    };
    unsigned calls = 0;
    auto outcome = NativeResult::Unchanged;
    auto add = [&](const Offer& offer, const NativeItem& item) noexcept {
        ++calls;
        assert(offer.uid == number(selectedRow[3], INT64_MAX));
        assert(offer.stage == selection.stage && offer.card == selection.option);
        assert(item.wireBytes == 2 && item.wire[0] == 8 && item.wire[1] == 1);
        assert(Text(item.itemId) == request[7]);
        return outcome;
    };
    auto claim = [&] { return mailbox.consume(scope, selection, request.data(), request.size(), add); };
    select(1, 1, "1");
    ++scope.pawn;
    assert(claim().result().empty() && calls == 0);
    --scope.pawn;
    selection.option = 19;
    request[6] = "19";
    assert(claim().result().empty() && calls == 0);
    select(1, 1, "1");
    assert(claim().result() == "retry" && calls == 1);
    assert(claim().result() == "retry" && calls == 1);
    select(1, 2, "1");
    assert(claim().result().empty() && calls == 1);
    for (unsigned card = 2; card <= RewardOptions; ++card) {
        const auto requestId = std::to_string(card);
        select(1, card, requestId);
        assert(claim().result() == "retry" && calls == card);
    }
    select(1, 18, "19");
    outcome = NativeResult::Added;
    assert(claim().result() == "granted" && calls == 19);
    request[8] = "20";
    assert(claim().result() == "granted" && calls == 19);
    select(1, 2, "21");
    assert(claim().result() == "blocked" && calls == 19);
    request[8] = "1";
    assert(claim().result().empty() && calls == 19);

    select(2, 13, "22");
    outcome = NativeResult::Unknown;
    assert(claim().result() == "blocked" && calls == 20);
    outcome = NativeResult::Added;
    request[8] = "23";
    assert(claim().result() == "blocked" && calls == 20);
    select(2, 3, "24");
    assert(claim().result() == "blocked" && calls == 20);
    for (unsigned stage = 3; stage <= RewardStages; ++stage) {
        const bool last = stage == RewardStages;
        const auto requestId = last ? std::string("2147483647") : std::to_string(stage + 22);
        select(stage, last ? RewardOptions : stage % RewardOptions + 1, requestId);
        assert(claim().result() == "granted" && calls == stage + 18);
    }
    assert(mailbox.stop(scope));
    assert(claim().result().empty() && calls == RewardStages + 18);
}

#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <string_view>

namespace portal_round {
using Address = std::uintptr_t;
using Name = Address;

template<class T> T Read(Address object, unsigned offset) {
    T value;
    std::memcpy(&value, reinterpret_cast<const void*>(object + offset), sizeof(value));
    return value;
}

Name GradeName(Address, const char16_t* value, unsigned units) {
    assert(units && value[units-1] == 0);
    static std::map<std::u16string, Name> names;
    return names.try_emplace(std::u16string(value, units - 1), names.size() + 1).first->second;
}
}

#if TEST_DUAL
#include "layout-dual.hpp"
#include "StageGrade3745.hpp"
#else
#include "layout-ordinary.hpp"
#endif

namespace dnd_round3701 {
struct Seal { const unsigned char* data; std::size_t length; };
static Seal seals[2]{};
static unsigned sealProbes{};

bool ReadVisitMarker(Address, const char16_t* path, void* destination, unsigned bytes, unsigned expected) {
    const std::u16string_view name(path);
    assert(bytes == expected);
    const auto suffix = name.substr(name.find_last_of(u'/'));
    const bool first = suffix == u"/DNDCourierSeal3744Visit1.sav";
    assert(first || suffix == u"/DNDCourierSeal3744Visit2.sav");
    ++sealProbes;
    const auto& seal = seals[first ? 0 : 1];
    if (bytes > seal.length) return false;
    std::memcpy(destination, seal.data, bytes);
    return true;
}
}

#include "FloorGrades3744.hpp"
#include "GradeResource3744.hpp"

using namespace dnd_round3701;

namespace {
struct ExpectedRule { const char* id; int ordinary; int rgl; int bit; };
#if TEST_DUAL
using dnd::rglike::Text;
#endif
#include "fixtures.inc"

struct Asset {
    Address padding[3]{};
    portal_round::Name name{};
};
static_assert(offsetof(Asset, name) == 0x18);

constexpr int originalGrade = 751;
State state{};
const Address image = reinterpret_cast<Address>(&state) - StateOffset;
unsigned rowsVerified{};
unsigned dedicated{};
static_assert(offsetof(State,gradeSealDigest)==32720);

template<std::size_t Size>
void supplySeal(unsigned slot, const unsigned char (&bytes)[Size]) {
    seals[slot] = {bytes, Size};
}

int select(const char* id, GradeInput input, Address level = 0, int original = originalGrade) {
    Asset asset;
    if (id) {
        const std::string_view name(id);
        const std::u16string wide(name.begin(), name.end());
        asset.name = portal_round::GradeName(image, wide.c_str(), static_cast<unsigned>(wide.size() + 1));
    }
    return ChooseGenerationGrade(image, reinterpret_cast<Address>(&asset), input, original, level);
}

const unsigned (&observations(unsigned floor))[194] {
    return floor == 2 ? state.infernoGradeObservations : state.gradeObservations[floor];
}

template<std::size_t Size>
void verifyRows(const ExpectedRule (&rows)[Size], unsigned floor, bool rgl, Address level, unsigned tier=1) {
    const auto& frame = observations(floor);
    const bool low = (rgl && tier==1) || state.normalDungeon;
    assert(RglTier3745(state)==(rgl?tier:0));
    const int fallback = (low ? 2021 : 3021) + static_cast<int>(floor);
    assert(IsRglGrade3745(state) == rgl);
    assert(FloorGrade(image, state, true, level) == fallback);
    assert(FloorGrade(image, state, false) == fallback);
    for (unsigned index = 0; index < Size; ++index) {
        const auto& row = rows[index];
        const bool spawner = std::string_view(row.id).substr(0, 11) == "Id_Spawner_";
        const auto input = spawner ? GradeInput::ListedSpawner : GradeInput::Loot;
        const int grade = low ? row.rgl : row.ordinary;
        const unsigned actual = grade ? grade : originalGrade;
        const bool special = rgl && tier==3 && row.bit>=0;
        const int expected = static_cast<int>(actual)+(special?4300:0);
        unsigned char digest[32];
        std::memcpy(digest,state.gradeSealDigest,sizeof(digest));
        if (special) {
            assert(spawner && expected==int(7321+floor));
            digest[16+row.bit/8] |= 1u<<(row.bit%8);
            ++dedicated;
        }
        assert(!frame[index]);
        assert(select(row.id, input, level) == expected);
        assert(frame[index] == (1u << 16 | actual));
        if(special) {
            assert(select(row.id, GradeInput::Monster, level)==expected);
            assert(frame[index] == (2u << 16 | actual));
        }
        assert(!std::memcmp(digest,state.gradeSealDigest,sizeof(digest)));
        ++rowsVerified;
    }
    assert(state.gradeCacheFloor == floor + 1);
    assert(state.gradeCatalog == (low ? rglCatalog : ordinaryCatalog));
    assert(state.gradeRevision == 1 && state.infernoGradeRevision == (floor == 2));
    assert(!frame[192] && !frame[193]);
    assert(select(rows[0].id, GradeInput::Invalid, level) == originalGrade);
    assert(select("Absent_Mixed_Spawner", GradeInput::ListedSpawner, level) == originalGrade);
    assert(select(nullptr, GradeInput::ListedSpawner, level) == originalGrade);
    assert(!frame[192] && !frame[193]);
    assert(select("Absent_Ordinary_Monster", GradeInput::Monster, level) == fallback);
    assert(select(nullptr, GradeInput::Loot) == fallback);
    assert(frame[192] == (1u << 16 | static_cast<unsigned>(fallback)));
    assert(frame[193] == (1u << 16 | static_cast<unsigned>(fallback)));
    for (unsigned index = Size; index < 192; ++index) assert(!frame[index]);
    if (tier==3) {
        assert(select("Id_Spawner_New_Monster_GiantBat",GradeInput::Loot)==fallback);
        assert(select("Id_Spawner_NotInTheCatalog",GradeInput::Monster,level)==fallback);
    }
}

void verifyReset(const Key& key) {
    assert(SameKey(key, state.key));
    assert(!state.inCrypt && !state.inInferno && !state.lastGradeLevel && !state.gradeCatalog);
    assert(!state.gradeCacheFloor && !state.gradeRevision && !state.infernoGradeRevision);
    for (unsigned floor = 0; floor < 3; ++floor)
        for (const auto word : observations(floor)) assert(!word);
    for (const auto byte : state.gradeSealDigest) assert(!byte);
}

void verifyInvalid() {
    const auto initialProbes = sealProbes;
    assert(ChooseGenerationGrade(image, 0, GradeInput::Loot, originalGrade, 0) == originalGrade);
    for (Key key : {Key{}, Key{1, 0, 3, 4}, Key{1, 0x80000000, 3, 4}, Key{1, 1, 0, 0}}) {
        state.key = key;
        assert(select(ruinsRows[0].id, GradeInput::Monster, 10) == originalGrade);
        assert(!FloorGrade(image, state, false));
        assert(!IsRglGrade3745(state));
    }
    assert(initialProbes == sealProbes && !state.gradeRevision && !state.gradeCacheFloor);
}

void verifyOrdinary(const LayoutInput& layout) {
    const int first = layout.reserved == 2021 ? 2021 : 3021;
    assert(ValidateInput(layout, layout.key));
    StorePlan(state, layout, 0, 1);
    assert(state.normalDungeon == (layout.reserved == 2021));
    assert(!IsRglGrade3745(state));
    verifyReset(layout.key);
    supplySeal(0, foreignFirst);
    assert(FloorGrade(image, state, true, 10) == first);
    supplySeal(0, staleFirst);
    assert(FloorGrade(image, state, false) == first);
    verifyRows(ruinsRows, 0, false, 10);

    supplySeal(0, validFirst);
    const auto prior = sealProbes;
    assert(FloorGrade(image, state, true, 10) == first);
    assert(sealProbes == prior);
    assert(FloorGrade(image, state, true, 11) == first + 1);
    assert(state.inCrypt && !state.inInferno);
    supplySeal(1, wrongVisit);
    verifyRows(cryptRows, 1, false, 11);
    supplySeal(1, wrongDigest);
    assert(FloorGrade(image, state, false) == first + 1);
    supplySeal(1, badHex);
    assert(FloorGrade(image, state, false) == first + 1);
    supplySeal(1, validSecond);
    assert(FloorGrade(image, state, true, 12) == first + 2);
    assert(state.inInferno);
    verifyRows(infernoRows, 2, false, 12);
    assert(observations(0)[192] == (1u << 16 | unsigned(first)));
    assert(observations(1)[192] == (1u << 16 | unsigned(first + 1)));
}

#if TEST_DUAL
using namespace dnd::rglike::stage_grade;
static_assert(Width == wireDeckWidth && DeckLength == wireDeckLength);
static_assert(firstRglDeck[0] == "DNDRGL3745.3" && secondRglDeck[0] == firstRglDeck[0]);

LayoutInput opening(Key key) {
    LayoutInput plan{};
    plan.magic = RglOpeningMagic;
    plan.key = key;
    plan.count = 1;
    plan.rows[0] = {RglOpeningBath, 2, 2, 0, 0, 0, 0};
    assert(ValidateInput(plan, key));
    auto wrongPlan = plan;
    wrongPlan.reserved = 2021;
    assert(!ValidateInput(wrongPlan, key));
    wrongPlan = plan;
    wrongPlan.rows[1].x = 1;
    assert(!ValidateInput(wrongPlan, key));
    auto wrongKey = key;
    ++wrongKey.generation;
    assert(!ValidateInput(plan, wrongKey));
    return plan;
}

void verifyHighTier(Key next, unsigned tier, const Text (&deck)[DeckLength],const Text (&requests)[15][9]) {
    const unsigned priorProbes=sealProbes;
    next.generation+=tier+2;
    next.matchLow+=tier+2;
    StorePlan(state,opening(next),1,2);
    verifyReset(next);
    Text mixed[DeckLength];
    std::memcpy(mixed,deck,sizeof(mixed));
    mixed[6+14*Width+2]="inferno";
    assert(!validate(requests[0],mixed).stage);
    mixed[6+14*Width+2]="inferno:T4";
    assert(!validate(requests[14],mixed).stage);
    for(unsigned stage=1;stage<=15;++stage) {
        const auto plan=validate(requests[stage-1],deck);
        const unsigned floor=1+(stage-1)/5;
        assert(plan.stage==stage && plan.tier==tier && plan.floor==floor);
        assert(plan.code()==(floor==1?"3021":floor==2?"3022":"3023"));
        state.gradeSealDigest[2]=stage>10 ? 10 : 5;
        assert(apply(state,true,plan));
        assert(state.gradeSealDigest[2]==(stage>10 ? 10 : 5));
        assert(!apply(state,true,{stage,plan.option,floor,5-tier}));
        assert(RglTier3745(state)==tier);
        assert(FloorGrade(image,state,true,stage)==int(3020+floor));
        assert(FloorGrade(image,state,false)==int(3020+floor));
        if (stage==1) verifyRows(ruinsRows,0,true,stage,tier);
        if (stage==6) verifyRows(cryptRows,1,true,stage,tier);
        if (stage==11) verifyRows(infernoRows,2,true,stage,tier);
    }
    assert(sealProbes==priorProbes);
}

void verifyRglike(const LayoutInput& prior) {
    auto next = prior.key;
    ++next.generation;
    ++next.matchLow;
    const auto rgl = opening(next);
    assert(CanAdopt(rgl.key, prior.key, true, 1, 2));
    StorePlan(state, rgl, 1, 2);
    assert(!state.normalDungeon);
    verifyReset(next);

    Text staleDeck[DeckLength];
    std::memcpy(staleDeck, firstRglDeck, sizeof(staleDeck));
    staleDeck[0] = "DNDRGL3745.2";
    assert(!validate(firstRglRequests[0], staleDeck).stage);
    assert(!validate(secondRglRequests[0], firstRglDeck).stage);
    Text invalidRequest[9];
    std::memcpy(invalidRequest, firstRglRequests[0], sizeof(invalidRequest));
    invalidRequest[6] = "4";
    assert(!validate(invalidRequest, firstRglDeck).stage); // Reward bank positions cannot select rooms.
    std::memcpy(invalidRequest, firstRglRequests[14], sizeof(invalidRequest));
    invalidRequest[6] = "2";
    assert(!validate(invalidRequest, firstRglDeck).stage); // The final stage has only its arena.

    for (unsigned stage : {5u, 10u}) {
        const auto* row = firstRglDeck + 6 + Width * (stage - 1);
        std::memcpy(invalidRequest, firstRglRequests[stage - 1], sizeof(invalidRequest));
        constexpr Text options[]{"1", "2", "3"};
        for (unsigned option = 1; option <= 3; ++option) {
            invalidRequest[6] = options[option - 1];
            invalidRequest[7] = row[7 + 17 * (option % 3)];
            assert(!validate(invalidRequest, firstRglDeck).stage);
            invalidRequest[7] = row[7 + 17 * (option - 1)];
            assert(validate(invalidRequest, firstRglDeck).option == option);
        }
        std::memcpy(staleDeck, firstRglDeck, sizeof(staleDeck));
        staleDeck[6 + Width * (stage - 1) + 3] = "boss";
        assert(!validate(invalidRequest, staleDeck).stage);
    }

    // Valid ordinary-shaped marker fixtures are still present. The RGL path never reads them.
    const unsigned priorProbes = sealProbes;
    for (unsigned stage = 1; stage <= 15; ++stage) {
        const unsigned floor = 1 + (stage - 1) / 5;
        const Address level = 20 + stage;
        const auto admission = validate(firstRglRequests[stage - 1], firstRglDeck);
        assert(admission.stage == stage && admission.floor == floor);
        assert(admission.option == (stage == 15 ? 1 : stage == 5 ? 2 : stage == 10 ? 3 : (stage - 1) % 3 + 1));
        assert(apply(state, true, admission));
        assert(FloorGrade(image, state, true, level) == static_cast<int>(2020 + floor));
        assert(FloorGrade(image, state, false) == static_cast<int>(2020 + floor));
        assert(!apply(state, true, {stage, admission.option % 3 + 1, floor}));
        assert(!apply(state, true, {stage, 1, floor % 3 + 1}));
        if (stage > 1) assert(!apply(state, true, {stage - 1, 1, 1 + (stage - 2) / 5}));
        if (stage == 1) verifyRows(ruinsRows, 0, true, level);
        if (stage == 6) verifyRows(cryptRows, 1, true, level);
        if (stage == 11) verifyRows(infernoRows, 2, true, level);
    }
    assert(!apply(state, true, {16, 1, 3}));
    assert(!apply(state, false, {15, 1, 3}));
    assert(priorProbes == sealProbes);
    assert(observations(0)[192] == (1u << 16 | 2021u));
    assert(observations(1)[192] == (1u << 16 | 2022u));

    // The same running process returns to the ordinary catalog, then starts over at RGL stage 1.
    auto ordinary = prior;
    ordinary.reserved = 0;
    ordinary.key = next;
    ++ordinary.key.generation;
    ++ordinary.key.matchLow;
    assert(ValidateInput(ordinary, ordinary.key));
    assert(CanAdopt(ordinary.key, rgl.key, true, 2, 3));
    StorePlan(state, ordinary, 2, 3);
    assert(!state.normalDungeon);
    verifyReset(ordinary.key);
    verifyRows(ruinsRows, 0, false, 70);
    assert(!state.inCrypt); // Old markers cannot advance the new ordinary round.

    next = ordinary.key;
    ++next.generation;
    ++next.matchLow;
    const auto nextRgl = opening(next);
    assert(CanAdopt(nextRgl.key, ordinary.key, true, 3, 4));
    StorePlan(state, nextRgl, 3, 4);
    verifyReset(next);
    assert(!validate(firstRglRequests[0], secondRglDeck).stage);
    assert(!apply(state, false, validate(firstRglRequests[14], firstRglDeck)));
    assert(apply(state, true, validate(secondRglRequests[0], secondRglDeck)));
    verifyRows(ruinsRows, 0, true, 71);
}
#else
void verifyCompiledOut(LayoutInput layout) {
    ++layout.key.matchLow;
    ++layout.key.generation;
    layout.magic = 0x3130304c47524c44ULL; // One-room format is outside this build.
    layout.count = 1;
    assert(!ValidateInput(layout, layout.key));
    StorePlan(state, layout, 1, 2);
    verifyReset(layout.key);
    verifyRows(ruinsRows, 0, false, 70); // Even a one-room state cannot activate the feature.
}
#endif
}

int main() {
    verifyInvalid();
    LayoutInput ordinary;
    static_assert(sizeof(ordinary) == sizeof(ordinaryLayout));
    std::memcpy(&ordinary, ordinaryLayout, sizeof(ordinary));
    assert(ordinary.reserved == 0);
    for (unsigned invalid : {1u, 2022u, 2023u, 3021u, 0xffffffffu}) {
        auto malformed = ordinary;
        malformed.reserved = invalid;
        assert(!ValidateInput(malformed, malformed.key));
    }
    verifyOrdinary(ordinary);
    ++ordinary.key.nonce; // Independent session reusing the same sealed-visit fixtures.
    ordinary.reserved = 2021;
    verifyOrdinary(ordinary);
#if TEST_DUAL
    verifyRglike(ordinary);
    verifyHighTier(ordinary.key,2,highRglDeck,highRglRequests);
    verifyHighTier(ordinary.key,3,nightmareRglDeck,nightmareRglRequests);
    assert(dedicated==64);
    for(unsigned i=16;i<24;++i) assert(state.gradeSealDigest[i]==255);
    std::printf("Nightmare: %u dedicated floor/spawner pairs, complete 64-bit audit bitmap\n",dedicated);
    ++ordinary.key.generation;
    StorePlan(state,ordinary,1,2);
    verifyReset(ordinary.key);
    assert(!RglTier3745(state));
#else
    ordinary.reserved = 0;
    verifyCompiledOut(ordinary);
#endif
    std::printf("%s build: %u named selections plus fallback, invalid inputs and round/floor isolation\n",
                TEST_DUAL ? "Dual-mode" : "Ordinary-only", rowsVerified);
}

// Only the generated SpawnerInput function and the project's ResourceGrade are under test.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

using Address = uintptr_t;
struct State {
    unsigned inCrypt, inInferno, gradeRevision, gradeCatalog, gradeCacheFloor, infernoGradeRevision;
    unsigned gradeObservations[2][194], infernoGradeObservations[194];
    Address gradeNames[140];
};
#include "rules.inc"
#include "GradeResource3744.hpp"
using namespace dnd_round3701;

static const char* context = "invalid fixtures";
#define CHECK(test) do { if (!(test)) { fprintf(stderr, "%s line %d: %s\n", context, __LINE__, #test); abort(); } } while (0)

// Fictional tokens stand in for the generated classifier's reads. Each digit
// supplies two booleans, with bit 0 for MonsterId and bit 1 for PropsId.
static const char* shape;
static int count;
static constexpr Address resourceToken = 1, arrayToken = 2;
template<class T> static T Read(Address token, unsigned field) {
    if (token == resourceToken) {
        if (field == 0x70) return T(count);
        CHECK(field == 0x68);
        return T(shape ? arrayToken : 0);
    }
    CHECK(shape && token >= arrayToken && (token - arrayToken) % 0xe8 == 0);
    const unsigned i = (token - arrayToken) / 0xe8;
    CHECK(i < unsigned(count) && (field == 0x68 || field == 0x90));
    return T((shape[i] - '0') & (field == 0x68 ? 1 : 2));
}
#include "classifier.inc"

struct Target { int slot, grade; };
struct Fixture { const char* id; const char* digits; bool pure; Target floors[3]; };
static const Fixture fixtures[] = {
#include "cases.inc"
};

// String content provides a stable identity across floor cache changes.
static Address name(const char* id) {
    Address n = 5381;
    for (; *id; ++id) n = n * 33 + unsigned(*id);
    return n;
}

int main() {
    State state{};
    CHECK(SpawnerInput(0) == GradeInput::Invalid);
    count = 1;
    CHECK(SpawnerInput(resourceToken) == GradeInput::Invalid);
    shape = "1";
    const int invalidCounts[] = {0, -1, 1025};
    for (int n : invalidCounts) {
        count = n;
        CHECK(SpawnerInput(resourceToken) == GradeInput::Invalid);
    }
    CHECK(ResourceGrade(state, 99, GradeInput::Invalid, 77, 999, name) == 77);
    CHECK(!state.gradeRevision && !state.gradeCacheFloor);

    for (unsigned floor = 0; floor < 3; ++floor) {
        state.inCrypt = floor > 0;
        state.inInferno = floor == 2;
        auto& observed = floor == 2 ? state.infernoGradeObservations : state.gradeObservations[floor];
        const auto* rules = floor == 2 ? gradeConfig::infernoRules :
            floor == 1 ? gradeConfig::cryptRules : gradeConfig::ruinsRules;
        const unsigned size = floor == 2 ? sizeof(gradeConfig::infernoRules) / sizeof(*rules) :
            floor == 1 ? sizeof(gradeConfig::cryptRules) / sizeof(*rules) : sizeof(gradeConfig::ruinsRules) / sizeof(*rules);
        unsigned expected[194]{};
        unsigned named = 0, fixed = 0, preserved = 0, fallback = 0;
        for (const auto& fixture : fixtures) {
            context = fixture.id;
            shape = fixture.digits;
            count = int(strlen(shape));
            const auto input = SpawnerInput(resourceToken);
            CHECK(input == (fixture.pure ? GradeInput::Monster : GradeInput::ListedSpawner));
            const auto target = fixture.floors[floor];
            const int original = 81;
            const int unknown = 901 + int(floor);
            const int actual = ResourceGrade(state, name(context), input, original, unknown, name);
            if (target.slot >= 0) {
                CHECK(unsigned(target.slot) < size && rules[target.slot].spawner);
                CHECK(!strcmp(rules[target.slot].id, context));
                CHECK(actual == (target.grade ? target.grade : original));
                expected[target.slot] = (1u << 16) | unsigned(actual);
                ++named;
                if (!target.grade) ++fixed;
            } else if (fixture.pure) {
                CHECK(actual == unknown);
                expected[192] = (++fallback << 16) | unsigned(unknown);
            } else {
                CHECK(actual == original);
                ++preserved;
            }
        }
        for (unsigned i = 0; i < size; ++i) {
            context = rules[i].id;
            if (rules[i].spawner) {
                CHECK(expected[i] != 0);
                continue;
            }
            CHECK(ResourceGrade(state, name(context), GradeInput::ListedSpawner, 127, 999, name) == 127);
            const auto actual = ResourceGrade(state, name(context), GradeInput::Loot, 72, 999, name);
            CHECK(actual == (rules[i].grade ? rules[i].grade : 72));
            expected[i] = (1u << 16) | unsigned(actual);
        }
        CHECK(named && preserved && fallback && !memcmp(expected, observed, sizeof(expected)));
        CHECK(state.gradeCacheFloor == floor + 1 && state.gradeCatalog == gradeConfig::catalog);
        CHECK(state.gradeRevision && state.infernoGradeRevision == (floor == 2));
        printf("floor %u: %u named spawners (%u fixed), %u ordinary fallbacks, %u preserved, %u loot rules\n",
               floor + 1, named, fixed, fallback, preserved, size - named);
    }
}

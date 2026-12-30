#include "../../ue_gear/CarryLimit3745.hpp"
#include <assert.h>
#include <stdio.h>
using namespace rgl_carry3745;
using U = unsigned long long;

struct Route { unsigned enable, status; U nonce, consumedGeneration; unsigned char matchHash[16]; };
struct Key { U nonce, generation, matchLow, matchHigh; };
struct Owner { U nonce; };

int main() {
    Route route {1, 100, 13, 57, {}};
    Owner owner {13};
    Key key {13, 57, 0x0706050403020100ULL, 0x0f0e0d0c0b0a0908ULL};
    for (unsigned i = 0; i < 16; ++i) route.matchHash[i] = i;
    assert(sameLease(true, key, route, owner));
    assert(!sameLease(false, key, route, owner));
    assert(!sameLease(true, key, route, Owner{17}));
    auto old = key;
    old.generation--;
    assert(!sameLease(true, old, route, owner));
    for (unsigned i = 0; i < 16; ++i) {
        Route invalid = route;
        invalid.matchHash[i] ^= 1;
        assert(!sameLease(true, key, invalid, owner));
    }
    unsigned cases = 0;
    for (unsigned bag = 0; bag < 72; ++bag) {
        for (unsigned equip = 0; equip < 27; ++equip) {
            bool queried = false;
            const auto lease = [&] {queried = true; return sameLease(true, key, route, owner);};
            const auto oldLimit = bag + equip <= 64;
            const auto wide = canAppend<70>(3, bag, bag, equip, lease);
            assert(wide == (oldLimit || (bag <= 50 && equip <= 20)));
            assert(queried == (wide && !oldLimit));
            assert(canAppend<64>(3, bag, bag, equip, lease) == oldLimit);
            assert(canAppend<70>(3, bag, bag, equip, []{return false;}) == oldLimit);
            assert(canAppend<70>(2, bag, bag, equip, lease) == oldLimit);
            assert(canAppend<70>(3, bag, bag + 1, equip, lease) == oldLimit);
            ++cases;
        }
    }
    assert(!canAppend<70>(3, ~0u, ~0u, 10, []{return true;}));
    assert(!canAppend<70>(3, 50, 50, ~0u, []{return true;}));
    printf("%u C++ admission shapes, lease and overflow checks passed.\n", cases);
}

#pragma once

namespace rgl_carry3745 {

// Keep the original limit for an ordinary capture. The only legal extension
// follows a complete bag read, when appending validated equipment.
template<unsigned Capacity, class Bound>
inline bool canAppend(unsigned inv, unsigned written, unsigned bag, unsigned count, Bound bound) {
    static_assert(Capacity == 64 || Capacity == 70);
    if (written > Capacity || count > Capacity - written) return false;
    if (written + count <= 64) return true;
    return inv == 3 && written == bag && bag <= 50 && count <= 20 && bound();
}

// The layout producer and the consumed input route must name the same round.
template<class Key, class Route, class Owner>
inline bool sameLease(bool opening, const Key& key, const Route& route, const Owner& owner) {
    if (!opening || route.enable != 1 || route.status != 100 || !route.nonce ||
        route.nonce != owner.nonce || key.nonce != route.nonce || !key.generation ||
        key.generation != route.consumedGeneration) return false;
    const unsigned long long halves[2] = {key.matchLow, key.matchHigh};
    for (unsigned i = 0; i < 16; ++i)
        if (route.matchHash[i] != static_cast<unsigned char>(halves[i / 8] >> (8 * (i % 8)))) return false;
    return true;
}

} // namespace rgl_carry3745

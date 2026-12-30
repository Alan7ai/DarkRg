#pragma once

// Known families retain their existing per-family initialization behavior.
// Newly configured monsters and NPCs use the existing generic native path.
inline bool ConfiguredSpawnFamily3727(bool recognized, bool configuredMonster, unsigned& family) {
 if (!configuredMonster) return false;
 if (!recognized) family = 15;
 return true;
}

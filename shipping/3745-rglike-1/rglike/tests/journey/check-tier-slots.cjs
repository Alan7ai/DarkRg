'use strict';
// Verify the BP-authored slots through the same reader that reserves a match.
const assert=require('node:assert/strict');
const path=require('node:path');
const {readLobbyTier}=require('../../entry/barbarian-entry.cjs');
const work=path.resolve(__dirname,'../../../research/lower-floor-3744/Saved/Package3744');
for (const tier of [1,2,3]) {
    const directory=path.join(work,'tier-'+tier);
    assert.equal(readLobbyTier('2000-01-01T00:00:00Z',directory),tier);
    assert.equal(readLobbyTier('2100-01-01T00:00:00Z',directory),1);
}
console.log('Native editor menu saves verified by the match reader for all three tiers');

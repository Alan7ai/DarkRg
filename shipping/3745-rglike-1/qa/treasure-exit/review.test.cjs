'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {review} = require('./review.cjs');
const room = require('../../framework/layout/inferno-markers.json').Id_DungeonModule_DemonOverseersDominion.D.path;
const portal = room + '_LevelInstance_42.Inferno_DemonOverseersDominion_D:PersistentLevel.BP_EndlessPortalEscape_C_0';
const rows = ['Placed','Opened','Contact','Accepted'].map(stage => 'TreasureExit'+stage+'3745='+portal);
const arrived = '@inferno-arrive 91';

test('only the active instance can report a handoff', () => {
    assert.deepEqual(review([arrived,...rows]),
        {arrived:true,registered:1,opened:1,contacts:1,accepted:1,rejected:0});
    const bad = review([arrived,...rows.slice(0,3),rows[3].replace('_42.', '_43.'), 'CryptStairHelperAccepted=other']);
    assert.equal(bad.accepted, 0);
    assert.equal(bad.rejected, 1);
});

test('no inference from unloaded, unopened, unrelated or duplicate events', () => {
    assert.equal(review(rows).accepted, 0);
    assert.equal(review([arrived,rows[0],rows[2],rows[3]]).accepted, 0);
    assert.equal(review([arrived,...rows,rows[3]]).rejected, 1);
    assert.equal(review([arrived,...rows.map(row => row.replace('EndlessPortalEscape', 'PedestalPortalScrollEscape'))]).registered, 0);
});

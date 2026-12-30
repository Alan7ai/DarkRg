'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const {exitMapEvents} = require('../../../framework/core/bridge.cjs');
const {createPlan} = require('../../../framework/core/session.cjs');
const {Spatial, transform} = require('../../../framework/core/spatial.cjs');
const {three} = require('../../../framework/layout/campaign.cjs');
const {buildDeck, deckEvents, readDeck} = require('../../core/plan.cjs');
const {floors} = require('../../rooms/rooms.json');
const {rooms: previews} = require('../../rooms/preview/room-previews.json');

const catalog = new Map(Object.values(floors).flatMap(({normal, boss}) =>
    [...normal, ...boss].map(room => [room.id, room])));
const hold = [-18000, 0, 2400];
const opening = [0, 0, 0];

function deck(sample) {
    const identity = {
        matchKey: (sample + 1).toString(16).padStart(32, '0'),
        generation: sample + 1,
        planDigest: 'a'.repeat(64),
    };
    return readDeck(deckEvents(buildDeck({seed: `map-${sample}`, identity})));
}

function localize(location, origin) {
    return location.map((axis, index) => axis - origin[index]);
}

function near(actual, expected) {
    assert.equal(actual.length, expected.length);
    actual.forEach((value, index) => assert(Math.abs(value - expected[index]) < 1e-9,
        `${actual} != ${expected}`));
}

test('all offered single-room geometries can use the same verified thumbnail identity on landing', () => {
    const covered = new Set();
    for (let sample = 0; sample < 8; sample++) {
        for (const {index, floor, kind, rooms} of deck(sample).stages) {
            if (index === 5 || index === 10) {
                assert.equal(kind, 'choice');
                assert.equal(rooms.length, 3);
                assert(rooms.every(card => card.boon && card.boonLabel && card.boonText));
            }
            for (const [position, card] of rooms.entries()) {
                const room = catalog.get(card.id);
                assert(room, card.id);
                assert.deepEqual(room.size, [1, 1], card.id);
                assert.equal(previews[card.id].floor, floor, card.id);
                const expectedKind = kind === 'boss' || kind === 'choice' && position === 2 ? 'boss' : 'normal';
                assert.equal(previews[card.id].kind, expectedKind, card.id);
                assert.equal(card.pathA, room.layers.A, card.id);
                assert.equal(card.pathD, room.layers.D, card.id);
                assert.equal(card.pathS, room.layers.S, card.id);
                const thumbnail = previews[card.id].thumbnail;
                assert.equal(thumbnail.class, 'Texture2D', card.id);
                assert.equal(thumbnail.packagePath, room.mapImage, card.id);
                assert.equal(thumbnail.objectPath, `${room.mapImage}.${room.mapImage.split('/').at(-1)}`, card.id);
                assert.equal(thumbnail.rotationDegrees, 0, card.id);
                covered.add(card.id);
            }
        }
    }
    assert.deepEqual(covered, new Set(catalog.keys()));
});

test('every actual stage origin supports local one-cell projection and rejects the preceding room and hold', () => {
    let previous;
    for (const stage of deck(0).stages) {
        const room = catalog.get(stage.rooms[0].id);
        const origin = [Number(stage.originX), Number(stage.originY), 0];
        const module = {instanceId: stage.nonce, cells: [[0, 0]], size: room.size,
            mapImage: room.mapImage, exits: [], world: {location: origin, yaw: 0}};
        const spatial = new Spatial({grid: [1, 1], cellPitch: 3200,
            geometry: {gridYaw: 0, navigation: []}, modules: [module]});
        const {tiles, markers} = spatial.manifest();
        assert.equal(tiles[0].texture, previews[room.id].thumbnail.packagePath);
        near(tiles[0].center, [150, 150]);
        near(tiles[0].size, [267.2, 267.2]);
        assert.deepEqual(markers, []);

        const north = transform(module, [800, 0, 31]);
        const east = transform(module, [0, 800, -21]);
        near(spatial.map(localize(north, origin), 0), [150, 83.2, 0]);
        near(spatial.map(localize(east, origin), 90), [216.8, 150, 90]);
        near(spatial.mini(localize(east, origin), localize(origin, origin), 446), [446, 223]);
        near(spatial.mini(localize(north, origin), localize(north, origin), 446), [223, 223]);
        assert.equal(spatial.at(localize(origin, origin)), module);
        assert.equal(spatial.at(localize(opening, origin)), null);
        assert.equal(spatial.at(localize(hold, origin)), null);
        assert.notDeepEqual(spatial.map(origin), spatial.map(localize(origin, origin)));
        if (previous) {
            assert.notEqual(module.instanceId, previous.instanceId);
            assert.equal(spatial.at(localize(previous.world.location, origin)), null);
        }
        previous = module;
    }
});

test('an ordinary exit can match the RGL launch identity and land inside an active cell', () => {
    const seed = '0';
    const ordinary = createPlan({seed, campaign: three});
    const identity = {matchKey: 'a'.repeat(32), generation: 1, planDigest: ordinary.sha256};
    const rgl = deckEvents(buildDeck({seed, identity}));
    const exits = exitMapEvents(ordinary, identity.matchKey, identity.generation);
    assert.deepEqual(exits.slice(1, 4), rgl.slice(1, 4));
    assert.notEqual(exits[0], rgl[0]);

    const markers = exits.slice(4).map(row => row.split('|'));
    const intersecting = readDeck(rgl).stages.filter(stage => markers.some(([floor, , x, y]) =>
        floor === stage.floor && Math.abs(Number(x) - Number(stage.originX)) < 1600 &&
        Math.abs(Number(y) - Number(stage.originY)) < 1600));
    assert(intersecting.length > 0, 'fixture must demonstrate that clipping by room bounds is insufficient');
});

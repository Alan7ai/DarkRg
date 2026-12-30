'use strict';
const {resolveGrades, SOURCE_NAMES} = require('./grades.cjs');
const {encodeSlot} = require('../layout/slot.cjs');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const activePolicies = require('./active-grades.json');

// Account for the exact, versioned save envelope written by the local server.
const key = '0123456789abcdef'.repeat(2);
const serial = '1876543201';
const marker = encodeSlot(['DNDSEAL3744.1', key, serial, 'd'.repeat(64), '1']);
const start = marker.indexOf('DNDSEAL3744.1');
const match = marker.indexOf(key);
const generation = marker.indexOf(serial);
assert(start > 0 && match > start && generation > match);

function checkSharedResources(floor, resources) {
    const byName = new Map();
    for (const resource of resources) {
        // Unreal FName equality ignores spelling case.
        const key = resource.id.toLowerCase();
        const existing = byName.get(key);
        if (existing && existing.grade !== resource.grade) {
            throw new RangeError(`Ambiguous native grade for ${floor}/${resource.id}: ` +
                `${existing.source} selects ${existing.grade}, ${resource.source} selects ${resource.grade}`);
        }
        byName.set(key, resource);
    }
}

function buildClientGrades(policies = activePolicies) {
    const settings = {};
    const resources = {};
    for (const floor of ['ruins', 'crypt', 'inferno']) {
        const {sources} = resolveGrades(floor, Object.hasOwn(policies, floor) ? policies[floor] : undefined);
        settings[floor] = {};
        resources[floor] = [];
        for (const source of SOURCE_NAMES) {
            const {requested, resolved, evidence} = sources[source];
            if (resolved === null) {
                throw new RangeError(`Unsupported native grade ${requested} for ${floor}/${source}`);
            }
            settings[floor][source] = resolved;
            const nativeFixed = new Set(evidence.nativeFixed);
            for (const id of evidence.resources) {
                resources[floor].push({id, source, grade: nativeFixed.has(id) ? 0 : resolved});
            }
        }
        checkSharedResources(floor, resources[floor]);
    }
    const catalogHash=createHash('sha256').update(JSON.stringify(resources)).digest('hex');
    return {settings, resources, catalogHash, start, match, generation};
}

if (require.main === module) console.log(JSON.stringify(buildClientGrades()));

module.exports = {buildClientGrades, checkSharedResources};

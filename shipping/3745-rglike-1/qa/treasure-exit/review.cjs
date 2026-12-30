'use strict';
// Only replay the archived native contact and local handoff. A final receipt
// by itself cannot distinguish the treasure portal from another blue exit.
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const room = require('../../framework/layout/inferno-markers.json').Id_DungeonModule_DemonOverseersDominion.D.path;
const actor = /^(?:_LevelInstance_\d+)?\.Inferno_DemonOverseersDominion_D:PersistentLevel\.BP_EndlessPortalEscape_C(?:_\d+)?$/;

function review(rows) {
    const result = {arrived:false, registered:0, opened:0, contacts:0, accepted:0, rejected:0};
    let gate, opened, pending;
    for (const row of rows) {
        if (row.startsWith('@inferno-arrive ')) result.arrived = true;
        const match = /^TreasureExit(Placed|Opened|Contact|Accepted)3745=(.+)$/.exec(row);
        if (!match) continue;
        const [, stage, value] = match;
        if (!result.arrived || !value.startsWith(room) || !actor.test(value.slice(room.length))) {
            result.rejected++;
        } else if (stage === 'Placed') {
            gate = value;
            opened = pending = false;
            result.registered++;
        } else if (value !== gate) {
            result.rejected++;
        } else if (stage === 'Opened') {
            opened = true;
            result.opened++;
        } else if (stage === 'Contact' && opened) {
            pending = true;
            result.contacts++;
        } else if (stage === 'Accepted' && pending) {
            pending = false;
            result.accepted++;
        } else result.rejected++;
    }
    return result;
}

if (require.main === module) {
    try {
        const runs = path.resolve(__dirname, '../../runtime/runs');
        const pattern = /^InventoryRoundtrip-\d{8}-\d{9}$/;
        const name = process.argv[2] === 'latest' ? fs.readdirSync(runs).filter(n => pattern.test(n)).sort().at(-1) : process.argv[2];
        if (!pattern.test(name)) throw Error();
        const file = path.join(runs, name, 'crypt-transit-3744.sav');
        const stat = fs.lstatSync(file);
        if (!stat.isFile() || stat.size > 16 * 1024 ** 2 || fs.realpathSync.native(file).toLowerCase() !== file.toLowerCase())
            throw Error();
        console.log(JSON.stringify({name, ...review(decodeSlot(fs.readFileSync(file)))}, null, 2));
    } catch {
        console.error('Expected latest or an archived InventoryRoundtrip session with its transit slot.');
        process.exitCode = 1;
    }
}
module.exports = {review};

'use strict';

// Inspect one archived scene record. Do not infer a touched stair from an
// open gate or attribute a later red portal's landing to an earlier attempt.
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');

function summarize(rows) {
    const stairs = new Map();
    const result = {ruinsScan:null, stairs:[], route:null, landed:false};
    let source = null;
    for (const row of rows) {
        if (row.startsWith('@inferno-arrive ')) break;
        const offset = row.indexOf('=');
        if (offset < 0) continue;
        const label = row.slice(0, offset), raw = row.slice(offset+1);
        if (label === 'RuinsDownScan3745' && ['reset','missing-class','missing-instance'].includes(raw))
            result.ruinsScan = raw;
        if (label === 'CryptRedPortalContact') source = 'portal';
        if (label === 'CryptTransitRequested') result.route = source;
        if (label === 'CryptTransitLanded') result.landed = true;
        if (!label.startsWith('CryptDownStair')) continue;
        const [actor, ...fields] = raw.split('|');
        if (!/:PersistentLevel\.BP_FixedStairDown_C_\d+$/.test(actor)) continue;
        if (label === 'CryptDownStairPlaced' && !stairs.has(actor)) {
            const item = {stair: stairs.size+1, observations:[], touches:0};
            stairs.set(actor, item);
            result.stairs.push(item);
        }
        const item = stairs.get(actor);
        if (!item) continue;
        if (label === 'CryptDownStairTouched') {
            item.touches++;
            source = item.stair;
            continue;
        }
        const stage = label.slice('CryptDownStair'.length);
        if (!['Scheduled','EarlyOpen','BeforeDeadline','NearProbe','Ready','StillClosed'].includes(stage)) continue;
        const data = Object.fromEntries(fields.map(s=>[s.slice(0,s.indexOf('=')),s.slice(s.indexOf('=')+1)]));
        const delta = Number(data.time)-Number(data.deadline);
        const query = /^(true|false)$/i.test(data.query) ? /^true$/i.test(data.query) : null;
        item.observations.push({stage, secondsFromDeadline:Number.isFinite(delta) ? +delta.toFixed(3) : null,
            overlapProfile:data.profile ? data.profile === 'DCCharacterOverlap' : null, query});
    }
    return result;
}

if (require.main === module) {
    try {
        const name = process.argv[2];
        if (!/^InventoryRoundtrip-\d{8}-\d{9}$/.test(name)) throw Error();
        const file = path.resolve(__dirname, '../../runtime/runs', name, 'crypt-transit-3744.sav');
        const stat = fs.lstatSync(file);
        if (!stat.isFile() || stat.size > 16*1024**2 || fs.realpathSync.native(file).toLowerCase() !== file.toLowerCase())
            throw Error();
        console.log(JSON.stringify(summarize(decodeSlot(fs.readFileSync(file))),null,2));
    } catch {
        console.error('Expected a completed InventoryRoundtrip session with an archived transit slot.');
        process.exitCode = 1;
    }
}
module.exports = {summarize};

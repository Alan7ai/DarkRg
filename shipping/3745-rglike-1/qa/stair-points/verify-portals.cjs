'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const {turn} = require('../../framework/layout/campaign.cjs');
const sources = require('../../framework/layout/sources.json');
const records = require('./portal-owners.json');
const output = {};
for (const floor of ['ruins', 'inferno']) {
    let total = 0, changed = 0, outside = 0;
    for (const m of getCatalog(floor).modules) {
        for (const layer of Object.keys(m.layers)) {
            const points = m.portalPoints.filter(p => p.layer === layer);
            if (!points.length) continue;
            const data = records.find(r => r.moduleId === m.moduleId && r.layer === layer);
            assert.equal(data.hash, m.layerSha256[layer]);
            assert.equal(data.components.length, points.length);
            const rows = [];
            for (const p of points) {
                const matches = data.components.filter(c => c.owner === p.exportIndex);
                assert.equal(matches.length, 1);
                const {body} = matches[0];
                const offset = /^6802180[35]2B03FFFF6045/.test(body) ? 10 :
                    /^05029A04070301/.test(body) ? 7 : null;
                assert.ok(offset);
                const bytes = Buffer.from(body, 'hex');
                const xyz = [0,8,16].map(i => Math.round(bytes.readDoubleLE(offset+i) * 1000)/1000 + 0);
                assert.ok(xyz.every(Number.isFinite));
                total++;
                if (!m.footprint.some(cell => {
                    const [u,v] = turn(cell, sources[floor].gridYaw);
                    return Math.abs(xyz[0] - 3200*u) <= 1600 && Math.abs(xyz[1] - 3200*v) <= 1600;
                })) outside++;
                if (xyz.some((x,i)=> x !== p.location?.[i])) changed++;
                rows.push([p.exportIndex, p.actorNumber, ...xyz]);
            }
            (output[m.moduleId] ??= {})[layer] = {sha256:data.hash, rows};
        }
    }
    console.log({floor,total,changed,outside});
    assert.equal(outside, 0);
}
fs.writeFileSync(path.join(__dirname,'extra.json'), JSON.stringify(output)+'\n');

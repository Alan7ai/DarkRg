'use strict';

const {existsSync, readFileSync, writeFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {createHash} = require('node:crypto');

const source = 'research/evidence/loot-quality-audit-20261107/loot-assets.json';
// Source archives can be bundled with a candidate or shared by the checkout.
function sourceFile() {
    const bundled = resolve(__dirname, '../..', source);
    return existsSync(bundled) ? bundled : resolve(__dirname, '../../../..', source);
}

function buildLootIndex(output = resolve(__dirname, 'loot-grades.json')) {
    const input = readFileSync(sourceFile());
    const groups = {};
    const seen = new Set();
    for (const {data} of JSON.parse(input.toString('utf8').replace(/^\uFEFF/, ''))) {
        if (data?.Type !== 'DCLootDropGroupDataAsset') continue;
        const key = data.Name.toLowerCase();
        if (seen.has(key)) throw new Error('Duplicate loot group: ' + data.Name);
        seen.add(key);
        groups[data.Name] = [...new Set(data.Properties.LootDropGroupItemArray.map(row => row.DungeonGrade ?? 0))]
            .sort((a, b) => a - b);
    }
    const evidence = {source, sha256: createHash('sha256').update(input).digest('hex'), groups};
    writeFileSync(output, JSON.stringify(evidence) + '\n');
}

if (require.main === module) buildLootIndex(process.argv[2]);
module.exports = {buildLootIndex, sourceFile};

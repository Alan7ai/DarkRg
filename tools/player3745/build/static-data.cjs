'use strict';

// The release tree is also used for engineering builds. Never copy directories
// from it. Follow only literal CommonJS imports and the runtime inputs below.
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isBuiltin} = require('node:module');
const backend = 'runtime/lower-floor-3744/backend';
const entry = backend + '/src/server.cjs';
const roots = [
    entry, 'rglike/server/restart/recover.cjs',
    'framework/server/Read-BoundCourierJournal3744.cjs',
    'framework/server/Publish-CourierSeal3744.cjs',
    'runtime/Read-CourierJournal3740.cjs', 'runtime/Read-CourierExport3740.cjs',
    'runtime/courier-inventory-text.cjs', 'tools/Build-TutorialInventoryEnvelope3744.cjs',
    // createSettlement loads these relative to its store directory at runtime.
    ...['match-inventory-capture', 'courier-room', 'local-gold', 'native-item-identity']
        .map(name => backend + '/src/store/' + name + '.cjs'),
];
const assets = [
    'framework/layout/empty-plan.gvas', // Constant template, never a player's slot.
    'framework/layout/crypt-markers.json', 'framework/layout/inferno-markers.json',
    'research/evidence/3094-native-all-item-catalog.json',
    'research/evidence/asset-index.tsv',
    'research/evidence/lower-floors-3722/stair-placed-ruins.json',
    'research/evidence/map-generation-audit-20261107/Module-assets.json',
    'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
    backend + '/src/store/native-attributes.json',
    ...['affix-rework-3711-operations.v1', 'native-class-perks.v1', 'native-class-preparations.v1',
        'native-class-skills.v1', 'native-craft-quality.v1', 'native-inventory-shapes.v5',
        'native-item-materialization.v3', 'native-jeweler-affixes.v1', 'native-socket-enchant.v1',
        'new-character-defaults.v2'].map(name => backend + '/config/' + name + '.json'),
    ...('Account Achievement Agent CharacterClass Common CustomMatch Customize DediServer Friend ' +
        'GatheringHall Gm InGame Inventory IronMace Karma Lobby MarketPlace Merchant Operate Party ' +
        'PartyFinder Ranking Religion S_GatheringHall S_Session Shop Trade Workshop _Character ' +
        '_Chat _Item _PacketCommand _Reward').split(' ')
        .map(name => 'research/evidence/descriptors/' + name + '.proto.descriptor.bin'),
];

function library(key, source, read) {
    // In this revision the standalone CLI (including fixture generation) is
    // always the last statement, except for a possible module.exports.
    const cli = source.search(/^if *\(require\.main *=== *module\) *\{/m);
    if (cli !== -1) {
        const exportsAt = source.indexOf('module.exports', cli);
        source = source.slice(0, cli) + (exportsAt === -1 ? '' : source.slice(exportsAt));
        if (!source.includes('module.exports')) throw Error('Missing player exports in ' + key);
    }
    if (key === entry) {
        const line = "const {controlledRoleOptions}=require('./app/role-record-publisher.cjs');";
        const digest = "crypto.createHash('sha256').update(fs.readFileSync(require.resolve('./store/jeweler-affixes.cjs'))).digest('hex')";
        if (!source.includes(line) || !source.includes(digest)) throw Error('Review player service entry changes');
        // Only the standalone CLI uses the PowerShell role publisher. The host
        // supplies its own factories to createService. No source files on disk.
        const hash = createHash('sha256').update(read(backend + '/src/store/jeweler-affixes.cjs')).digest('hex');
        source = source.replace(line, '').replace(digest, JSON.stringify(hash));
    }
    if (key === 'framework/server/Read-BoundCourierJournal3744.cjs') {
        // The host calls checkBinding directly and reads the journal in process.
        const start = source.indexOf('function checkBinding(');
        const end = source.indexOf('// Compare complete raw stages.', start);
        if (start < 0 || end < 0) throw Error('Review courier bindings');
        source = "'use strict';\nconst {createHash} = require('node:crypto');\n" +
            source.slice(start, end) + 'module.exports = {checkBinding};\n';
    }
    return source;
}

function collect(root) {
    if (!path.isAbsolute(root)) throw Error('Expected an absolute player build root');
    root = fs.realpathSync.native(root);
    const modules = new Map(), data = new Map();
    function read(key) {
        if (!/^[\w./-]+$/.test(key) || path.posix.isAbsolute(key) || key.split('/').includes('..') ||
            /(?:^|\/)(?:logs|tests|fixtures|qa|runs|baseline|data)\/|\.(?:test|spec)\./i.test(key))
            throw Error('Unexpected player dependency ' + key);
        const file = path.join(root, key);
        if (fs.realpathSync.native(file) !== file) throw Error('Redirected player dependency ' + key);
        return fs.readFileSync(file);
    }
    function add(key) {
        if (modules.has(key) || data.has(key)) return;
        let bytes = read(key);
        if (/\b[a-z]:[\\/]+(?:Users|GamePlatform|Workspace|Software_entertainment)[\\/]|[\\/]\.cache[\\/]local-tools/i.test(bytes.toString('latin1')))
            throw Error('Development path in ' + key);
        if (key.endsWith('.cjs')) {
            const code = library(key, bytes.toString('utf8'), read);
            modules.set(key, code);
            for (const [, request] of code.matchAll(/\brequire(?:\.resolve)?\(\s*['"]([^'"]+)['"]\s*\)/g)) {
                if (isBuiltin(request)) continue;
                if (!request.startsWith('.')) throw Error('External module ' + request + ' in ' + key);
                add(path.posix.join(path.posix.dirname(key), request));
            }
            return;
        }
        if (!key.endsWith('.json') && !assets.includes(key)) throw Error('Unexpected asset ' + key);
        if (key.endsWith('asset-index.tsv')) {
            // Only server.classAssets and merchantAssets use this index.
            const rows = bytes.toString('utf8').split(/\r?\n/).filter(line =>
                /\/(?:PlayerCharacter|DT_PlayerCharacter)\/PlayerCharacter\/Id_PlayerCharacter_[^/\t]+\.uasset\t|\/Merchant\/Merchant\/Id_Merchant_[^/\t]+\.uasset\t/.test(line));
            if (!rows.length) throw Error('No player or merchant assets');
            bytes = Buffer.from(rows.join('\n') + '\n');
        }
        data.set(key, bytes);
    }
    [...roots, ...assets].forEach(add);
    return {modules, data};
}

module.exports = {collect};

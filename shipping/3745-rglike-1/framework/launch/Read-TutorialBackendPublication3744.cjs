'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {readPublication} = require('../../tools/Read-TutorialBackendPublication3743.cjs');
const {readPublishedLayout3744} = require('../layout/publish.cjs');
const {record} = require('../../backend/src/app/tutorial-live-input.cjs');

const root = path.resolve(__dirname, '../..');
const runs = path.join(root, 'runtime/runs');
const database = path.join(root, 'runtime/lower-floor-3744/backend/data/local.sqlite');
const equalPath = process.platform === 'win32'
    ? (first, second) => first.toLowerCase() === second.toLowerCase()
    : (first, second) => first === second;

try {
    assert([3, 4].includes(process.argv.length), 'Enter an exact 3744 observation run path and optional consumed generation.');
    const directory = path.resolve(process.argv[2]);
    assert(equalPath(path.dirname(directory), runs) && fs.lstatSync(directory).isDirectory() &&
        equalPath(fs.realpathSync.native(directory), directory), 'Expected an ordinary DND run directory.');
    const read = name => {
        const file = path.join(directory, name);
        assert(fs.lstatSync(file).isFile() && equalPath(fs.realpathSync.native(file), file),
            'Expected an ordinary 3744 publication file: ' + name);
        return fs.readFileSync(file);
    };
    const parse = name => JSON.parse(read(name).toString('utf8').replace(/^\uFEFF/, ''));
    const verifyLayout = (prepared, source, generation) => {
        if (prepared.roundMode !== 'rglike') return readPublishedLayout3744(directory, source, prepared);
        assert.equal(prepared.dungeonDifficulty,undefined,'Unexpected difficulty on an Arena run');

        const {verifyRglLayout} = require('../../rglike/ruins/layout.cjs');
        const identity = prepared.rglikePlan;
        const opening = parse(`dungeon-plan-${generation}.json`);
        const scene = parse(`scene-plan-${generation}.json`);
        assert(prepared.sourceGeneration === generation && identity?.generation === generation &&
            identity.matchKey === opening.matchKey && identity.matchKey === source.toString('hex', 48, 64) &&
            /^[a-f0-9]{64}$/.test(identity.planDigest) && scene.sha256 === identity.planDigest &&
            scene.seed === opening.seed && opening.nonce === source.readBigUInt64LE(8).toString(),
        'Published Roguelike plan does not match the active native source');
        return verifyRglLayout(read(`layout-source-${generation}.bin`), source, {...opening, roundMode: 'rglike'});
    };
    const configuration = parse('controller-configuration.json');
    const consumedGeneration = process.argv[3];
    if (consumedGeneration !== undefined) {
        assert(/^[1-9][0-9]*$/.test(consumedGeneration) && configuration.layoutInputEnabled === true,
            'Expected consumed 3744 layout generation');
        const prepared = parse(`prepared-source-${consumedGeneration}.json`);
        assert.equal(String(prepared.sourceGeneration), consumedGeneration, '3744 prepared generation differs from the consumed source');
        assert.deepEqual(prepared.binding, configuration.binding, '3744 prepared source belongs to a different run');
        const generation = Number(consumedGeneration);
        verifyLayout(prepared, record(prepared, configuration.nativeNonce, generation), generation);
        process.stdout.write(consumedGeneration);
    } else {
        assert(fs.lstatSync(database).isFile() && equalPath(fs.realpathSync.native(database), database),
            'Expected the isolated 3744 database.');
        const source = read('native-current-input.bin');
        const generation = readPublication(directory, database);
        assert.equal(source.readBigUInt64LE(24), BigInt(generation), '3744 source generation changed before layout validation');
        if (configuration.layoutInputEnabled === true) {
            const prepared = parse(`prepared-source-${generation}.json`);
            verifyLayout(prepared, source, generation);
        }
        assert(source.equals(read('native-current-input.bin')), '3744 source changed during layout validation');
        process.stdout.write(String(generation));
    }
} catch (error) {
    console.error(error.message);
    process.exitCode = 1;
}

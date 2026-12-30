'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {isMainThread, parentPort, Worker, workerData} = require('node:worker_threads');
const shared = require('../../../../../backend/src/app/tutorial-live-input.cjs');
const {attachPreparations} = require('./class-preparations.cjs');
function record(prepared, nonce, generation) {
    return attachPreparations(shared.record(prepared, nonce, generation), prepared);
}
const {buildLayout, publishBuiltLayout, NATIVE_LAYOUT_3744, NATIVE_LAYOUT_3745} = require('../../../../../framework/layout/publish.cjs');
const {publishPlan} = require('../../../../../framework/core/bridge.cjs');

const WORKER_TASK = 'dnd-3744-floor-plan';

function publishCurrentInput(directory, generation, input) {
    const temporary = path.join(directory, `native-current-input.${generation}.${crypto.randomUUID()}.tmp`);
    const descriptor = fs.openSync(temporary, 'wx');
    try {
        try {
            fs.writeFileSync(descriptor, input);
        } finally {
            fs.closeSync(descriptor);
        }
        fs.renameSync(temporary, path.join(directory, 'native-current-input.bin'));
    } catch (error) {
        fs.unlinkSync(temporary);
        throw error;
    }
}

class TutorialLiveInput extends shared.TutorialLiveInput {
    constructor(options) {
        super(options);
        this.layout = options.threeFloors ? NATIVE_LAYOUT_3745 : NATIVE_LAYOUT_3744;
    }

    buildNextRoundLayout(prepared) {
        assert(this.layoutInputEnabled, 'A next-round layout requires enabled layout publication');
        const input = record(prepared, this.nonce, this.generation + 1);
        return new Promise((resolve, reject) => {
            const worker = new Worker(__filename, {workerData: {task: WORKER_TASK, input, layout:{...this.layout, dungeonDifficulty:prepared.dungeonDifficulty}, replay:this.layoutReplay}});
            let received = false;
            worker.once('message', built => {
                received = true;
                resolve(built);
            });
            worker.once('error', reject);
            worker.once('exit', code => {
                if (!received) reject(new Error(`Next-round layout worker exited without a result (${code})`));
            });
        });
    }

    publish(prepared, built, {prepareGear} = {}) {
        if (!this.layoutInputEnabled) return super.publish(prepared);
        if (this.consumed()) return null;
        const digest = crypto.createHash('sha256').update(JSON.stringify(prepared)).digest('hex');
        if (digest === this.lastDigest) return {...prepared, sourceGeneration: this.generation};

        const generation = this.generation + 1;
        const value = {...prepared, sourceGeneration: generation};
        const input = record(prepared, this.nonce, generation);
        const OPTIONS = {...this.layout, dungeonDifficulty:prepared.dungeonDifficulty};
        const publication = built ?? buildLayout(input, this.layoutReplay, OPTIONS);
        assert(publication.plan.dungeonDifficulty === OPTIONS.dungeonDifficulty &&
            !(prepared.roundMode === 'rglike' && OPTIONS.dungeonDifficulty !== undefined),
            'Layout difficulty does not match the prepared dungeon');
        assert(publication.out && Boolean(publication.plan.inferno) === Boolean(OPTIONS.inferno) &&
            publication.plan.compatibility.mode === OPTIONS.mode &&
            publication.plan.compatibility.nativeFormat === OPTIONS.nativeFormat &&
            publication.generation === BigInt(generation) && publication.plan.nonce === BigInt(this.nonce).toString() &&
            publication.plan.matchKey === input.subarray(48, 64).toString('hex'),
        'Layout publication does not match the native input and compatibility mode');

        // Make every immutable input available before changing the native source pointer.
        try {
            if (value.roundMode !== 'rglike') publishBuiltLayout(this.directory, publication, value);
            publishPlan(publication, this.directory, () => {
                if (value.roundMode === 'rglike') assert(typeof prepareGear === 'function', 'Roguelike gear reservation is required');
                const roguelikeSlot = value.roundMode === 'rglike'
                    ? require('../../../../../rglike/core/plan.cjs').prepareRoguelikeSlot(this.directory, publication, value, {prepareGear})
                    : null;
                try {
                    if (roguelikeSlot) {
                        value.rglikePlan = roguelikeSlot.identity;
                        publishBuiltLayout(this.directory, publication, value, input);
                        roguelikeSlot.commit();
                    }
                    publishCurrentInput(this.directory, generation, input);
                } catch (error) {
                    roguelikeSlot?.rollback();
                    throw error;
                }
            });
        } catch (failure) {
            // An aborted button request must not reuse immutable files associated with
            // its match. Keep the forensic files, advance past the lost generation and
            // leave the source pointer unpublished. Legacy callers retry the same match.
            if (this.layout.inferno && !this.lastPrepared &&
                ['dungeon-plan','scene-plan'].some(name=>fs.existsSync(path.join(this.directory,name+'-'+generation+'.json')))) {
                this.generation = generation;
            }
            throw failure;
        }
        this.generation = generation;
        this.lastDigest = digest;
        this.lastPrepared = value;
        return value;
    }
}

if (!isMainThread && workerData?.task === WORKER_TASK) {
    // A fixed replay is scoped to the opening match. Each new round derives its own seed.
    parentPort.postMessage(buildLayout(Buffer.from(workerData.input), workerData.replay, workerData.layout));
}

module.exports = {...shared, record, TutorialLiveInput};

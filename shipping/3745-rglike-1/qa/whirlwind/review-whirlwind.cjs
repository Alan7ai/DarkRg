'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const runs = path.resolve(__dirname, '../../runtime/runs');
const sessionName = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const roundName = /^round-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

function summarize(rows) {
    const casts = [], skillActions = [], damage = [], concurrentEffects = [];
    const world=[];
    let cast;
    for (const [sequence, raw] of rows.entries()) {
        // Preserve older four-field traces. Compare hit samples as well as
        // timestamps when several changes occurred in one rendered frame.
        const i=raw.indexOf(' | sample=');
        const row=i<0?raw:raw.slice(0,i);
        const fields=Object.fromEntries(raw.split(' | ').slice(1).flatMap(piece=>{
            const pos=piece.indexOf('=');
            return pos>0&&/^[A-Za-z][A-Za-z0-9]{0,31}$/.test(piece.slice(0,pos)) ? [[piece.slice(0,pos),piece.slice(pos+1)]] : [];
        }));
        const sample=/^[1-9]\d{0,3}$/.test(fields.sample)?Number(fields.sample):null;
        if (/^(Protection3745=|GroundLantern3745 |SpiderWeb3745 |MonsterWeb3745 )/.test(raw)) {
            world.push({sequence,event:raw.split(' | ',1)[0],fields});
            continue;
        }
        const action = /^SkillAction3745=([a-z-]+) \| time=([\d.]+) \| object=(.*)$/.exec(row);
        if (action && Number.isFinite(Number(action[2]))) {
            skillActions.push({time:Number(action[2]),sequence,stage:action[1],object:action[3].split('.').at(-1)});
            continue;
        }
        const health = /^SkillHealth3745=damage \| time=([\d.]+) \| before=([\d.]+) \| after=(-?[\d.]+) \| pawn=(.*)$/.exec(row);
        if (health) {
            const [, t, oldHealth, newHealth, pawn] = health;
            const [time, before, after] = [t, oldHealth, newHealth].map(Number);
            if ([time, before, after].every(Number.isFinite) && before > 0 && after < before)
                damage.push({time,sequence,before,after,pawn:pawn.split('.').at(-1),
                    ...(sample?{sample,devImmune:fields.devImmune,devFatal:fields.devFatal}:{})});
            continue;
        }
        const effect = /^SkillHealth3745=coincident \| time=([\d.]+) \| effect=([^|]*) \| instigator=([^|]*) \| causer=([^|]*)$/.exec(row);
        if (effect) {
            const time = Number(effect[1]);
            const hit = damage.at(-1);
            if (Number.isFinite(time) && hit?.time === time && (sample===null || sample===hit.sample)) {
                const [name, instigator, causer] = effect.slice(2).map(x => x.split('.').at(-1));
                concurrentEffects.push({time,sequence,damageSequence:hit.sequence,effect:name,instigator,causer,causeConfirmed:false,
                    ...(sample?{sample,hasHit:fields.hasHit,bone:fields.bone,component:fields.component,specHealth:fields.specHealth}:{})});
            }
            continue;
        }
        const match = /^Whirlwind3745=(playing|discarded|animation-ended|ending-local|ended-local|still-active) \| time=([\d.]+) \| object=(.*)$/.exec(row);
        if (!match) continue;
        const [, stage, t, object] = match;
        if (!Number.isFinite(Number(t))) continue;
        if (stage === 'playing') {
            cast = {start: Number(t), montage: object.split('.').at(-1), transitions: []};
            casts.push(cast);
        } else if (cast) {
            cast.transitions.push({time: Number(t), stage, object: object.split('.').at(-1)});
            if (stage === 'discarded') cast = null;
        }
    }
    return {casts, skillActions, damage, concurrentEffects, ...(world.length?{world}:{}), attackAndBlockVerified: false, interactionVerified: false};
}

function samePath(a,b) {
    return process.platform === 'win32' ? a.toLowerCase() === b.toLowerCase() : a === b;
}

function ordinary(directory) {
    if (!fs.lstatSync(directory).isDirectory() || !samePath(fs.realpathSync.native(directory),directory))
        throw Error('Invalid round directory');
}

function read(directory, name, limit = 8*1024**2) {
    const file = path.join(directory,name);
    try {
        const stat = fs.lstatSync(file);
        if (!stat.isFile() || stat.size > limit || !samePath(fs.realpathSync.native(file),file))
            throw Error('Invalid '+name);
        return fs.readFileSync(file);
    } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        return null;
    }
}

function readRound(directory) {
    ordinary(directory);
    const trace = read(directory,'skill-trace-3745.sav');
    let firstFloor = null;
    if (trace) {
        const rows = decodeSlot(trace);
        const plan = read(directory,'DNDRoundPlan3744.sav');
        const binding = plan && decodeSlot(plan);
        if (rows[0] !== 'DNDSKILL3745.1' || rows.length <= 4 || rows.length > 516 ||
            !['DND3744.3','DND3744.RGL1'].includes(binding?.[0]) || !/^[0-9a-f]{32}$/.test(rows[1]) ||
            !/^[1-9][0-9]{0,9}$/.test(rows[2]) || !/^[0-9a-f]{64}$/.test(rows[3]) ||
            rows.slice(1,4).some((field,index) => field !== binding[index+1]))
            throw Error('First-floor skill trace does not match the round plan');
        firstFloor = summarize(rows.slice(4));
    }
    try {
        const transit = read(directory,'crypt-transit-3744.sav',16*1024**2);
        return {firstFloor,transit:transit ? summarize(decodeSlot(transit)) : null};
    } catch (error) {
        return {firstFloor,transit:null,transitError:error.message};
    }
}

function reviewSession(directory) {
    ordinary(directory);
    const scopes = [directory,...fs.readdirSync(directory,{withFileTypes:true})
        .filter(entry => entry.isDirectory() && roundName.test(entry.name))
        .map(entry => path.join(directory,entry.name))];
    const rounds = scopes.flatMap(scope => {
        try {
            ordinary(scope);
            const entry = read(scope,'entry-request.json') ?? read(scope,'entry-resume-request.json');
            if (!entry && !fs.existsSync(path.join(scope,'crypt-transit-3744.sav')) &&
                !fs.existsSync(path.join(scope,'skill-trace-3745.sav'))) return [];
            const admission = entry && JSON.parse(entry.toString('utf8').replace(/^\uFEFF/,''));
            const matchId = admission?.matchId ?? null;
            if (scope !== directory && path.basename(scope) !== 'round-'+matchId)
                throw Error('Admission does not match the round directory');
            return [{matchId,admittedAt:admission?.capture?.capturedAt ?? null,...readRound(scope)}];
        } catch (error) {
            return [{round:path.basename(scope),error:error.message}];
        }
    });
    rounds.sort((a,b)=>(Date.parse(a.admittedAt)||0)-(Date.parse(b.admittedAt)||0));
    return {run:path.basename(directory),rounds};
}

if (require.main === module) {
    try {
        const requested = process.argv[2] ?? 'latest';
        const run = requested === 'latest' ? fs.readdirSync(runs,{withFileTypes:true})
            .filter(entry => entry.isDirectory() && sessionName.test(entry.name))
            .map(entry => entry.name).sort().at(-1) : requested;
        if (!sessionName.test(run)) throw Error();
        const result = reviewSession(path.join(runs,run));
        console.log(JSON.stringify(result,null,2));
        if (result.rounds.some(round => round.error || round.transitError)) process.exitCode = 1;
    } catch {
        console.error('Expected a local InventoryRoundtrip session.');
        process.exitCode = 1;
    }
}
module.exports = {summarize,readRound,reviewSession};

'use strict';

const {isDeepStrictEqual} = require('node:util');
const {resolveGrades, resolveResource, SOURCE_NAMES} = require('./grades.cjs');

const INTERACTIONS = {
    monster: ['killed'], boss: ['killed'],
    drop: ['pickedUp', 'depleted'], ground: ['pickedUp', 'depleted'], discarded: ['pickedUp', 'depleted'],
    chest: ['opened', 'pickedUp', 'depleted'], corpse: ['opened', 'pickedUp', 'depleted'],
    treasure: ['opened', 'pickedUp', 'depleted'], destructible: ['broken', 'pickedUp', 'depleted'],
    door: ['unlocked', 'opened', 'closed'], trap: ['activated', 'disarmed'], altar: ['activated'],
    key: ['pickedUp', 'depleted'], npc: ['interacted']
};
const REMOVABLE_LOOT = ['drop', 'ground', 'key', 'discarded'];

function terminal(point) {
    return point.state === 'killed' || point.state === 'empty' ||
        (point.state === 'depleted' && REMOVABLE_LOOT.includes(point.source));
}

function id(value) {
    return typeof value === 'string' && value.trim().length > 0;
}

function loadId(value) {
    return Number.isSafeInteger(value) && value > 0;
}

function validateGrade(value) {
    if (value !== null && (!Number.isSafeInteger(value) || value < 0)) throw new RangeError('Invalid observed grade');
}

function readObservation({grade = null, resource = null, outcome = 'generated', items = null, objectId = null}) {
    validateGrade(grade);
    if ((resource !== null && !id(resource)) || (objectId !== null && !id(objectId)) ||
        !['generated', 'empty'].includes(outcome) ||
        (items !== null && (!Array.isArray(items) || !items.every(id) || new Set(items).size !== items.length)) ||
        (outcome === 'empty' && (items?.length || objectId !== null))) {
        throw new RangeError('Invalid native generation observation');
    }
    return {grade, resource, outcome, items: items === null ? null : [...items].sort(), objectId};
}

function pointView(point) {
    return structuredClone({
        ...point,
        remainingItems: point.state === 'depleted' || point.state === 'empty' ? [] :
            point.observation?.items?.filter(item => !point.taken.includes(item)) ?? null
    });
}

function interactionCoverage(points) {
    return Object.fromEntries(Object.entries(INTERACTIONS).map(([source, actions]) => {
        const coverage = {
            registeredPoints: 0, observedPoints: 0, interactedPoints: 0, restoredPoints: 0,
            actions: Object.fromEntries(actions.map(action => [action, null]))
        };
        for (const point of points) {
            if (point.source !== source) continue;
            coverage.registeredPoints++;
            if (point.observation) coverage.observedPoints++;
            if (point.interactions.length) coverage.interactedPoints++;
            if (point.restored) coverage.restoredPoints++;
            for (const {action} of point.interactions) {
                coverage.actions[action] = (coverage.actions[action] ?? 0) + 1;
            }
        }
        return [source, coverage];
    }));
}

function recordObservation(point, details) {
    const saved = point.observation;
    const incoming = readObservation({outcome: saved?.outcome, ...details});
    if (saved) {
        const fields = ['grade', 'resource', 'items', 'objectId'];
        if (incoming.outcome !== saved.outcome || fields.some(field => incoming[field] !== null &&
            saved[field] !== null && !isDeepStrictEqual(incoming[field], saved[field]))) {
            return {status: 'conflicting-observation'};
        }
        const additions = fields.filter(field => saved[field] === null && incoming[field] !== null);
        if (!additions.length) return {status: 'duplicate'};
        if (additions.includes('items') && point.taken.some(item => !incoming.items.includes(item))) {
            return {status: 'conflicting-observation'};
        }
        for (const field of additions) saved[field] = incoming[field];
        if (saved.items?.length && saved.items.length === point.taken.length) point.state = 'depleted';
    } else {
        point.observation = incoming;
        point.state = incoming.outcome;
    }
    point.observed = point.observation.grade;
    return {status: 'recorded', point: pointView(point)};
}

class GenerationLedger {
    #plan;
    #grades;
    #loads = new Map();
    #points = new Map();
    #nextTicket = 0;

    constructor({plan, overrides = {}, grades = resolveGrades(plan.geometry?.source ?? plan.floor, overrides)}) {
        if (grades.floor !== (plan.geometry?.source ?? plan.floor) || !Array.isArray(plan.modules) || plan.modules.length === 0) {
            throw new TypeError('Generation ledger requires the floor layout and matching grades');
        }
        for (const {instanceId, moduleId, boss} of plan.modules) {
            if (!id(instanceId) || this.#loads.has(instanceId)) throw new RangeError('Repeated or missing layout instance');
            this.#loads.set(instanceId, {moduleId, boss, last: 0, active: null});
        }
        this.#plan = {floor: plan.floor, seed: plan.seed, version: plan.version};
        this.#grades = structuredClone(grades);
    }

    openLoad(instanceId, generation) {
        const load = this.#loads.get(instanceId);
        if (!load || !loadId(generation) || generation <= load.last || load.active !== null) return false;
        load.active = load.last = generation;
        return true;
    }

    closeLoad(instanceId, generation) {
        if (!this.#current(instanceId, generation)) return false;
        this.#loads.get(instanceId).active = null;
        for (const point of this.#points.values()) {
            if (point.instanceId !== instanceId) continue;
            if (point.state === 'pending') point.state = 'uncertain';
            point.restoring = null;
        }
        return true;
    }

    request({instanceId, generation, source, pointId, resource = null}) {
        if (!this.#current(instanceId, generation)) return {action: 'reject', status: 'stale-load'};
        if (!Object.hasOwn(INTERACTIONS, source) || !id(pointId) || (resource !== null && !id(resource))) {
            throw new RangeError('Invalid source, point or resource');
        }
        const load = this.#loads.get(instanceId);
        if (source === 'boss' && !load.boss) return {action: 'reject', status: 'boss-outside-planned-room'};
        const key = this.#key(instanceId, source, pointId);
        const existing = this.#points.get(key);
        if (existing) return this.#reuse(existing, generation, resource);
        const rule = SOURCE_NAMES.includes(source)
            ? resolveResource(this.#grades.floor, source, this.#grades.sources[source], resource)
            : {requested: null, resolved: null, status: 'native-interaction'};
        if (rule.status === 'unsupported') return {action: 'reject', status: 'unsupported-grade', rule};
        const point = {
            instanceId, source, pointId, resource, rule, ticket: ++this.#nextTicket,
            bornGeneration: generation, presentedGeneration: generation,
            state: 'pending', observed: null, observation: null, restoring: null, restored: false,
            effects: {}, taken: [], interactions: []
        };
        this.#points.set(key, point);
        return {action: 'generate', point: pointView(point)};
    }

    // A failure cancellation is valid when the native factory confirms that
    // neither an object nor a loot roll was produced by this reservation.
    abort({instanceId, generation, source, pointId, ticket}) {
        const key = this.#key(instanceId, source, pointId);
        const point = this.#points.get(key);
        if (!point || point.bornGeneration !== generation || point.ticket !== ticket) return false;
        if (!(point.state === 'uncertain' || (point.state === 'pending' && this.#current(instanceId, generation)))) return false;
        return this.#points.delete(key);
    }

    observe({instanceId, generation, source, pointId, ticket, ...actual}) {
        if (!this.#current(instanceId, generation)) return {status: 'stale-load'};
        const point = this.#points.get(this.#key(instanceId, source, pointId));
        if (!point || point.bornGeneration !== generation || point.ticket !== ticket) return {status: 'unmatched-generation'};
        return recordObservation(point, actual);
    }

    // Current-generation inspection can recover the result of an interrupted
    // factory. A delayed factory callback still goes through observe().
    reconcile({instanceId, generation, source, pointId, ticket, ...actual}) {
        if (!this.#current(instanceId, generation)) return {status: 'stale-load'};
        const key = this.#key(instanceId, source, pointId);
        const point = this.#points.get(key);
        if (point?.state !== 'uncertain' || point.ticket !== ticket) return {status: 'unmatched-generation'};
        if (!Object.hasOwn(actual, 'outcome')) throw new RangeError('Reconciliation requires a confirmed native outcome');
        if (actual.outcome === 'not-produced') {
            // Unlike an empty roll, this permits a fresh generation request.
            if (['grade', 'resource', 'items', 'objectId'].some(field => actual[field] != null)) {
                return {status: 'conflicting-observation'};
            }
            this.#points.delete(key);
            return {status: 'retryable'};
        }
        return recordObservation(point, actual);
    }

    completeRestore({instanceId, generation, source, pointId, restoreTicket, success}) {
        if (!this.#current(instanceId, generation)) return {status: 'stale-load'};
        const point = this.#points.get(this.#key(instanceId, source, pointId));
        if (!point?.restoring || point.restoring.ticket !== restoreTicket || point.restoring.generation !== generation) {
            return {status: 'unmatched-restore'};
        }
        if (typeof success !== 'boolean') throw new TypeError('Restore confirmation must report success or a confirmed failure');
        point.restoring = null;
        if (success) {
            point.presentedGeneration = generation;
            point.restored = true;
        }
        return {status: success ? 'restored' : 'retryable'};
    }

    // Only commit a confirmed native interaction. Item IDs are stable item
    // instances, so a partial pickup leaves the other results available.
    interact({instanceId, generation, source, pointId, eventId, action, itemId = null}) {
        if (!this.#current(instanceId, generation)) return {status: 'stale-load'};
        const point = this.#points.get(this.#key(instanceId, source, pointId));
        if (!point?.observation || point.presentedGeneration !== generation) return {status: 'unmatched-object'};
        if (!id(eventId) || !INTERACTIONS[source].includes(action) || (action === 'pickedUp' ? !id(itemId) : itemId !== null)) {
            throw new RangeError('Invalid interaction for ' + source);
        }
        const existing = point.interactions.find(event => event.eventId === eventId);
        if (existing) {
            return {status: existing.action === action && existing.itemId === itemId ? 'duplicate' : 'conflicting-interaction'};
        }
        if (action === 'pickedUp' && point.taken.includes(itemId)) return {status: 'duplicate'};
        if (terminal(point) || (point.state === 'depleted' && action === 'pickedUp')) return {status: 'terminal'};
        if (action === 'pickedUp') {
            const items = point.observation.items;
            if (items && !items.includes(itemId)) return {status: 'unmatched-item'};
            point.taken.push(itemId);
            if (items && point.taken.length === items.length) point.state = 'depleted';
        } else if (action === 'killed' || action === 'depleted') {
            point.state = action;
        }
        if (action === 'opened' || action === 'closed') point.effects.open = action === 'opened';
        else if (action !== 'pickedUp') point.effects[action] = true;
        point.interactions.push({eventId, action, itemId, generation});
        return {status: 'recorded', point: pointView(point)};
    }

    snapshot() {
        const points = [...this.#points.values()];
        const sources = Object.fromEntries(SOURCE_NAMES.map(source => {
            const relevant = points.filter(point => point.source === source);
            const observed = relevant.filter(point => point.observation && point.observed !== null);
            const counts = {};
            for (const point of observed) counts[point.observed] = (counts[point.observed] ?? 0) + 1;
            return [source, {
                ...this.#grades.sources[source], observed: observed.length ? counts : null,
                gradeUnknown: relevant.length - observed.length,
                mismatches: observed.filter(point => point.rule.resolved !== null && point.rule.resolved !== point.observed).length
            }];
        }));
        return structuredClone({plan: this.#plan, sources, interactions: interactionCoverage(points), points: points.map(pointView)});
    }

    #current(instanceId, generation) {
        return loadId(generation) && this.#loads.get(instanceId)?.active === generation;
    }

    #key(instanceId, source, pointId) {
        return JSON.stringify([instanceId, source, pointId]);
    }

    #reuse(point, generation, resource) {
        if (point.resource !== resource && resource !== null) return {action: 'reject', status: 'point-resource-conflict'};
        if (point.state === 'pending' || point.state === 'uncertain') return {action: 'hold', status: point.state};
        if (terminal(point)) return {action: 'skip', point: pointView(point)};
        if (point.presentedGeneration === generation) return {action: 'reuse', point: pointView(point)};
        if (point.restoring) return {action: 'hold', status: 'restore-pending'};
        const restoreTicket = ++this.#nextTicket;
        point.restoring = {ticket: restoreTicket, generation};
        return {action: 'restore', restoreTicket, point: pointView(point)};
    }
}

module.exports = {resolveGrades, GenerationLedger};

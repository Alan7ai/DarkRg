'use strict';

// Per-generation local role record. The length/version of the published source
// and the native 44 message stay unchanged. The 32 KiB wire buffer ends here.
const loadout = 64 + 608;
const start = loadout + 0x390 + 32768;
const stride = 144, max = 16, header = 24;
const marker = Buffer.from('CLS5', 'ascii');
const categories = [
    ['spells', 'spellId', 'Spell'],
    ['musics', 'musicId', 'Music'],
    ['shapeShifts', 'shapeShiftId', 'ShapeShift']
];
const masks = new Map([['Cleric', 1], ['Sorcerer', 1], ['Warlock', 1],
    ['Wizard', 1], ['Bard', 2], ['Druid', 5]]);

function selectedPreparations(classId, state) {
    const name = classId.replace(/^(?:DesignDataPlayerCharacter:)?Id_PlayerCharacter_/, '');
    const mask = masks.get(name) ?? 0;
    const groups = {};
    let total = 0;
    for (const [i, [key, prop, kind]] of categories.entries()) {
        const values = state[key] ?? [];
        if (!Array.isArray(values) || values.length > 10 ||
                (values.length && !(mask & (1 << i)))) throw Error('Unexpected class preparation list: ' + key);
        const seenSlot = new Set(), seenOrder = new Set(), seenId = new Set();
        groups[key] = values.map(value => {
            const id = value[prop];
            const {slotIndex, sequenceIndex} = value;
            if (typeof id !== 'string' || id.length > 64 ||
                    !id.startsWith('DesignData' + kind + ':Id_' + kind + '_') ||
                    !/^[A-Za-z0-9_:]+$/.test(id) || seenId.has(id) ||
                    !Number.isInteger(slotIndex) || slotIndex < 0 || slotIndex >= 10 || seenSlot.has(slotIndex) ||
                    !Number.isInteger(sequenceIndex) || sequenceIndex < 0 || sequenceIndex >= values.length ||
                    seenOrder.has(sequenceIndex) ||
                    !require('../store/native-class-preparations.cjs').canPrepareClassAbility(
                        'DesignDataPlayerCharacter:Id_PlayerCharacter_' + name, key, id)) {
                throw Error('Invalid selected class preparation: ' + key);
            }
            seenSlot.add(slotIndex);
            seenOrder.add(sequenceIndex);
            seenId.add(id);
            ++total;
            return {[prop]: id, slotIndex, sequenceIndex};
        });
    }
    if (total > max) throw Error('Class preparation count exceeds the local role record');
    // Preserve byte-for-byte publications for the four physical classes.
    return mask ? {classPreparations: {mask, ...groups}} : {};
}

function attachPreparations(buffer, prepared) {
    const state = prepared.classPreparations;
    if (!state) return buffer;
    const checked = selectedPreparations(prepared.classId, state).classPreparations;
    if (!checked || checked.mask !== state.mask || buffer.length !== loadout + 0x9000 ||
            buffer.readUInt32LE(loadout + 0x44) !== 1031 ||
            buffer.readUInt32LE(loadout + 0x3c) > 32768 ||
            buffer.subarray(start, start + header + stride * max).some(x => x !== 0)) {
        throw Error('Current input does not have an unused preparation block');
    }
    marker.copy(buffer, start);
    buffer.writeUInt32LE(1, start + 4);
    buffer.writeUInt32LE(checked.mask, start + 8);
    let at = start + header;
    for (const [i, [key, prop]] of categories.entries()) {
        buffer.writeUInt32LE(checked[key].length, start + 12 + 4 * i);
        for (const item of checked[key]) {
            const text = Buffer.from(item[prop] + '\0', 'utf16le');
            buffer.writeUInt32LE(item.slotIndex, at);
            buffer.writeUInt32LE(item.sequenceIndex, at + 4);
            buffer.writeUInt32LE(text.length / 2, at + 8);
            text.copy(buffer, at + 12);
            at += stride;
        }
    }
    return buffer;
}

module.exports = {selectedPreparations, attachPreparations};

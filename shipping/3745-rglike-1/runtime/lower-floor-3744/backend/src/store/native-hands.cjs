'use strict';
// Read-only. The native inventory owns grants, active set, hand priority,
// chain timing, guard contacts, riposte windows and action cancellation.
const message = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
const slots = [10,11,12,13];
const hands = rows => rows.filter(x => x.inventoryId === 3 && slots.includes(x.slotId))
  .sort((a,b) => a.slotId-b.slotId);

function inspectHandoff(prepared, codec, {shape}) {
  const {items, wire44Hex} = prepared;
  if (!Array.isArray(items) || typeof wire44Hex !== 'string' ||
      !/^(?:[a-f0-9]{2})+$/i.test(wire44Hex)) throw Error('Invalid handoff');
  const body = codec.decode(message,Buffer.from(wire44Hex,'hex'));
  const rows = body.characterDataBase?.CharacterItemList ?? [];
  if (body.result !== 1 || rows.length !== items.length) throw Error('Incomplete handoff');
  const expected = hands(items.map(({id,slot,payload}) =>
    ({itemUniqueId:id,slotId:slot,itemCount:1,...payload})));
  const received = hands(rows);
  // Compare normalized protocol fields, including ammo and affixes. Never
  // compare raw JSON defaults, reorder inventory, or cast int64 IDs to Number.
  const encode = list => codec.encode(message,{result:1,characterDataBase:{CharacterItemList:list}});
  if (!encode(expected).equals(encode(received))) throw Error('Weapon handoff changed');
  const result = {};
  for (const row of received) {
    const slot = row.slotId;
    if (result[slot]) throw Error('Duplicate hand slot');
    if (row.itemCount !== 1 || !/^[1-9][0-9]*$/.test(String(row.itemUniqueId)) ||
        rows.filter(x => String(x.itemUniqueId) === String(row.itemUniqueId)).length !== 1)
      throw Error('Invalid weapon identity or quantity');
    const {slotType,handType} = shape(row.itemId);
    const primary = slot === 10 || slot === 12;
    if (slotType !== (primary ? 'Type.Item.Slot.Primary' : 'Type.Item.Slot.Secondary'))
      throw Error('Incompatible weapon slot');
    if (!primary && result[slot-1]?.twoHanded) throw Error('Two-handed weapon conflict');
    result[slot] = {itemId:row.itemId,twoHanded:handType === 'Type.Item.Hand.TwoHanded'};
  }
  return result;
}
module.exports = {inspectHandoff,message};

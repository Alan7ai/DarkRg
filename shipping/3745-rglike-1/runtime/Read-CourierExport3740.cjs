'use strict';

const fs = require('node:fs');
const {StringDecoder} = require('node:string_decoder');

// All five property reads are synchronous on the game thread at room expiry.
// Match their object paths, frame, order and SaveGame time before using them.
function readExport(file, cargo, bag, at) {
  if (!cargo || !bag || cargo === bag || [cargo, bag].some(p =>
    p === 'None' || !p.includes('.') || p.length > 1024 || /[\r\n]/.test(p)))
    throw new Error('Missing distinct courier and backpack paths at expiry');
  const expected = [[cargo, 'InventoryId'], [cargo, 'Values'], [cargo, 'InventoryData'],
    [bag, 'Values'], [bag, 'InventoryId']];
  const header = /^\[(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2}):(\d{3})\]\[\s*(\d+)\]/;
  let matches = 0, frame, startTime, values = [], result;
  function observe(line) {
    if (!line.includes(cargo) && !line.includes(bag)) return;
    const h = header.exec(line);
    if (!h) return;
    const time = Date.UTC(+h[1], +h[2] - 1, +h[3], +h[4], +h[5], +h[6], +h[7]);
    if (Math.abs(time - at) > 5000) return;
    const property = /(?:^|[\]\s])\d+\) (?:\/Script\/DungeonCrawler\.)?DCBoxInventory (\S+)\.(InventoryId|InventoryData|Values) = (.*)$/.exec(line);
    if (!property) return;
    const [, path, name, raw] = property;
    if (path !== cargo && path !== bag) return;
    if (path === cargo && name === 'InventoryId') {
      values = []; frame = h[8]; startTime = time;
    }
    if (values.length >= expected.length || h[8] !== frame ||
        expected[values.length][0] !== path || expected[values.length][1] !== name) {
      values = []; return;
    }
    values.push(raw.trim());
    if (values.length !== expected.length) return;
    const activeCargo = /^(?:40|(?:EDCInventoryId::)?Expressman)$/.test(values[0]);
    const inactiveCargo = /^(?:0|(?:EDCInventoryId::)?None)$/.test(values[0]);
    const cargoType = /^\(\s*InventoryType\s*=\s*(?:40|(?:EDCInventoryId::)?Expressman)\s*[,)]/.test(values[2]);
    if (!(activeCargo || (inactiveCargo && cargoType)) ||
        !/^(?:2|(?:EDCInventoryId::)?Bag)$/.test(values[4])) {
      throw new Error('Courier export identifies a different inventory type');
    }
    if (++matches !== 1) throw new Error('Multiple courier exports matched one deadline');
    result = {cargoValues:values[1], cargoData:values[2], bagValues:values[3], time:startTime};
  }
  const fd = fs.openSync(file, 'r');
  try {
    const decoder = new StringDecoder('utf8');
    const buffer = Buffer.alloc(256 * 1024);
    const length = fs.fstatSync(fd).size;
    let pending = '';
    for (let offset = 0; offset < length;) {
      const read = fs.readSync(fd, buffer, 0, Math.min(buffer.length, length-offset), offset);
      if (!read) break;
      offset += read;
      const lines = (pending + decoder.write(buffer.subarray(0, read))).split('\n');
      pending = lines.pop();
      for (const line of lines) observe(line.trimEnd());
      if (pending.length > 16 * 1024 * 1024) throw new Error('Oversize courier property log line');
    }
    // Only consume complete flushed lines. The watcher retries partial logs.
  } finally { fs.closeSync(fd); }
  if (!result) throw new Error('No complete courier property export for this room deadline');
  return result;
}

module.exports = {readExport};

'use strict';

const fs = require('node:fs');
const stages = ['unknown', 'Actor', 'World', 'Room', 'Controller', 'Page', 'Permit', 'Owner', 'Scan', 'ForeignActive',
  'MissingOwnedBox', 'Create', 'Register', 'Bind', 'Bound', 'WrongPage', 'WrongBoxShape', 'PreviousStillOpen', 'DuplicateCreated'];

function decode(buffer) {
  if (buffer.length % 80) throw new Error('Incomplete native courier trace record');
  const results = [];
  for (let at = 0; at < buffer.length; at += 80) {
    const stage = buffer.readUInt32LE(at + 36);
    if (stage === 0 || stage >= stages.length) throw new Error('Unexpected native courier trace stage');
    const record = {
      matchKey: buffer.subarray(at + 16, at + 32).toString('hex'),
      generation: buffer.readBigUInt64LE(at + 8).toString(),
      visit: buffer.readUInt32LE(at + 32), stage: stages[stage],
      registeredBoxes: buffer.readUInt32LE(at + 40), active: Boolean(buffer.readUInt32LE(at + 44)),
      wanted: Boolean(buffer.readUInt32LE(at + 48)), previous: Boolean(buffer.readUInt32LE(at + 52)),
      activeName: buffer.readBigUInt64LE(at + 56).toString(),
      wantedName: buffer.readBigUInt64LE(at + 64).toString(),
      createdName: buffer.readBigUInt64LE(at + 72).toString(),
    };
    if (record.visit > 2 || !/^[a-f0-9]{32}$/.test(record.matchKey) || !Number(record.generation))
      throw new Error('Invalid native courier trace binding');
    results.push(record);
  }
  return results;
}

if (require.main === module) {
  try {
    if (process.argv.length !== 3) throw new Error('Expected one native courier trace file');
    console.log(JSON.stringify(decode(fs.readFileSync(process.argv[2])), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
module.exports = {decode};

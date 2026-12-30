'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { DatabaseSync } = require('node:sqlite');
const { record } = require('../backend/src/app/tutorial-live-input.cjs');
const { localFloorProfile } = require('./LocalFloorProfile3743.cjs');

function readPublication(directory, database) {
 const read = name => JSON.parse(fs.readFileSync(path.join(directory, name), 'utf8').replace(/^\uFEFF/, ''));
 const binding = read('controller-configuration.json');
 const binaryPath = path.join(directory, 'native-current-input.bin');
 const bytes = fs.readFileSync(binaryPath);
 if (bytes.length !== 37536) throw Error('Invalid native publication size');
 const generation = Number(bytes.readBigUInt64LE(24));
 if (!Number.isSafeInteger(generation) || generation < 1) throw Error('Invalid publication generation');
 const source = read(`prepared-source-${generation}.json`);
 const equivalent = (a, b) => JSON.stringify(a) === JSON.stringify(b);
 if (source.sourceGeneration !== generation || !equivalent(source.binding, binding.binding) ||
     !bytes.equals(record(source, binding.nativeNonce, generation))) throw Error('Publication identity or native bytes mismatch');
 const db = new DatabaseSync(database, {readOnly: true});
 try {
  const matches = db.prepare("SELECT id,state,entry_revision,snapshot FROM matches WHERE character_id=? AND state IN ('prepared','entered')").all(source.characterId);
  const match = matches[0];
  if (matches.length !== 1 || match.id !== source.matchId || match.state !== 'prepared' ||
      match.entry_revision !== source.characterRevision ||
      !equivalent(JSON.parse(match.snapshot).inventoryCaptureBinding, binding.binding)) throw Error('Active backend publication mismatch');
 } finally { db.close(); }
 if (!bytes.equals(fs.readFileSync(binaryPath))) throw Error('Backend publication changed during verification');
 return generation;
}

if (require.main === module) {
 const root = path.resolve(__dirname, '..');
 const directory = path.resolve(process.argv[2]);
 if (path.dirname(directory) !== path.join(root, 'runtime', 'runs')) throw Error('Expected an exact project run');
 process.stdout.write(String(readPublication(directory, localFloorProfile(root).database)));
}
module.exports = {readPublication};

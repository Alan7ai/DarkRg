'use strict';
const fs = require('node:fs');
const path = require('node:path');

function localFloorProfile(project) {
 const candidate = process.env.DND_LOCAL_FLOOR_CANDIDATE;
 if (candidate && !['3739', '3740', '3743'].includes(candidate)) throw Error('Unknown DND local floor candidate');
 const directory = candidate ? path.join(project, 'runtime', `lower-floor-${candidate}`, 'backend') : path.join(project, 'backend');
 const database = path.join(directory, 'data', 'local.sqlite');
 if (candidate && !fs.statSync(database, {throwIfNoEntry:false})?.isFile()) throw Error(`Missing isolated ${candidate} player profile`);
 return {database, store: path.join(directory, 'src', 'store', 'store.cjs')};
}

module.exports = {localFloorProfile};

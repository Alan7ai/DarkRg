'use strict';

const fs = require('node:fs');
const path = require('node:path');

function within(root, target) {
  const relative = path.relative(root, target);
  return relative && !path.isAbsolute(relative) && relative !== '..' && !relative.startsWith('..' + path.sep);
}

function replaceOnce(source, before, after) {
  if (source.includes(after)) return source;
  if (source.split(before).length !== 2) throw new Error(`Expected one native courier integration point: ${before}`);
  return source.replace(before, after);
}

const complimentary = `CASE WHEN json_extract(m.snapshot,'$.roundMode')='rglike'
  AND json_extract(m.snapshot,'$.rglike.version')=1
  AND EXISTS (SELECT 1 FROM settlements s WHERE s.match_id=m.id
    AND json_extract(s.receipt,'$.kind')='rglike-return-v1'
    AND json_extract(s.receipt,'$.runId')=json_extract(m.snapshot,'$.rglike.runId'))
  THEN 1 ELSE 0 END AS complimentary`;

// Existing candidates installed the zero-price list and checkout together.
// Undo those edits when updating a candidate in place. Fresh copies already
// follow the ordinary courier fee path and pass through unchanged.
function restoreCourierStore(source) {
  const listing = 'SELECT e.ticket,e.payload FROM express_items e JOIN matches';
  const checkout = 'SELECT e.* FROM express_items e JOIN matches';
  source = replaceOnce(source, `SELECT e.ticket,e.payload,${complimentary.replaceAll('\n', ' ')} FROM express_items e JOIN matches`, listing);
  return replaceOnce(source, `SELECT e.*,${complimentary.replaceAll('\n', ' ')} FROM express_items e JOIN matches`, checkout);
}

function restoreCourierCheckout(source) {
  source = replaceOnce(source, 'function expressPrice(payload, complimentary = false) {\n  if (complimentary) return {itemId:wireGoldItemId, amount:0};',
    'function expressPrice(payload) {');
  source = replaceOnce(source, 'const amount = payloads.reduce((total, payload, index) => total + expressPrice(payload, rows[index].complimentary === 1).amount, 0);',
    'const amount = payloads.reduce((total, payload) => total + expressPrice(payload).amount, 0);');
  return replaceOnce(source,
    "const payment = amount === 0 ? [] : planGoldPayment(character, amount, {\n    requested:request.dealItemList ?? [], failure:'FAIL_EXPRESS_SHORTAGE_AMOUNT'});",
    "const payment = planGoldPayment(character, amount, {\n    requested:request.dealItemList ?? [], failure:'FAIL_EXPRESS_SHORTAGE_AMOUNT'});");
}

function restoreCourierPresentation(source) {
  source = replaceOnce(source, 'for (const {ticket, payload:serialized, complimentary} of rows)',
    'for (const {ticket, payload:serialized} of rows)');
  return replaceOnce(source, 'const prices = [expressPrice(payload, complimentary === 1)];',
    'const prices = [expressPrice(payload)];');
}

// The ordinary inventory UI issues equip requests. A verified RGL terminal
// snapshot describes items already worn in a world with its own attributes.
// They return as parcels and are never auto-equipped in the lobby.
function wireInventory(source) {
  // Both the historical backend and the shared passive-aware backend are valid inputs.
  const extra=source.includes('const passiveEquipment=') ? ',context' : '';
  source=replaceOnce(source,`function placement(character,item,inventoryId,slotId${extra}){`,
    `const carryCapacity=BAG_WIDTH*BAG_HEIGHT+new Set(Object.values(equipmentSlots).flat()).size;
function placement(character,item,inventoryId,slotId${extra}){
 return checkLocation(character,item,inventoryId,slotId,false${extra});
}
function observedArenaLocation(character,item,inventoryId,slotId${extra}){
 return checkLocation(character,item,inventoryId,slotId,true${extra});
}
function checkLocation(character,item,inventoryId,slotId,observed${extra}){`);
  source=replaceOnce(source,
    'if(Object.keys(s.numericRequirements||{}).length)reject(',
    'if(!observed&&Object.keys(s.numericRequirements||{}).length)reject(');
  return replaceOnce(source,'module.exports={BAG_WIDTH,BAG_HEIGHT,',
    'module.exports={carryCapacity,observedArenaLocation,BAG_WIDTH,BAG_HEIGHT,');
}

function wireCapture(source) {
  const extra=source.includes('const passiveContext =') ? ', passiveContext' : '';
  const previous = `    const committedArena = snapshot.roundMode === 'rglike' && snapshot.rglike?.version === 1 &&
      (phase === 'final' || phase === 'rglike-cleared');
    const check = committedArena ? require('./inventory-rules.cjs').observedArenaLocation : placement;
    check({...character, items}, item, p.inventoryId, p.slotId${extra});`;
  const current = previous.replace('snapshot.rglike?.version === 1', '[1, 2].includes(snapshot.rglike?.version)');
  if (source.includes(previous)) return replaceOnce(source, previous, current);
  return replaceOnce(source, `    placement({...character, items}, item, p.inventoryId, p.slotId${extra});`, current);
}

function installSettlement(backendDirectory) {
  const branch = fs.realpathSync(path.resolve(__dirname, '../..'));
  const directory = fs.realpathSync(path.resolve(backendDirectory, 'src/store'));
  if (!within(branch, directory)) throw new Error('Settlement must be installed in the Roguelike branch backend');

  const edits = [
    ['inventory-rules.cjs', wireInventory],
    ['courier-room.cjs', wireCapture],
    ['store.cjs', restoreCourierStore],
    ['merchant-courier-checkout.cjs', restoreCourierCheckout],
    ['merchant-courier-presentation.cjs', restoreCourierPresentation],
  ];
  const files = edits.map(([file, transform]) => {
    const target = path.join(directory, file);
    if (!within(directory, fs.realpathSync(target))) throw new Error('Courier target is outside the branch store');
    const original = fs.readFileSync(target, 'utf8');
    const newline = original.includes('\r\n') ? '\r\n' : '\n';
    const value = transform(original.replaceAll('\r\n', '\n')).replaceAll('\n', newline);
    return {target, value, original};
  });

  const target = path.join(directory, 'rglike-settle-run.cjs');
  const prior = fs.lstatSync(target, {throwIfNoEntry: false});
  if (prior && (!prior.isFile() || !within(directory, fs.realpathSync(target))))
    throw new Error('Roguelike settlement target is outside the branch store');
  files.push({target, value: fs.readFileSync(path.join(__dirname, 'settle-run.cjs'), 'utf8'),
    original: prior ? fs.readFileSync(target, 'utf8') : undefined});
  for (const edit of files) {
    if (edit.value !== edit.original) fs.writeFileSync(edit.target, edit.value);
  }
  return files.map(({target: file}) => file);
}

if (require.main === module) {
  if (process.argv.length !== 3) throw new Error('Usage: node install-settlement.cjs <branch-backend-directory>');
  for (const file of installSettlement(process.argv[2])) console.log(file);
}

module.exports = {installSettlement};

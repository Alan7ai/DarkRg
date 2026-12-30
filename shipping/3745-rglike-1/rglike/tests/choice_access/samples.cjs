'use strict';

const catalog = require('../../gear_pool/catalog.json');
const traits = require('../../traits/barbarian.json');
const rooms = require('../../rooms/rooms.json').floors;
const { templates } = require('../../gear_pool/consumables.cjs');
const { drawItemHand, isAllowedItem } = require('../../gear_pool/offers.cjs');
const { describeGear } = require('../../gear_pool/affix_text.cjs');
const { rollGear } = require('../../gear_pool/rolls/index.cjs');
const { makeRolledCard, readRolledCard } = require('../../gear_pool/rolled_card.cjs');
const { primaryByItem, pools } = require('../../gear_pool/rolls/native-rolls.json');
const { buildDeck } = require('../../core/plan.cjs');

const cards = [];

for (const [floorIndex, floor] of Object.values(rooms).entries()) {
  const bossChoices = floorIndex < 2 ? floor.boss : [];
  for (const room of [...floor.normal, ...bossChoices]) {
    const isBoss = bossChoices.includes(room);
    for (const trait of traits.traits.filter(candidate => candidate.minStage <= (floorIndex + 1) * 5)) {
      cards.push({
        Kind: isBoss ? 'bossRoom' : 'room',
        Title: isBoss ? '首领 · ' + room.label : room.label,
        Subtitle: trait.label,
        Detail: isBoss ? trait.description + '\n击败后每格刷新 +2' : trait.description,
      });
    }
  }
}

function rewardText(kind, title, description) {
  const separator = description.indexOf('　');
  return {
    Kind: kind, Title: title,
    Subtitle: separator >= 0 ? description.slice(0, separator) : (kind === 'gear' ? '装备' : '消耗品'),
    Detail: separator >= 0 ? description.slice(separator + 1) : description,
    RewardBase: '', RewardAffixes: '',
  };
}

function gearSample(item, roll) {
  const { caption, primaryLines, secondaryLines } = describeGear(item, roll);
  return {
    id: item.itemId, Kind: 'gear', Title: item.nameZh, Subtitle: caption, Detail: '',
    RewardBase: primaryLines.join('\n'), RewardAffixes: secondaryLines.join('\n'),
  };
}

function property([type], propertyValue) {
  return { propertyTypeId: 'DesignDataItemPropertyType:' + type, propertyValue };
}

function widthCases(rows) {
  // Each integer also tests short percent values with wider formatted decimals,
  // including a value immediately before a round integer maximum.
  return rows.flatMap(row => Array.from({ length: row[2] - row[1] + 1 }, (_, offset) => property(row, row[1] + offset)));
}

const widestBaseLines = new Set();
const widestAffixLines = new Set();
for (const item of Object.values(catalog.items)) {
  if (!isAllowedItem('gear', item.itemId)) continue;
  const rows = primaryByItem[item.itemId];
  const independentAffixRows = item.secondaryPropertyPaths.flatMap(path => pools[path.split('.').at(-1)]);
  const { primaryLines, secondaryLines } = describeGear(item, {
    primaryPropertyArray: widthCases(rows),
    secondaryPropertyArray: widthCases(independentAffixRows),
  });
  for (const line of primaryLines) widestBaseLines.add(line);
  for (const line of secondaryLines) widestAffixLines.add(line);
  cards.push(gearSample(item, rollGear({ item, seed: 'rgl-affix-layout', stage: 14, card: 1 })));
}

for (const { card } of templates) {
  if (!isAllowedItem(card.kind, card.id)) continue;
  cards.push(rewardText(card.kind, card.label, card.detail));
}

cards.push({
  Kind: 'recovery',
  Title: '继续下一关',
  Subtitle: '物品发放未确认',
  Detail: '保留背包现状，本关不再补发。',
});

const identity = { matchKey: '1'.repeat(32), generation: 1, planDigest: '2'.repeat(64) };
const deck = buildDeck({ seed: 'rglike-ui-preview', identity });
const stages = deck.stages.map(stage => stage.title);
function rewardScene(stage, seed) {
  const hand = drawItemHand({ stage, seed });
  return { title: stages[stage - 1], refreshLimit: stage === 1 ? 1 : 5,
    rewards: hand.rewards.map(offeredGear), rerolls: hand.rerolls.map(offeredGear) };
}

function offeredGear(card) {
  readRolledCard(card);
  const [Subtitle, RewardBase, RewardAffixes = ''] = card.detail.split('　');
  return { id: card.id, Kind: 'gear', Title: card.label, Subtitle, Detail: '', RewardBase, RewardAffixes };
}

function stressGear(family, ordinal) {
  const item = catalog.items[`DesignDataItem:Id_Item_${family}_7001`];
  const rolled = rollGear({ item, seed: 'affix-preview-check', stage: 14, card: ordinal });
  return offeredGear(makeRolledCard(item, rolled));
}

const one = rewardScene(1, 'rglike-ui-preview');
if (!one.rewards.some(card => !card.RewardAffixes)) throw new Error('No ordinary reward without extra affixes');
const allAffixes = rewardScene(14, 'rglike-ui-preview');
if (![...allAffixes.rewards, ...allAffixes.rerolls].every(card => card.RewardAffixes.split('\n').length === 5)) {
  throw new Error('Expected five extra affixes on each end-stage equipment card');
}
const stress = {
  title: allAffixes.title,
  refreshLimit: 5,
  rewards: ['BarbutaHelm', 'VisoredSallet', 'Gjermundbu'].map((family, index) => stressGear(family, index + 1)),
};
if ([stress.rewards[0], stress.rewards[2]].some(card => card.RewardBase.split('\n').length !== 6)) {
  throw new Error('Expected six innate attributes on both designated helmets');
}

function longestExtraScene() {
  // The font check measures widths over all candidate values. Show one of the
  // equally wide decimal forms of the longest label on a genuine offered card.
  for (let attempt = 0; attempt < 128; attempt++) {
    const scene = rewardScene(14, `rglike-ui-preview-width-${attempt}`);
    if (scene.rewards.some(card => /投射物伤害减免 \+\d\.\d%/.test(card.RewardAffixes))) return scene;
  }
  throw new Error('No widest-label extra affix on the scanned reward hands');
}
const roomLabels = Object.values(rooms).flatMap(floor => [...floor.normal, ...floor.boss].map(room => room.label));
const itemLabels = cards.filter(card => card.Kind === 'consumable' || card.Kind === 'gear').map(card => card.Title);
const objectives = [
  '正在恢复关卡', '正在准备地牢', '选择区块 · 强化持续到本局结束', '强化未生效 · 可重新选择区块',
  '击败本关首领', '正在清点怪物', '正在确认首领', '清剿 17 / 21  ·  共 30',
  '已达成目标 · 可继续清怪和搜刮', '未入包 · 腾出空间或重选', '未确认入包 · 可继续或撤离',
  '正在核对背包 · 请稍候', '正在前往下一关', '通关 · 正在返回大厅', '撤离 · 正在返回大厅',
  '请在平地停留 · 正在重试', '关卡异常 · 请用 Esc 返回大厅',
  ...roomLabels.flatMap(label => ['即将进入 ' + label, '正在进入 ' + label]),
  ...itemLabels.flatMap(label => ['正在放入背包 · ' + label, '已获得 ' + label]),
];

const viewports = [
  { label: '1280x720', width: 1280, height: 720, dpi: 2 / 3 },
  { label: '1280x720 fixed DPI', width: 1280, height: 720, dpi: 1 },
  { label: '1920x1080', width: 1920, height: 1080, dpi: 1 },
  { label: '2560x1440', width: 2560, height: 1440, dpi: 4 / 3 },
];

const traitTotals = traits.traits.flatMap(trait => {
  const shownDelta = /\+(\d+)(%)?$/.exec(trait.description);
  if (!shownDelta) throw new Error('No supported display unit for ' + trait.id);
  const percent = shownDelta[2] ?? '';
  const delta = Math.round(trait.effect.delta * (percent ? 100 : 1));
  if (delta !== Number(shownDelta[1])) throw new Error('Display and effect differ for ' + trait.id);
  return Array.from({ length: trait.maxPicks }, (_, previousPicks) => {
    const total = '+' + (previousPicks + 1) * delta + percent;
    return {
      Id: trait.id,
      PreviousPicks: previousPicks,
      AfterPick: trait.description + '\n选后累计 ' + total,
      BossAfterPick: trait.minStage <= 10 ? trait.description + '\n选后累计 ' + total + '\n击败后每格刷新 +2' : null,
    };
  });
});

process.stdout.write(JSON.stringify({
  cards, stages, objectives: [...new Set(objectives)], traitTotals, viewports,
  widthCases: { RewardBase: [...widestBaseLines], RewardAffixes: [...widestAffixLines] },
  scenes: { map: deck.stages[4], victory: deck.stages[14], one, allAffixes, stress, wide: longestExtraScene() },
  refreshCounts: Array.from({length: 5}, (_, index) => '剩 ' + (index + 1) + ' 次'),
}));

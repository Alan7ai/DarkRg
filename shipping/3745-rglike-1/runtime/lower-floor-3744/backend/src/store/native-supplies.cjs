'use strict';

// Exact 3094 supply IDs. Never derive a design ID from an unlisted prefix,
// a translated name, a tag (LuckPotion.Small/Large), or an ability name.
const families = [
  'Ale', 'Bandage', 'Bolas', 'CampfireKit', 'ClarityPotion', 'ExplosiveBottle',
  'FranciscaAxe', 'GhostdustPouch', 'HealingPotion', 'Hemostatic', 'HuntingTrap',
  'InvisibilityPotion', 'MagicProtectionPotion', 'PoisonVial', 'PotionofWaterBreathing',
  'ProtectionPotion', 'SunburstOrb', 'SurgicalKit', 'ThrowingKnife',
];
const names = [
  ...families.flatMap(family => [1,2,3,4,5,6,7].map(tier => family + '_' + tier + '001')),
  'Arrow_2001', 'Ball_2001', 'Bolt_2001', 'SlingStone_2001',
  'BlessedBarleyLoaf', 'BreathOfTheDeceased', 'BrokenWarHorn', 'CaptainsCorrodedKey',
  'CursedBell', 'CursedWater', 'DivineWater', 'EmberGem', 'FestiveAle_6001',
  'FrostbittenMallet', 'FrozenIronKey', 'GoldenKey', 'Lockpick', 'MysticalGem',
  'OldRustyKey', 'SkullKey', 'TrapDisarmingKit', 'TrollBlood_5001',
  'LuckPotion_3001', 'LuckPotion_4001', 'LuckPotion_5001', 'LuckPotion_6001',
];
const aliases = new Map(names.map(name => ['ItemData:Id_Item_' + name, 'DesignDataItem:Id_Item_' + name]));

// Compare only. Keep the source payload and all materialization, equipment,
// stack, courier and dungeon-only checks in their original callers.
function supplyDesignId(id) {
  return aliases.get(id) ?? id;
}

module.exports = { supplyDesignId, supplyCount: aliases.size };

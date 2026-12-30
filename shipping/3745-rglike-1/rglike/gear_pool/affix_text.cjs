'use strict';

const { slotLabels } = require('./plan.cjs');

const propertyPrefix = 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_';
const handLabels = { OneHanded: '单手', TwoHanded: '双手' };

// Property type IDs and ratios come from DCItemPropertyTypeDataAsset, recorded in
// research/evidence/map-stash-jeweler-20261109/backend/native-affix-metadata.json.
// The Chinese labels are short descriptions of those effects for the reward card.
const pointLabels = {
  Agility: '敏捷',
  ArmorRating: '护甲',
  ArmorRatingAdd: '额外护甲',
  Dexterity: '手巧',
  Knowledge: '知识',
  Luck: '幸运',
  MagicRegistance: '魔抗',
  MagicalDamageAdd: '额外魔法伤害',
  MagicalDamageTrue: '真实魔法伤害',
  MagicalHealing: '魔法治疗',
  MagicalPower: '魔法强度',
  MaxHealthAdd: '最大生命值',
  MemoryCapacityAdd: '法术记忆容量',
  MoveSpeed: '移速',
  MoveSpeedAdd: '额外移速',
  PhysicalDamageAdd: '额外物理伤害',
  PhysicalDamageTrue: '真实物理伤害',
  PhysicalHealing: '物理治疗',
  PhysicalPower: '物理强度',
  PhysicalWeaponDamage: '武器伤害',
  PhysicalWeaponDamageAdd: '额外武器伤害',
  Primitive: '全属性',
  Resourcefulness: '机敏',
  Strength: '力量',
  Vigor: '体魄',
  Will: '意志',
};

// Each raw unit represents 0.001 of the underlying modifier, or 0.1%.
// Luck also has an effect ratio, but the equipment stat uses raw luck points.
const percentLabels = {
  ActionSpeed: '动作速度',
  ArmorPenetration: '护甲穿透',
  BuffDurationBonus: '增益持续时间',
  CooldownReductionBonus: '冷却缩减',
  DebuffDurationBonus: '减益时长缩减',
  DemonDamageMod: '对恶魔伤害',
  DemonReductionMod: '恶魔伤害减免',
  HeadshotDamageMod: '爆头伤害',
  HeadshotReductionMod: '爆头伤害减免',
  ItemEquipSpeed: '装备切换速度',
  MagicPenetration: '魔抗穿透',
  MagicalDamageBonus: '魔法伤害加成',
  MagicalDamageReduction: '魔法伤害减免',
  MagicalInteractionSpeed: '魔法交互速度',
  MaxHealthBonus: '最大生命值',
  MemoryCapacityBonus: '法术记忆容量',
  MoveSpeedBonus: '移速加成',
  PhysicalDamageBonus: '物理伤害加成',
  PhysicalDamageReduction: '物理伤害减免',
  ProjectileReductionMod: '投射物伤害减免',
  RegularInteractionSpeed: '普通交互速度',
  SpellCastingSpeed: '施法速度',
  UndeadDamageMod: '对亡灵伤害',
  UndeadReductionMod: '亡灵伤害减免',
};

function propertyLine(item, { propertyTypeId, propertyValue }) {
  if (typeof propertyTypeId !== 'string' || !propertyTypeId.startsWith(propertyPrefix) ||
      !Number.isSafeInteger(propertyValue)) {
    throw new TypeError(`Invalid reward property on ${item.itemId}: ${propertyTypeId} = ${propertyValue}`);
  }

  const type = propertyTypeId.slice(propertyPrefix.length);
  const sign = propertyValue < 0 ? '−' : propertyValue > 0 ? '+' : '';
  const magnitude = Math.abs(propertyValue);
  if (Object.hasOwn(percentLabels, type)) {
    return `${percentLabels[type]} ${sign}${magnitude / 10}%`;
  }
  if (!Object.hasOwn(pointLabels, type)) {
    throw new Error(`Missing reward property label on ${item.itemId}: ${propertyTypeId}`);
  }
  if (type === 'PhysicalWeaponDamage') {
    return `${pointLabels[type]} ${propertyValue < 0 ? sign : ''}${magnitude}`;
  }

  const heldWeapon = type === 'MoveSpeed' && item.weaponTags?.length && item.family !== 'RoundShield';
  const label = heldWeapon ? '持握移速' : pointLabels[type];
  return `${label} ${sign}${magnitude}`;
}

function describeGear(item, { primaryPropertyArray, secondaryPropertyArray }) {
  const hand = item.slot === 'Primary' ? handLabels[item.hand] : '';
  return {
    caption: `${item.rarityZh} · ${hand}${slotLabels[item.slot]}`,
    primaryLines: primaryPropertyArray.map(property => propertyLine(item, property)),
    secondaryLines: secondaryPropertyArray.map(property => propertyLine(item, property)),
  };
}

module.exports = { describeGear };

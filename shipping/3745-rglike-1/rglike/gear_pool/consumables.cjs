'use strict';

const { rarities } = require('./plan.cjs');

// Native 3094 templates. Each listed stackable family is covered by the
// native grant's exact-template merge receipt.
const allowedStackLimits = new Set([1, 3]);
const families = {
  SurgicalKit: { label: '手术包', detail: '花费一段时间自行治疗，恢复生命值。', recovery: true, maxCount: 1 },
  CampfireKit: { label: '篝火套件', detail: '在合适地面放置篝火，坐下休息可恢复生命值。', recovery: true, maxCount: 1 },
  ExplosiveBottle: { label: '爆炸瓶', detail: '投掷后形成火焰，伤及进入范围的目标。', recovery: false, maxCount: 1 },
  HealingPotion: { label: '治疗药水', detail: '饮用后逐渐恢复生命值。', recovery: true, maxCount: 3 },
  Bandage: { label: '绷带', detail: '包扎后恢复一部分可恢复生命值。', recovery: true, maxCount: 3 },
  ProtectionPotion: { label: '保护药水', detail: '饮用后短时间吸收物理伤害。', recovery: false, maxCount: 3 },
  MagicProtectionPotion: { label: '魔法防护药水', detail: '饮用后短时间吸收魔法伤害。', recovery: false, maxCount: 3 },
};

const templates = [];
for (const [family, { label, detail, recovery, maxCount }] of Object.entries(families)) {
  for (const tier of [2, 3, 4, 5, 6]) {
    const id = `DesignDataItem:Id_Item_${family}_${tier}001`;
    const card = Object.freeze({ kind: 'consumable', id, label, detail: `${rarities[tier].label} · 消耗品　${detail}`, build: '' });
    templates.push(Object.freeze({ family, tier, recovery, maxCount, card }));
  }
}

Object.freeze(templates);
const eligible = new Map(templates.filter(item => allowedStackLimits.has(item.maxCount)).map(item => [item.card.id, item]));

function candidatesFor(tiers) {
  return [...eligible.values()].filter(item => tiers.includes(item.tier));
}

function consumableLabel(id) {
  return eligible.get(id)?.card.label ?? null;
}

module.exports = { candidatesFor, consumableLabel, templates };

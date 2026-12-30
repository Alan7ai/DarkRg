'use strict';
// V2 Item/ItemProperty links, verified by verify.cjs. Entry comparison only.
// Preserve explicit arrays, award nothing, and leave GA/GE execution to the game.
const families = Object.freeze(['Bandage', 'HealingPotion', 'Hemostatic', 'SurgicalKit']);
const speed = 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_MoveSpeed';
function install(catalog) {
  for (const family of families) {
    const property = 'Id_ItemProperty_Primary_' + family;
    const resource = '/Game/DungeonCrawler/Data/Generated/V2/ItemProperty/ItemProperty/' + property + '.' + property;
    for (let grade = 1; grade <= 7; grade++) {
      const name = 'Id_Item_' + family + '_' + grade + '001';
      const key = 'DesignDataItem:' + name;
      const nativeId = 'ItemData:' + name;
      if (Object.hasOwn(catalog, key)) {
        const current = catalog[key];
        const row = current.primaryProperties?.[0];
        if (current.nativeId !== nativeId || current.resource !== resource ||
            current.primaryProperties?.length !== 1 || row?.propertyTypeId !== speed ||
            row.min !== -10 || row.max !== -10) throw Error('Medical item resource drift ' + key);
        continue;
      }
      catalog[key] = {nativeId, resource, primaryProperties: [{propertyTypeId:speed, min:-10, max:-10}]};
    }
  }
}
module.exports = {install, families};

'use strict';

// Offline metadata only. Uses the existing project reader. No client or UE process.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '../../../..');
const probe = path.join(root, 'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.exe');
const index = fs.readFileSync(path.join(root, 'research/evidence/asset-index.tsv'), 'utf8');
const gaNames = new Set();
for (const line of index.split(/\r?\n/)) {
    const file = line.split('\t')[1] || '';
    if (/\/DungeonCrawler\/Skill\/(?:[^/]+\/)?GA_[^/]+\.uasset$/.test(file) ||
        /\/(?:Item\/Weapon|Core\/GameplayAbilitySystem)\/.*\/GA_.*(?:QuickShot|MultiShot|PartyMaker|Dissonance|ShieldSlam|Whirlwind).*\.uasset$/i.test(file))
        gaNames.add(path.posix.basename(file, '.uasset'));
}
const exactStatus = ['Hide','HideSteps','HideDebuff','Hide_Unlit','Rupture','VictoryStrike','WeakpointAttack','Cutthroat_Buff'];
function inspect(names, assetPath) {
    const options = ['--package-metadata','--resolve-script-types','--resolve-package-imports','--asset-names=' + names.join(',')];
    if (assetPath) options.push('--asset-path=' + assetPath);
    const raw = execFileSync(probe, options, {cwd: root, windowsHide: true, encoding:'utf8', maxBuffer:64*1024*1024});
    const rows = [];
    let item;
    for (const line of raw.split(/\r?\n/)) {
        let match = /^ASSET \S+ package=(\S+) exports=/.exec(line);
        if (match) {
            item = {asset:match[1], parent:null, imports:[], tags:[], events:[]};
            rows.push(item);
        } else if ((match = /^EXPORT_IDENTITY .*class=BlueprintGeneratedClass super=(\S+)/.exec(line))) {
            item.parent = match[1];
        } else if ((match = /^IMPORTED_PACKAGE [0-9]+ (\S+)/.exec(line))) {
            if (/\/(?:AM_|GA_)/.test(match[1])) item.imports.push(match[1]);
        } else if ((match = /^\s+"Name": "((?:State\.ActorStatus\.|Ability\.Player\.Act\.Skill\.|Type\.Ability\.ComboSkill)[^"]*)"/.exec(line))) {
            item.tags.push(match[1]);
        } else if ((match = /^EXPORT_IDENTITY .*class=Function super=(\S+)/.exec(line))) {
            item.events.push(match[1]);
        }
    }
    assert.equal(rows.length, names.length);
    rows.forEach((row, i) => assert.equal(path.posix.basename(row.asset), names[i]));
    return rows;
}
const abilities = inspect([...gaNames].sort());
const effects = exactStatus.map(s => {
    const name = 'Id_ActorStatusEffect_' + s;
    return inspect([name], 'DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/ActorStatus/StatusEffect/' + name + '.uasset')[0];
});
const lookup = name => abilities.find(row => path.posix.basename(row.asset) === 'GA_' + name);
for (const ability of abilities) assert.ok(ability.parent, ability.asset);
for (const [name, montage] of Object.entries({Rupture:'Rogue_Base_Instant',Hide:'Rogue_Base_Instant',
    Tumbling:'Skill_TumblingB',DualStrike_Route:'Skill_DualStrike',Item_PommelStrike:'Skill_PommelStrike_RightHand'}))
    assert.ok(lookup(name).imports.some(asset => asset.endsWith('/AM_' + montage)), name);
for (const name of ['Rupture','VictoryStrike','WeakpointAttack','CutThroat']) {
    assert.equal(lookup(name).parent,'GA_PlayerSkillInstantAndWaitForEnd_C');
    const tag = 'State.ActorStatus.Buff.'+name;
    assert.ok(lookup(name).tags.includes(tag) && effects.some(e => e.tags.includes(tag)), tag);
}
assert.equal(lookup('DualStrike_ItemAbility').parent,'DCGiveAbilityOnItemEquipAbility');
assert.equal(lookup('Hide').parent,'DCHideAbility');
assert.ok(effects[0].tags.includes('State.ActorStatus.Buff.Hide'));
assert.ok(effects[0].tags.includes('State.ActorStatus.Buff.Invisible.Cloaking'));
assert.ok(effects[1].tags.includes('State.ActorStatus.Buff.Stealth.Steps'));
assert.ok(effects[3].tags.includes('State.ActorStatus.Buff.Invisible.Perfect'));
assert.equal(lookup('Whirlwind').parent,'GA_PlayerSkillRouter_C');
const report = {abilities,effects};
if (process.argv[2] === '--check') {
    assert.deepEqual(report, JSON.parse(fs.readFileSync(path.join(__dirname,'catalog.json'),'utf8')));
    console.log('Verified',abilities.length,'ability classes and',effects.length,'status effects.');
} else if (process.argv[2] === '--save') {
    fs.writeFileSync(path.join(__dirname,'catalog.json'),JSON.stringify(report,null,2)+'\n');
} else console.log(JSON.stringify(report,null,2));

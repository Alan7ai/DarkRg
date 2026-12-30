"""Exercise the common Whirlwind graph and compare both final manager assemblies."""
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'rglike')]
from ue.assemble import compose
from cooldown.whirlwind import TAG, ASSET_TAG, DURATION_TAG, CLASS_PATH, SECONDS, adapt

# Reuse the base observer interpreter in memory. Never change a frozen file.
TEST = ROOT / "qa/whirlwind/test_whirlwind.py"
code = TEST.read_text(encoding="utf8")
code = code[:code.index('ROGUE = ')]
edits = (
    ('    source = generate()', '    source = compose()'),
    ('        self.ended = []', '''        self.ended = []
        self.ops = []
        self.commit_allowed = True
        self.commit_result = True
        self.on_commit = lambda: None
        self.on_load = lambda: None
        self.cooling = False
        self.remaining = 0.0
        self.data = []
        self.block = ''
        self.expires_at = None'''),
    ('                    case "GetGameplayTagCount":', '''                    case "GetCooldownTimeRemaining":
                        assert obj.kind == SKILL and obj.active
                        return self.remaining
                    case "Greater_DoubleDouble": return float(a["A"]) > float(a.get("B",0))
                    case "K2_CheckAbilityCooldown" | "K2_CommitAbilityCooldown": return n.result
                    case "GetGameplayTagCount" if a["GameplayTag"] == '(TagName="'+TAG+'")':
                        assert obj == self.asc
                        return int(self.cooling)
                    case "MakeSoftClassPath": return a["PathString"]
                    case "Conv_SoftClassPathToSoftClassRef": return a['SoftClassPath']
                    case "ClassIsChildOf":
                        return a['TestClass'] == CLASS_PATH and a['ParentClass'] == '/Script/GameplayAbilities.GameplayEffect'
                    case "IsValidClass": return a['Class'] == CLASS_PATH
                    case "IsGameplayTagValid": return self.block != 'tag'
                    case "MakeEffectContext": return obj
                    case "MakeOutgoingSpec":
                        assert obj == a["Context"] == self.asc and a["GameplayEffectClass"] == CLASS_PATH
                        return dict(owner=obj)
                    case "EqualEqual_ByteByte": return int(a["A"]) == int(a["B"])
                    case "StackingType": return int(self.block == "stack")
                    case "LoadClassAsset_Blocking" | "GetDurationPolicyFromGameplayEffectSpecHandle" | "GetGameplayEffectFromSpecHandle" | "AssignTagSetByCallerMagnitude" | "AddAssetTag" | "AddGrantedTag" | "BP_ApplyGameplayEffectSpecToSelf" | "GetAbilitySystemComponentFromActiveGameplayEffectHandle" | "GetActiveGameplayEffectTotalDuration":
                        return n.result
                    case "GetGameplayTagCount":'''),
    ('                    case "K2_EndAbilityLocally":', '''                    case "K2_CheckAbilityCooldown":
                        assert a["self"].kind == SKILL and a["self"].active
                        node.result = self.commit_allowed
                    case "K2_CommitAbilityCooldown":
                        assert a["self"].kind == SKILL and a["self"].active
                        assert not a["BroadcastCommitEvent"] and not a["ForceCooldown"]
                        self.ops.append("commit")
                        node.result = self.commit_result
                        if node.result:
                            self.on_commit()
                    case "LabWhirlwindCooldown3745":
                        self.state.update(a)
                        emit((node.name, "then"))
                    case "LoadClassAsset_Blocking":
                        assert a["AssetClass"] == CLASS_PATH
                        self.on_load()
                        node.result = None if self.block == 'class' else CLASS_PATH
                    case "SetClassPropertyByName":
                        assert a["Object"] == "manager" and a["PropertyName"] == "LabSpinClass3745"
                        self.state[a["PropertyName"]] = a["Value"]
                    case "GetDurationPolicyFromGameplayEffectSpecHandle":
                        node.result = 1 if self.block == 'policy' else 2
                    case "GetGameplayEffectFromSpecHandle":
                        node.result = None if self.block == 'definition' else 'GE_Dur_TagOnly_C'
                    case "AssignTagSetByCallerMagnitude":
                        assert a["DataTag"] == '(TagName="'+DURATION_TAG+'")'
                        node.result = a['SpecHandle']
                        node.result['duration'] = float(a['Magnitude'])
                    case "AddAssetTag" | "AddGrantedTag":
                        node.result = a['SpecHandle']
                        node.result[node.name] = a['NewGameplayTag']
                    case "BP_ApplyGameplayEffectSpecToSelf":
                        spec = a["SpecHandle"]
                        assert spec["owner"] == a["self"] == self.asc
                        assert spec["AddGrantedTag"] == '(TagName="'+TAG+'")'
                        assert spec["AddAssetTag"] == '(TagName="'+ASSET_TAG+'")'
                        assert spec["duration"] == SECONDS
                        assert not self.cooling
                        self.data.append(spec)
                        self.ops.append('data')
                        node.result = None if self.block == 'apply' else spec
                        if node.result and self.block != 'grant':
                            self.cooling = True
                            self.expires_at = self.time + SECONDS
                    case "GetAbilitySystemComponentFromActiveGameplayEffectHandle":
                        node.result = None if a["Handle"] is None else a["Handle"]["owner"]
                    case "GetActiveGameplayEffectTotalDuration":
                        node.result = a["ActiveHandle"]["duration"]
                    case "K2_EndAbilityLocally":
                        self.ops.append("end:" + a["self"].kind)'''),
    ('        exec(GRAPH, context)', '''        context["current_manager"] = lambda: "manager"
        exec(GRAPH, context)'''),
    ('        self.time += 0.1', '''        self.time += 0.1
        if self.expires_at is not None and self.time >= self.expires_at:
            self.cooling = False
            self.expires_at = None'''),
)
for before, after in edits:
    assert code.count(before) == 1, before
    code = code.replace(before, after)
env = dict(__file__=str(TEST), __name__='whirlwind_lab_harness', TAG=TAG, ASSET_TAG=ASSET_TAG,
           CLASS_PATH=CLASS_PATH, DURATION_TAG=DURATION_TAG, SECONDS=SECONDS, compose=compose)
exec(compile(code, str(TEST), "exec"), env)
Fixture, ability, SPIN, SKILL, WEAPON, Whirlwind = (
    env[name] for name in ('Fixture','ability','SPIN','SKILL','WEAPON','Whirlwind'))


class Cooldown(unittest.TestCase):
    def test_ordinary_manager_has_identical_observer(self):
        from room_adapter import generate
        from guard_spawn_queue import install as install_guard_queue
        from guard_spawn_check import install_spawn_check
        from shared_runtime import install_world
        from cooldown import install_whirlwind_cooldown
        ordinary = install_world(install_guard_queue(install_spawn_check(generate())), single_room=False)
        ordinary = install_whirlwind_cooldown(ordinary)
        compile(ordinary, 'ordinary', 'exec')
        def observer(source):
            self.assertEqual(source.count('L.add_function_graph(bp, "LabWhirlwindCooldown3745")'), 1)
            start = source.index('def build_whirlwind_observer():')
            return source[start:source.index('\nbuild_whirlwind_observer()', start)]
        self.assertEqual(observer(ordinary), observer(compose()))

    def test_paired_cast_starts_once_and_expires_without_restarting_on_finish(self):
        f = Fixture(ability(WEAPON), ability(SKILL), ability('GA_Rage_C'))
        f.tick(SPIN)
        self.assertEqual(f.ops, ['commit','data'])
        self.assertTrue(f.cooling)
        self.assertIn('cooldown-native-empty', f.notes)
        self.assertIn('cooldown-data-applied', f.notes)
        expiry = f.expires_at
        for _ in range(45):
            f.tick(SPIN)
        self.assertFalse(f.ended)
        f.specs[0].active = False
        f.tick(blending=True)
        f.tick()
        self.assertFalse(f.ended)
        f.settle()
        self.assertEqual(f.ops, ['commit','data','end:'+SKILL])
        self.assertTrue(f.specs[2].active)
        self.assertIn('cooldown-before-end', f.notes)
        self.assertIn('cooldown-tag-present', f.notes)
        self.assertEqual(expiry,f.expires_at)
        f.settle()  # retry about 0.4 seconds after finishing, as in the live failure
        self.assertTrue(f.cooling)
        self.assertEqual(len(f.data), 1)
        while f.time < expiry - .12:
            f.tick()
        self.assertTrue(f.cooling)
        f.settle()
        self.assertFalse(f.cooling)
        self.assertEqual(f.notes.count('cooldown-tag-cleared'),1)
        f.specs[0].active = f.specs[1].active = True
        f.tick(SPIN)
        self.assertEqual(len(f.data),2)
        self.assertTrue(f.cooling)

    def test_end_order_and_single_commit(self):
        f = Fixture(ability(SKILL), ability(WEAPON))
        for _ in range(40):
            f.tick(SPIN)
        self.assertFalse(f.ended)
        f.settle()
        self.assertEqual(f.ops, ['commit','data','end:'+WEAPON,'end:'+SKILL])
        self.assertEqual(len(f.data),1)

    def test_partial_pair_falls_back_to_confirmed_animation_end(self):
        f = Fixture(ability(SKILL))
        f.tick(SPIN)
        self.assertFalse(f.ops)
        f.settle()
        self.assertEqual(f.ops, ['commit','data','end:'+SKILL])
        self.assertIn('cooldown-tag-present', f.notes)

    def test_preserve_native_sources(self):
        for field, value in (('cooling', True), ('remaining', 1.75), ('commit_allowed', False)):
            with self.subTest(field=field):
                f = Fixture(ability(SKILL), ability(WEAPON))
                setattr(f,field,value)
                f.tick(SPIN)
                f.settle()
                self.assertIn('cooldown-existing',f.notes)
                self.assertEqual(f.ops, ['end:'+WEAPON,'end:'+SKILL])

    def test_commit_attached_effect(self):
        for field, value in (('cooling', True), ('remaining', 1.75), ('commit_allowed', False)):
            f = Fixture(ability(SKILL))
            f.on_commit = lambda: setattr(f,field,value)
            f.tick(SPIN)
            f.settle()
            self.assertIn('cooldown-native',f.notes)
            self.assertEqual(f.ops, ['commit','end:'+SKILL])

    def test_rejection_never_forced(self):
        f = Fixture(ability(SKILL))
        f.commit_result = False
        f.tick(SPIN)
        f.settle()
        self.assertEqual(f.ops, ['commit','end:'+SKILL])
        self.assertIn('cooldown-refused',f.notes)
        self.assertIn('cooldown-tag-absent',f.notes)

    def test_unusable_effect_never_fabricates_a_cooldown(self):
        for failure in ('class','tag','policy','definition','stack','apply','grant'):
            with self.subTest(failure=failure):
                f = Fixture(ability(SKILL), ability(WEAPON))
                f.block = failure
                f.tick(SPIN)
                f.tick(SPIN)
                f.settle()
                self.assertFalse(f.cooling)
                self.assertEqual(len(f.data), int(failure in ('apply','grant')))
                self.assertEqual(f.ended, [WEAPON,SKILL])
                self.assertEqual(f.ops.count('commit'),1)
                self.assertIn('cooldown-tag-absent',f.notes)
                self.assertNotIn('cooldown-data-applied',f.notes)

    def test_ability_replaced_or_ended_during_commit_or_load(self):
        for hook in ('on_commit','on_load'):
            for key in ('active','anim','avatar','asc','ending'):
                with self.subTest(hook=hook,key=key):
                    f = Fixture(ability(SKILL))
                    f.tick(SPIN)
                    def replace():
                        if key == 'active':
                            f.specs[0].active = False
                        elif key == 'avatar':
                            f.specs[0].avatar = 'other'
                        elif key == 'ending':
                            f.state['EndingRound3744'] = True
                        else:
                            setattr(f,key,'other')
                    setattr(f,hook,replace)
                    f.settle()
                    self.assertEqual(f.ops,['commit'])

    def test_concurrent_native_cooldown_during_load(self):
        f = Fixture(ability(SKILL), ability(WEAPON))
        f.on_load = lambda: setattr(f,'cooling',True)
        f.tick(SPIN)
        f.settle()
        self.assertIn('cooldown-during-load',f.notes)
        self.assertEqual(f.ops, ['commit','end:'+WEAPON,'end:'+SKILL])

    def test_no_commit_for_wrong_or_unsafe_action(self):
        for specs in ([ability(WEAPON)], [ability('GA_Rage_C')], [ability(SKILL,instance=False)],
                      [ability(SKILL,avatar='other')],[ability(SKILL),ability(SKILL)]):
            f = Fixture(*specs)
            f.tick(SPIN)
            f.settle()
            self.assertEqual(f.ops, ['end:'+WEAPON] if specs[0].kind == WEAPON else [])
            self.assertFalse(f.data)
        f = Fixture(ability(SKILL))
        f.tick(SPIN)
        f.tick('AM_Stagger')
        f.settle()
        self.assertFalse(f.ops)

    def test_adapter_rejects_reuse(self):
        with self.assertRaises(ValueError):
            adapt(compose())


if __name__ == '__main__':
    unittest.main()

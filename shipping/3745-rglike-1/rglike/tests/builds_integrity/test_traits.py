"""Execute the authored trait graphs with a disposable model of GAS.

The model checks graph control flow. Actual native game effect assets,
aggregation rules and combat calculations still require native evidence.
"""

from dataclasses import dataclass
from pathlib import Path
import sys
from types import SimpleNamespace as Object
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests/director"))
from graph_runtime import GraphRuntime, as_bool
from ue_traits.traits_adapter import declare_source, graph_source, load_recipes

RECIPES = {recipe[0]: recipe for recipe in load_recipes()}
CLASSES = {recipe[2]: recipe for recipe in RECIPES.values()}


@dataclass(eq=False)
class ActiveEffect:
    class_path: str
    attribute: str
    delta: float
    inhibited: bool = False
    stacks: int = 1


class TraitGraph(GraphRuntime):
    def __init__(self):
        super().__init__({})
        self.env["u"].load_object = lambda _, path: path
        self.env["u"].GameplayAttribute = Object(static_struct=lambda: "Attribute")
        self.env["u"].GameplayEffect = object()
        self.env["u"].AbilitySystemComponent = object()
        self.env["u"].Pawn = object()
        self.env["u"].Controller = object()
        self.env["L"].get_class_reference_type = lambda _: "object"
        self.env["L"].get_struct_type = lambda _: "object"
        for kind, name in [
            ("bool", "RglActive3745"), ("bool", "PlanReady"), ("bool", "EndingRound3744"),
            ("string", "PlanMatch"), ("string", "PlanGeneration"), ("string", "PlanDigest"),
            ("object", "RoundPawn3744"), ("object", "RoundController3744"),
        ]:
            self.declare(self.manager, name, kind)
        exec(compile(declare_source(), "trait declarations", "exec"), self.env)
        exec(compile(graph_source(), "trait graphs", "exec"), self.env)
        self.asc = Object(effects=[], base={"DCAttributeSet.Health": 100, **{
            "DCAttributeSet." + recipe[1]: 0 for recipe in RECIPES.values()
        }})
        self.player.asc = self.asc
        self.inhibit = False
        self.stack_same = True
        self.native_multiplier = 1
        self.native_limit = 18
        self.duration_policy = 1
        self.period = 0
        self.ignore_update = False
        self.force_limit = None
        self.removal_blocked = False
        self.asset_blocked = False
        self.apply_callback = None
        self.activate("alpha")

    def activate(self, match):
        for name, value in {
            "RglActive3745": True, "PlanReady": True, "EndingRound3744": False,
            "PlanMatch": match, "PlanGeneration": match + "-generation", "PlanDigest": match + "-digest",
            "RoundPawn3744": self.player, "RoundController3744": self.controller,
        }.items():
            self.set(name, value)

    def claim(self, trait_id, claim_id):
        self.run("ApplyRglTrait3745", TraitId=trait_id, ClaimId=claim_id)
        return self.state["RglTraitApplied3745"]

    def attribute(self, name):
        amount = self.asc.base[name] + sum(effect.delta * effect.stacks for effect in self.asc.effects
                                           if effect.attribute == name and not effect.inhibited)
        return min(amount, self.force_limit) if self.force_limit is not None and 'Health' not in name else amount

    def operation(self, node, frame):
        if node.name in ("GetAllAttributes", "GetGameplayAttributeValue", "SetClassPropertyByName"):
            args = {key: self.read(pin, frame) for key, pin in node.inputs.items()}
            if node.name == "GetAllAttributes":
                return {"OutAttributes": list(args["self"].base)}
            if node.name == "GetGameplayAttributeValue":
                name = args["Attribute"]
                return {"bFound": name in args["self"].base, "ReturnValue": self.attribute(name)}
            assert args["Object"] is self.manager
            self.set(args["PropertyName"], args["Value"])
            return {}
        return super().operation(node, frame)

    @staticmethod
    def array(name, args):
        if name == "Array_Set":
            assert not as_bool(args["bSizeToFit"])
            args["TargetArray"][int(args["Index"])] = args["Item"]
            return {}
        if name == "Array_Find":
            rows = args["TargetArray"]
            item = args["ItemToFind"]
            return {"ReturnValue": rows.index(item) if item in rows else -1}
        return GraphRuntime.array(name, args)

    def return_value(self, name, args):
        if name == "IsValid" and "Attribute" in args:
            return args["Attribute"] in self.asc.base
        if name == "IsLocalPlayerController":
            return args["self"] is self.controller
        if name == "GetAbilitySystemComponent":
            return args["Actor"].asc
        if name == "IsGameplayTagValid":
            return any(recipe[3] in args["GameplayTag"] for recipe in RECIPES.values())
        if name == "GetDebugStringFromGameplayAttribute":
            return args["Attribute"]
        if name == "MakeSoftClassPath":
            return args["PathString"]
        if name == "Conv_SoftClassPathToSoftClassRef":
            return args["SoftClassPath"]
        if name == "LoadClassAsset_Blocking":
            return None if self.asset_blocked else args["AssetClass"]
        if name == "ClassIsChildOf":
            return args["TestClass"] in CLASSES
        if name == "IsValidClass":
            return args["Class"] in CLASSES
        if name == "MakeEffectContext":
            return args["self"]
        if name == "MakeOutgoingSpec":
            assert args["Context"] is args["self"]
            return Object(class_path=args["GameplayEffectClass"])
        if name == "Conv_IntToDouble":
            return float(args["InInt"])
        if name == "Conv_ScalableFloatToDouble":
            return float(args["Input"])
        if name == "GetDurationPolicyFromGameplayEffectSpecHandle":
            return self.duration_policy
        if name == "GetGameplayEffectFromSpecHandle":
            return Object(StackingType=int(self.stack_same), Period=self.period)
        if name == "AssignTagSetByCallerMagnitude":
            spec = args["SpecHandle"]
            spec.tag = args["DataTag"]
            spec.delta = float(args["Magnitude"])
            return spec
        if name == "BP_ApplyGameplayEffectSpecToSelf":
            spec = args["SpecHandle"]
            _, attribute, _, tag, _, _ = CLASSES[spec.class_path]
            assert spec.tag == f'(TagName="{tag}")'
            handle = self.apply(spec.class_path, f"DCAttributeSet.{attribute}",
                                spec.delta * self.native_multiplier, args["self"])
            if self.apply_callback:
                self.apply_callback()
            return handle
        if name == "GetActiveGameplayEffectStackCount":
            handle = args["ActiveHandle"]
            return handle.stacks if handle in self.asc.effects else 0
        if name == "GetAbilitySystemComponentFromActiveGameplayEffectHandle":
            return self.asc if args["Handle"] in self.asc.effects else None
        if name == "UpdateActiveGameplayEffectSetByCallerMagnitude":
            handle = args["ActiveHandle"]
            assert handle in args["self"].effects
            assert CLASSES[handle.class_path][3] in args["SetByCallerTag"]
            if not self.ignore_update:
                handle.delta = float(args["NewValue"])
            if self.apply_callback:
                self.apply_callback()
            return None
        if name == "GetGameplayEffectCount":
            return sum(row.stacks for row in args["self"].effects
                       if row.class_path == args["SourceGameplayEffect"]
                       and (not row.inhibited or not as_bool(args["bEnforceOnGoingCheck"])))
        if name == "GetGameplayEffectMagnitude":
            handle = args["Handle"]
            return handle.delta if handle.attribute == args["Attribute"] else -1
        if name == "NearlyEqual_FloatFloat":
            return abs(float(args["A"]) - float(args["B"])) <= float(args["ErrorTolerance"])
        if name == "EqualEqual_ByteByte":
            return int(args["A"]) == int(args["B"])
        if name == "Conv_DoubleToString":
            return str(float(args["InDouble"]))
        if name == "RemoveActiveGameplayEffect":
            assert args["Handle"] in args["self"].effects
            if self.removal_blocked:
                return False
            args["Handle"].stacks -= int(args["StacksToRemove"])
            if not args["Handle"].stacks:
                args["self"].effects.remove(args["Handle"])
            return True
        if name == "PrintString":
            self.effects.append(("log", args["InString"]))
            return None
        return super().return_value(name, args)

    def apply(self, class_path, attribute, delta, asc):
        handle = next((effect for effect in asc.effects if effect.class_path == class_path), None) if self.stack_same else None
        if handle is None:
            handle = ActiveEffect(class_path, attribute, delta, self.inhibit)
            asc.effects.append(handle)
        elif handle.stacks < self.native_limit:
            handle.stacks += 1
        return handle


class TraitFlowTest(unittest.TestCase):
    def test_ten_recipes_stack_on_the_live_asc_and_clear(self):
        for trait_id, attribute, _, _, delta, limit in RECIPES.values():
            with self.subTest(trait=trait_id):
                graph = TraitGraph()
                for index in range(limit):
                    claim_id = "a" + str(index)
                    self.assertTrue(graph.claim(trait_id, claim_id))
                    self.assertTrue(graph.claim(trait_id, claim_id))
                self.assertFalse(graph.claim(trait_id, "over-cap"))
                self.assertAlmostEqual(graph.attribute("DCAttributeSet." + attribute), float(delta) * limit)
                graph.set("EndingRound3744", True)
                graph.controller.pawn = None
                graph.run("ClearRglTraits3745")
                self.assertFalse(graph.asc.effects)
                self.assertFalse(graph.state["RglTraitIds3745"])
                graph.controller.pawn = graph.player
                graph.activate("beta")
                self.assertTrue(graph.claim(trait_id, "a0"))
                self.assertAlmostEqual(graph.attribute("DCAttributeSet." + attribute), float(delta))

    def test_gated_effects_never_count_and_stack_limit_one_can_update(self):
        graph = TraitGraph()
        graph.asset_blocked = True
        self.assertFalse(graph.claim("action-speed", "a"))
        graph.asset_blocked = False
        graph.asc.base["DCAttributeSet.Health"] = 0
        self.assertFalse(graph.claim("action-speed", "a"))
        graph.asc.base["DCAttributeSet.Health"] = 100
        graph.native_limit = 1
        self.assertTrue(graph.claim("action-speed", "a"))
        self.assertTrue(graph.claim("action-speed", "b"))
        self.assertFalse(graph.claim("move-speed", "a"))
        self.assertEqual(graph.state["RglTraitClaims3745"], ["a", "b"])
        self.assertAlmostEqual(graph.attribute("DCAttributeSet.ActionSpeed"), 0.08)
        self.assertEqual(len(graph.asc.effects), 1)
        self.assertEqual(graph.asc.effects[0].stacks, 1)

    def test_only_infinite_non_periodic_effects_are_accepted(self):
        for policy, period in ((0, 0), (2, 0), (1, 1.0)):
            graph = TraitGraph()
            graph.duration_policy = policy
            graph.period = period
            self.assertFalse(graph.claim("strength", "a"))
            self.assertEqual(graph.asc.effects, [])
            self.assertEqual(graph.state["RglTraitClaims3745"], [])

    def test_active_but_saturated_or_ignored_update_keeps_prior_magnitude(self):
        graph = TraitGraph()
        self.assertTrue(graph.claim("physical-power", "a"))
        graph.force_limit = 4
        self.assertFalse(graph.claim("physical-power", "b"))
        self.assertEqual(graph.asc.effects[0].delta, 4)
        graph.force_limit = None
        graph.ignore_update = True
        self.assertFalse(graph.claim("physical-power", "b"))
        graph.ignore_update = False
        self.assertEqual(graph.state["RglTraitClaims3745"], ["a"])
        self.assertEqual(graph.attribute("DCAttributeSet.PhysicalPower"), 4)
        self.assertTrue(graph.claim("physical-power", "b"))
        self.assertEqual(graph.attribute("DCAttributeSet.PhysicalPower"), 8)
        self.assertEqual(len(graph.asc.effects), 1)

    def test_administered_handle_disappears_between_rooms_then_recovers_exact_total_once(self):
        graph = TraitGraph()
        self.assertTrue(graph.claim("strength", "1"))
        self.assertTrue(graph.claim("action-speed", "2"))
        self.assertTrue(graph.claim("strength", "3"))
        graph.asc.effects.pop(0)
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 0)
        for stage in range(4):
            graph.run("AuditRglTraits3745")
            self.assertTrue(graph.state["RglTraitAuditPassed3745"], stage)
            self.assertEqual(graph.state["RglTraitClaims3745"], ["1", "2", "3"])
            self.assertEqual(len(graph.state["RglTraitHandles3745"]), 2)
            self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 6)
            self.assertAlmostEqual(graph.attribute("DCAttributeSet.ActionSpeed"), 0.04)
        graph.asc.effects[-1].inhibited = True
        graph.run("AuditRglTraits3745")
        self.assertFalse(graph.state["RglTraitAuditPassed3745"])
        self.assertFalse(graph.claim("strength", "1"))
        self.assertEqual(len(graph.asc.effects), 2)
        graph.asc.effects[-1].inhibited = False
        graph.run("ClearRglTraits3745")
        self.assertFalse(graph.asc.effects)
        self.assertEqual(graph.state["RglTraitOwnedIds3745"], [])

    def test_cleanup_can_retry_and_preserves_preexisting_effect(self):
        graph = TraitGraph()
        graph.stack_same = False
        _, attribute, class_path, _, _, _ = RECIPES["armor-rating"]
        name = "DCAttributeSet." + attribute
        existing = graph.apply(class_path, name, 12, graph.asc)
        self.assertTrue(graph.claim("armor-rating", "a"))
        graph.removal_blocked = True
        graph.run("ClearRglTraits3745")
        self.assertTrue(graph.state["RglTraitRemovalPending3745"])
        self.assertFalse(graph.claim("armor-rating", "b"))
        graph.removal_blocked = False
        graph.run("ClearRglTraits3745")
        self.assertFalse(graph.state["RglTraitRemovalPending3745"])
        self.assertEqual(graph.asc.effects, [existing])
        self.assertEqual(graph.attribute(name), 12)

    def test_cannot_refresh_foreign_aggregate_of_the_same_class(self):
        graph = TraitGraph()
        _, attribute, class_path, _, _, _ = RECIPES["armor-rating"]
        name = "DCAttributeSet." + attribute
        existing = graph.apply(class_path, name, 19, graph.asc)
        self.assertFalse(graph.claim("armor-rating", "a"))
        graph.run("ClearRglTraits3745")
        self.assertEqual(graph.asc.effects, [existing])
        self.assertEqual(graph.attribute(name), 19)

    def test_inhibited_effect_should_not_be_counted(self):
        graph = TraitGraph()
        graph.inhibit = True
        counted = graph.claim("physical-power", "a")
        self.assertEqual(graph.attribute("DCAttributeSet.PhysicalPower"), 0)
        self.assertFalse(counted)
        self.assertFalse(graph.state["RglTraitClaims3745"])
        self.assertFalse(graph.asc.effects)

    def test_inhibited_instance_is_removed_without_removing_same_class_native_effect(self):
        graph = TraitGraph()
        graph.stack_same = False
        _, attribute, class_path, _, _, _ = RECIPES["armor-rating"]
        name = "DCAttributeSet." + attribute
        existing = graph.apply(class_path, name, 19, graph.asc)
        graph.inhibit = True
        self.assertFalse(graph.claim("armor-rating", "a"))
        self.assertEqual(graph.asc.effects, [existing])
        self.assertEqual(graph.attribute(name), 19)

    def test_wrong_native_modifier_and_failed_rollback_leave_prior_traits(self):
        graph = TraitGraph()
        self.assertTrue(graph.claim("move-speed", "a"))
        graph.native_multiplier = 0
        graph.removal_blocked = True
        self.assertFalse(graph.claim("armor-rating", "b"))
        self.assertTrue(graph.state["RglTraitRollbackPending3745"])
        self.assertFalse(graph.claim("strength", "c"))
        graph.native_multiplier = 1
        graph.removal_blocked = False
        self.assertTrue(graph.claim("strength", "c"))
        self.assertFalse(graph.state["RglTraitRollbackPending3745"])
        self.assertEqual(graph.state["RglTraitClaims3745"], ["a", "c"])
        self.assertEqual(graph.attribute("DCAttributeSet.MoveSpeedAdd"), 4)
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 0)

    def test_death_callback_during_native_apply_clears_new_and_prior_layers(self):
        graph = TraitGraph()
        self.assertTrue(graph.claim("move-speed", "a"))

        def on_death():
            graph.set("EndingRound3744", True)
            graph.controller.pawn = None
            graph.run("ClearRglTraits3745")

        graph.apply_callback = on_death
        self.assertFalse(graph.claim("move-speed", "b"))
        self.assertFalse(graph.state["RglTraitRemovalPending3745"])
        self.assertFalse(graph.state["RglTraitClaims3745"])
        self.assertFalse(graph.asc.effects)


if __name__ == "__main__":
    unittest.main()

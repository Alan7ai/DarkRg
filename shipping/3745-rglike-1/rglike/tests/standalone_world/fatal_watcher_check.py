"""Exercise the generated watcher decisions without loading the game."""

from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
from types import SimpleNamespace
import operator
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
SPEC = spec_from_file_location("rgl_qa_fatal_watcher", Path(__file__).resolve().parents[2] / "fatal/watcher.py")
w = module_from_spec(SPEC)
SPEC.loader.exec_module(w)


class Fixture:
    def __init__(self):
        self.hero = self.actor()
        self.enemy = self.actor()
        self.other = self.actor()
        self.player = self.hero
        self.owner = self.actor()
        self.owner.path = w.MANAGER_CLASS
        self.owner.tag = w.MANAGER_TAG
        self.watch = self.actor()
        self.frame = 12
        self.state = {
            w.key("Live"): True, w.key("Pending"): False, w.key("Applying"): False,
            w.key("Hero"): self.hero, w.key("Enemy"): self.enemy,
            w.key("HeroASC"): self.hero.asc, w.key("EnemyASC"): self.enemy.asc,
            w.key("Health"): w.HEALTH_ATTRIBUTE, w.key("Count"): 0,
        }
        self.applied = []

    @staticmethod
    def actor():
        return SimpleNamespace(authority=True, asc=SimpleNamespace(health=180, dead=False))

    def read(self, value):
        if callable(value):
            return value()
        if isinstance(value, tuple):
            obj, field = value
            return obj(field) if callable(obj) else obj[field]
        if value == "false":
            return False
        if value == "true":
            return True
        try:
            return float(value)
        except (TypeError, ValueError):
            return value

    def branch(self, flow, condition):
        flow = self.read(flow)
        active = self.read(condition) if flow else False
        return flow and bool(active), flow and not active

    def set(self, flow, field, value=None):
        if flow:
            self.state[field] = self.read(value)
        return flow

    def get(self, field):
        return lambda: self.state[field]

    def valid(self, obj):
        return lambda: self.read(obj) is not None

    def same(self, left, right):
        return lambda: self.read(left) is self.read(right)

    def join(self, *flows):
        return any(flows)

    def after(self, flow, node):
        return flow

    def value(self, owner, call, /, **args):
        return lambda: self.call(owner, call, **args)("ReturnValue")

    def call(self, owner, call, /, **args):
        return lambda pin: self.evaluate(call, pin, **{n: self.read(v) for n, v in args.items()})

    def run(self, flow, owner, call, /, **args):
        if flow:
            assert (owner, call) == (w.ASC, "BP_ApplyGameplayEffectSpecToTarget")
            spec, target, source = (self.read(args[n]) for n in ("SpecHandle", "Target", "self"))
            assert self.state[w.key("Applying")]
            self.applied.append((source, target, spec))
            self.confirm(self.hero, spec["Delta"], self.enemy)
            target.health = max(0, target.health + spec["Delta"])
        return flow

    def evaluate(self, method, pin, /, **args):
        if method == "GetOwner":
            return self.owner
        if method == "HasAuthority":
            return args.get("self", self.watch).authority
        if method == "GetObjectClass":
            return args["Object"].path
        if method == "Conv_ClassToSoftClassReference":
            return args["Class"]
        if method == "Conv_SoftClassReferenceToString":
            return args["SoftClassReference"]
        if method == "ActorHasTag":
            return args["self"].tag == args["Tag"]
        if method == "GetPlayerPawn":
            return self.player
        if method == "GetAbilitySystemComponent":
            return args["Actor"].asc
        if method == "GetGameplayTagCount":
            return int(args["self"].dead)
        if method == "GetFrameCount":
            return self.frame
        if method == "GetEffectContext":
            return args["SpecHandle"]["Context"]
        if method == "EffectContextHasHitResult":
            return args["EffectContext"] is not None
        if method == "EffectContextGetHitResult":
            return args["EffectContext"]
        if method == "BreakHitResult":
            assert pin == "HitActor"
            return args["Hit"]
        if method == "GetGameplayAttributeValue":
            return True if pin == "bFound" else args["self"].health
        if method == "GetModifiedAttributeMagnitude":
            return args["SpecHandle"]["Delta"]
        if method == "NearlyEqual_FloatFloat":
            return abs(args["A"] - args["B"]) <= args["ErrorTolerance"]
        if method == "MakeOutgoingSpec":
            return {"Class": args["GameplayEffectClass"], "Context": args["Context"]}
        if method == "AssignSetByCallerMagnitude":
            assert args["DataName"] == "RglFatalDelta"
            return {**args["SpecHandle"], "Delta": args["Magnitude"]}
        operations = {
            "EqualEqual": operator.eq, "Greater": operator.gt, "Less": operator.lt,
            "Subtract": operator.sub, "Add": operator.add,
        }
        return operations[method.split("_")[0]](args["A"], args["B"])

    def lose(self, new):
        old = self.enemy.asc.health
        self.enemy.asc.health = new
        w.health_changed(self, {"Changed": True, "OldValue": old, "NewValue": new})

    def confirm(self, source, delta, context=None):
        w.effect_applied(self, {"OnApplied": True, "Source": source,
                               "SpecHandle": {"Delta": delta, "Context": context}}, "FinishClass")


class WatcherCheck(unittest.TestCase):
    def test_net_damage_from_hit_with_and_without_collision_data(self):
        for with_hit in (True, False):
            with self.subTest(with_hit=with_hit):
                fix = Fixture()
                fix.lose(140)
                context = fix.enemy if with_hit else None
                fix.confirm(fix.hero, -40, context)
                fix.confirm(fix.hero, -40, context)
                self.assertEqual(fix.applied, [(fix.hero.asc, fix.enemy.asc,
                                              {"Class": "FinishClass", "Context": context, "Delta": -9959})])
                self.assertEqual(fix.state[w.key("OriginalDamage")], 40)
                self.assertEqual(fix.state[w.key("Supplement")], 9959)
                self.assertEqual(fix.state[w.key("Count")], 1)
                self.assertEqual(fix.enemy.asc.health, 0)

    def test_without_matching_damage_evidence(self):
        for reason in ("foreign-source", "foreign-target", "stale-frame", "healing",
                       "mismatched-delta", "native-death", "no-change", "changed-again"):
            with self.subTest(reason=reason):
                fix = Fixture()
                loss = {"healing": 195, "native-death": 0, "no-change": 180}.get(reason, 140)
                fix.lose(loss)
                if reason == "stale-frame":
                    fix.frame += 1
                if reason == "changed-again":
                    fix.enemy.asc.health -= 1
                delta = 15 if reason == "healing" else (-39 if reason == "mismatched-delta" else -40)
                source = fix.other if reason == "foreign-source" else fix.hero
                impact = fix.other if reason == "foreign-target" else fix.enemy
                fix.confirm(source, delta, impact)
                self.assertEqual(fix.applied, [])

    def test_ended_binding_changed_possession_and_replaced_component(self):
        for reason in ("manager-off", "release", "non-authority", "another-pawn", "replaced-asc"):
            with self.subTest(reason=reason):
                fix = Fixture()
                fix.lose(140)
                if reason == "manager-off":
                    fix.owner.tag = ""
                elif reason == "release":
                    fix.state[w.key("Live")] = False
                elif reason == "non-authority":
                    fix.watch.authority = False
                elif reason == "another-pawn":
                    fix.player = fix.other
                elif reason == "replaced-asc":
                    fix.enemy.asc = fix.other.asc
                fix.confirm(fix.hero, -40)
                self.assertEqual(fix.applied, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

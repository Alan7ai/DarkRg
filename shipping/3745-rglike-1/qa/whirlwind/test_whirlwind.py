"""Execute the generated Blueprint control flow with transient GAS fixtures."""
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import unittest

UE = Path(__file__).resolve().parents[2] / "framework/ue"
sys.path.insert(0, str(UE))
from room_adapter import generate
from whirlwind import action_query_text


def graph_code():
    source = generate()
    compile(source, "local_manager", "exec")
    assert source.count('FunctionName="WatchWhirlwind3745"') == 3
    assert 'SourceArray=get("SkillActionPending3745")' in source
    begin = source.index("def build_whirlwind_observer():")
    end = source.index("\nbuild_whirlwind_observer()", begin) + len("\nbuild_whirlwind_observer()")
    return compile(source[begin:end], "generated_whirlwind", "exec")


GRAPH = graph_code()
SPIN = "AM_BattleAxe_Whirlwind"
SKILL = "GA_Whirlwind_C"
WEAPON = "GA_BattleAxeWhirlwind_C"


def ability(kind, **flags):
    return SimpleNamespace(**dict(dict(kind=kind, instance=True, active=True, avatar="pawn", asc="asc",
                                       montage=None), **flags))


class Fixture:
    def __init__(self, *abilities):
        self.specs = abilities
        self.ended = []
        self.notes = []
        self.buffs = set()
        self.effects = {}
        self.removed = []
        self.time = 0.
        self.on_remove = lambda: None
        self.scans = 0
        self.end_callback = lambda: None
        self.pawn, self.asc, self.anim = "pawn", "asc", "anim"
        self.local = self.authority = True
        self.state = dict(RoundPawn3744="pawn", RoundCharacter3744="pawn", RoundController3744="pc",
                          Record="record", EndingRound3744=False, SkillActionPending3745=[])
        for part in ("Activate","Animating"):
            self.state["Rogue"+part+"Query3745"] = action_query_text(part)
        edges = {}

        def read(v):
            if callable(v):
                return v()
            if isinstance(v, tuple):
                return v[0].output(v[1])
            return {"false": False, "true": True}.get(v, v) if isinstance(v,str) else v

        class Node:
            def __init__(n, name, **inputs):
                n.name, n.inputs = name, inputs

            def output(n, pin):
                a = {k: read(v) for k, v in n.inputs.items()}
                obj = a.get("self")
                match n.name:
                    case "each": return n.current
                    case "GetAllAbilities": return self.specs
                    case "GetGameplayAbilityFromSpecHandle":
                        spec = a["AbilitySpecHandle"]
                        return spec if pin == "ReturnValue" else spec.instance
                    case "IsGameplayAbilityActive":
                        assert a["GameplayAbility"].instance
                        return a["GameplayAbility"].active
                    case "GetAvatarActorFromActorInfo": return obj.avatar
                    case "GetAbilitySystemComponentFromActorInfo": return obj.asc
                    case "Not_PreBool": return not a["A"]
                    case "BooleanOR": return a["A"] or a["B"]
                    case "BooleanAND": return a["A"] and a["B"]
                    case "K2_GetPawn": return self.pawn
                    case "IsLocalController": return self.local
                    case "HasAuthority": return self.authority
                    case "GetAbilitySystemComponent": return self.asc
                    case "Mesh": return "mesh"
                    case "GetAnimInstance": return self.anim
                    case "GetCurrentMontage": return self.montage if obj == "pawn" else obj.montage
                    case "GetGameplayTagCount":
                        assert obj == self.asc
                        if 'State.Character.Act.Skill.' in a["GameplayTag"]:
                            k = a["GameplayTag"].split('.')[-1][:-2]
                            return len(self.effects.get(k, []))
                        return int(a["GameplayTag"][len('(TagName="State.ActorStatus.Buff.'):-2] in self.buffs)
                    case "GetActiveEffects" | "GetActiveGameplayEffectStackCount" | \
                         "GetActiveGameplayEffectStartTime" | "RemoveActiveGameplayEffect":
                        return n.result
                    case "GetGameplayEffectFromActiveEffectHandle": return a["ActiveHandle"]
                    case "EqualEqual_ActiveGameplayEffectHandle": return a["A"] is a["B"]
                    case "EqualEqual_IntInt": return int(a["A"]) == int(a["B"])
                    case "Subtract_DoubleDouble": return float(a["A"]) - float(a["B"])
                    case "GreaterEqual_DoubleDouble": return float(a["A"]) >= float(a["B"])
                    case "LessEqual_DoubleDouble": return float(a["A"]) <= float(a["B"])
                    case "Array_Get": return a["TargetArray"][int(a["Index"])]
                    case "Greater_IntInt": return int(a["A"]) > int(a["B"])
                    case "GreaterEqual_IntInt": return int(a["A"]) >= int(a["B"])
                    case "Array_Length": return len(a["TargetArray"])
                    case "IsAnyMontagePlaying": return self.blending or self.montage is not None
                    case "GetObjectName": return a["Object"]
                    case "GetObjectClass": return a["Object"].kind
                    case "GetClassDisplayName": return a["Class"]
                    case "EqualEqual_StrStr": return a["A"] == a["B"]
                    case "Contains": return a["Substring"] in a["SearchIn"]
                    case "Concat_StrStr": return a["A"] + a["B"]
                    case _: raise AssertionError(n.name)

        def emit(pin):
            if pin in edges:
                edges[pin]()

        def connect(src, action):
            assert src not in edges, src
            edges[src] = action

        def branch(src, condition):
            yes, no = object(), object()
            connect(src, lambda: emit(yes if read(condition) else no))
            return yes, no

        def join(*sources):
            out = object()
            for src in sources:
                connect(src, lambda: emit(out))
            return out

        def after(src, node):
            out = object()

            def execute():
                a = {k: read(v) for k, v in node.inputs.items()}
                match node.name:
                    case "set": self.state.update(a)
                    case "note": self.notes.append(a["stage"])
                    case "GetAllAbilities": self.scans += 1
                    case "Array_Add": a["TargetArray"].append(a["NewItem"])
                    case "QueueSkillTrace3745": pass
                    case "GetActiveEffects":
                        assert a['self'] == self.asc
                        k = a["Query"].split("State.Character.Act.Skill.")[1].split('"')[0]
                        assert k in ("Activate","Animating")
                        node.result = list(self.effects.get(k, []))
                    case "GetActiveGameplayEffectStackCount": node.result = a["ActiveHandle"].count
                    case "GetActiveGameplayEffectStartTime": node.result = a["ActiveHandle"].start
                    case "RemoveActiveGameplayEffect":
                        assert a["self"] == self.asc and int(a["StacksToRemove"]) == 1
                        assert not self.blending and not self.montage
                        handle = a["Handle"]
                        node.result = any(handle is fx for fx in self.effects[handle.part])
                        if node.result:
                            self.effects[handle.part] = [x for x in self.effects[handle.part] if x is not handle]
                            self.removed.append(handle.part)
                            self.on_remove()
                    case "K2_EndAbilityLocally":
                        obj = a["self"]
                        assert obj.instance and obj.active and not self.blending and not self.montage
                        obj.active = False
                        self.ended.append(obj.kind)
                        self.end_callback()
                    case "BindRogueActions3745" | "RetireRogueActions3745" | \
                         "CaptureWhirlwind3745" | "FinishWhirlwind3745" | "ResetWhirlwind3745" | \
                         "WatchSkillAction3745" | "CaptureSkillAction3745" | "ResetSkillAction3745":
                        self.state.update(a)
                        emit((node.name, "then"))
                    case _: raise AssertionError(node.name)
                emit(out)
            connect(src, execute)
            return out

        def foreach(src, array):
            loop = Node("each")

            def execute():
                for loop.current in read(array):
                    emit((loop, "LoopBody"))
                emit((loop, "Completed"))

            connect(src, execute)
            return loop

        def make_graph(bp, name):
            return SimpleNamespace(name=name, add_get_member_variable_node=lambda k, owner: Node(k))

        class Entry(str):
            def output(self, pin):
                return fixture.state[pin]

        fixture = self
        context = dict(g=None, bp=None, u=SimpleNamespace(BlueprintGraphEditor=SimpleNamespace(get_graph_editor_by_name=make_graph)),
                       L=SimpleNamespace(generated_class=lambda bp: SimpleNamespace(get_path_name=lambda: "manager")),
                       wire=lambda n, k, v: n.inputs.update({k: v}),
                       get=lambda k: lambda: self.state.get(k),
                       equal=lambda a, b: lambda: read(a) is read(b),
                       valid=lambda v: lambda: read(v) is not None,
                       call=lambda owner, name, **kw: Node(name, **kw),
                       value=lambda owner, name, **kw: (Node(name, **kw), "ReturnValue"),
                       branch=branch, join=join, foreach=foreach, after=after,
                       entry=lambda: (Entry(context["g"].name), "then"),
                       store=lambda src, k, v: after(src, Node("set", **{k: v})),
                       reset_ref=lambda src, k: after(src, Node("set", **{k: None})),
                       now=lambda: lambda: self.time, hallway_text=lambda kind, v: v,
                       crypt_actor_field=lambda stage, key, v: stage,
                       floor1_record=lambda src, field, stage: after(src, Node("note", stage=stage)))
        exec(GRAPH, context)
        assert context["g"] is None
        self.emit = emit
        emit(("ResetWhirlwind3745", "then"))
        emit(("ResetSkillAction3745", "then"))

    def tick(self, montage=None, blending=False):
        self.time += 0.1
        self.montage, self.blending = montage, blending
        self.emit(("WatchWhirlwind3745", "then"))

    def settle(self):
        for _ in range(4):
            self.tick()


class Whirlwind(unittest.TestCase):
    def test_blend_and_end_order(self):
        f = Fixture(ability(SKILL), ability(WEAPON), ability("GA_Rage_C"))
        for _ in range(30):
            f.tick(SPIN)
        for _ in range(15):
            f.tick(blending=True)
        f.tick()
        self.assertEqual(f.ended, [])
        f.settle()
        self.assertEqual(f.ended, [WEAPON, SKILL])
        self.assertEqual(f.notes.count("ended-local"), 2)
        self.assertTrue(f.specs[2].active)

    def test_native_callback(self):
        f = Fixture(ability(WEAPON), ability(SKILL))
        f.tick(SPIN)
        f.end_callback = lambda: setattr(f.specs[1], "active", False)
        f.settle()
        self.assertEqual(f.ended, [WEAPON])

    def test_native_end(self):
        f = Fixture(ability(WEAPON))
        f.tick(SPIN)
        f.specs[0].active = False
        f.settle()
        self.assertEqual(f.ended, [])

    def test_discard_invalid(self):
        for spec in (ability(WEAPON, instance=False), ability(WEAPON, active=False),
                     ability(SKILL, avatar="other"), ability(WEAPON, asc="other"),
                     ability("GA_IceHarpy_Attack_Whirlwind_C"), ability("GA_WhirlwindBase_C")):
            with self.subTest(spec=spec):
                f = Fixture(spec)
                f.tick(SPIN)
                f.settle()
                self.assertEqual(f.ended, [])

    def test_duplicate(self):
        f = Fixture(ability(WEAPON), ability(WEAPON), ability(SKILL))
        f.tick(SPIN)
        f.settle()
        self.assertEqual(f.ended, [])

    def test_interrupted_or_missing(self):
        for montage in (None, "AM_Attack_Whirlwind", "AM_Rage", "AM_BattleAxe_Whirlwind_Copy"):
            f = Fixture(ability(SKILL))
            f.tick(montage)
            f.settle()
            self.assertEqual(f.ended, [])
        f = Fixture(ability(SKILL))
        f.tick(SPIN)
        f.tick("AM_Stagger")
        f.settle()
        self.assertEqual(f.ended, [])

    def test_changed_owner(self):
        for field, new in (("authority", False), ("local", False), ("pawn", "other"),
                           ("asc", "other"), ("anim", "other"), ("anim", None)):
            with self.subTest(field=field):
                f = Fixture(ability(WEAPON))
                f.tick(SPIN)
                setattr(f, field, new)
                f.settle()
                self.assertEqual(f.ended, [])
        f = Fixture(ability(SKILL))
        f.tick(SPIN)
        f.state["EndingRound3744"] = True
        f.settle()
        self.assertEqual(f.ended, [])

    def test_second_cast(self):
        f = Fixture(ability(SKILL))
        for _ in range(2):
            f.specs[0].active = True
            f.tick("AM_Barbarian_Whirlwind_TwoHand")
            f.tick()
            f.tick(SPIN)
            f.settle()
        self.assertEqual(f.ended, [SKILL, SKILL])


ROGUE = "AM_Rogue_Base_Instant"
FIGHTER = "AM_Fighter_Base_Instant"
ROLL = "AM_Skill_TumblingB"
ROLL_GA = "GA_Tumbling_C"


class RogueInstant(unittest.TestCase):
    @staticmethod
    def state(suffix="Rupture", *, buffs=True):
        obj = ability("GA_"+suffix+"_C",montage=ROGUE)
        f = Fixture(obj)
        if buffs:
            f.buffs.add(suffix)
        f.effects = {part:[SimpleNamespace(part=part,kind="GE_Inf_TagOnly_C",start=f.time,count=1)]
                     for part in ("Activate","Animating")}
        return f,obj

    def test_attack_lock_removed_while_native_hit_listener_and_buff_survive(self):
        for name in ("Rupture","Hide"):
            with self.subTest(name=name):
                f,obj = self.state(name)
                f.tick(ROGUE)
                self.assertIn("cast-bound",f.notes)
                f.tick(ROGUE)
                obj.montage=None
                for _ in range(6):
                    f.tick(blending=True)
                f.tick()
                self.assertFalse(f.removed)
                f.tick()
                self.assertEqual(f.removed,["Animating","Activate"])
                for _ in range(90):
                    f.tick()
                self.assertTrue(obj.active)
                self.assertEqual(f.buffs,{name})
                self.assertFalse(f.ended)
                self.assertEqual(f.scans,1)
                self.assertEqual(f.notes.count("cast-retired"),1)
                # The test deliberately never clears the buff to enable attack.
                self.assertFalse(any(f.effects.values()))

    def test_new_rogue_action_is_not_blocked_by_a_pending_rupture(self):
        f,obj = self.state()
        for name in ("Rupture","Hide","Hide"):
            if name=="Hide":
                obj = ability("GA_Hide_C",montage=ROGUE)
                f.specs=(f.specs[0],obj)
                f.buffs.add(name)
                for part in f.effects:
                    f.effects[part]=[SimpleNamespace(part=part,kind="GE_Inf_TagOnly_C",start=f.time,count=1)]
            f.tick(ROGUE)
            obj.montage=None
            f.settle()
            self.assertFalse(any(f.effects.values()))
            self.assertIn("Rupture",f.buffs)
            self.assertTrue(f.specs[0].active)
            if name=="Hide":
                self.assertIn(name,f.buffs)
                f.buffs.remove(name)
                obj.active=False
                f.tick()
        self.assertEqual(f.removed,["Animating","Activate"]*3)
        self.assertFalse(f.ended)

    def test_replacement_stacking_or_unrelated_effect_is_never_removed(self):
        for bad in ("old","stack","duplicate","wrong-class","replaced","shared","no-buff",
                    "wrong-avatar","wrong-owner","death","recast","other-montage","no-activation"):
            with self.subTest(case=bad):
                f,obj=self.state(buffs=bad!="no-buff")
                a=f.effects["Activate"][0]
                if bad=="old": a.start=-2
                if bad=="stack": a.count=2
                if bad=="wrong-class": a.kind="GE_Duration_Attribute_C"
                if bad=="duplicate": f.effects["Activate"].append(a)
                if bad=="shared": f.effects["Animating"]=[a]
                if bad=="no-activation": obj.active = False
                f.tick(ROGUE)
                obj.montage=None
                f.tick()
                if bad=="replaced": f.effects["Activate"]=[SimpleNamespace(**vars(a))]
                if bad=="wrong-avatar": obj.avatar="other"
                if bad=="wrong-owner": obj.asc=f.asc="other"
                if bad=="death": f.state["EndingRound3744"]=True
                if bad=="recast":
                    obj.montage=ROGUE
                    f.tick(ROGUE)
                    obj.montage=None
                if bad=="other-montage": f.tick("AM_Attack")
                f.settle()
                self.assertFalse(f.removed)
                self.assertFalse(f.ended)

    def test_recheck_between_effects_and_native_expiration(self):
        for scenario in ("end","attack","first-gone","buff-gone","independent","buff-expired","new-asc","new-anim","new-pawn","detached"):
            with self.subTest(case=scenario):
                f,obj=self.state("Hide")
                if scenario=="independent":
                    f.effects["Animating"].clear()
                f.tick(ROGUE)
                obj.montage=None
                f.tick()
                if scenario=="end": f.on_remove=lambda: setattr(obj,'active',False)
                if scenario=="attack": f.on_remove=lambda: setattr(f,'montage',"AM_Attack")
                if scenario=="buff-expired": f.on_remove=f.buffs.clear
                if scenario=="new-asc": f.on_remove=lambda: setattr(f,'asc',"another-asc")
                if scenario=="new-anim": f.on_remove=lambda: setattr(f,'anim',"another-anim")
                if scenario=="new-pawn": f.on_remove=lambda: setattr(f,'pawn',"another-pawn")
                if scenario=="detached": f.on_remove=lambda: f.state.update(SkillActionSubject3745=None)
                if scenario=="first-gone": f.effects["Animating"].clear()
                if scenario=="buff-gone": f.buffs.clear()
                f.settle()
                self.assertFalse(f.ended)
                self.assertEqual(f.removed,{"first-gone":["Activate"],"independent":["Activate"],
                    "buff-gone":[]}.get(scenario,["Animating"]))

    def test_residual_stealth_is_preserved_and_waiting_ability_may_keep_its_montage(self):
        f,obj=self.state("Hide",buffs=False)
        f.buffs.update(["Invisible.Cloaking","Stealth.Steps"])
        f.tick(ROGUE)
        f.settle()
        self.assertEqual(f.removed,["Animating","Activate"])
        self.assertTrue(obj.active)
        self.assertEqual(f.buffs,{"Invisible.Cloaking","Stealth.Steps"})
        self.assertFalse(f.ended)


class SkillAction(unittest.TestCase):
    def test_exact_native_ability_imports_and_tags(self):
        path = Path(__file__).resolve().parents[1]/"skill-catalog"/"catalog.json"
        catalog = json.loads(path.read_text(encoding="utf-8"))
        abilities = {a["asset"].split("/")[-1]:a for a in catalog["abilities"]}
        tags = {t for effect in catalog["effects"] for t in effect["tags"]}
        skills = ("Hide","Rupture","CutThroat","WeakpointAttack","VictoryStrike")
        for skill in skills:
            self.assertIn("State.ActorStatus.Buff."+skill,tags)
        for tag in ("Invisible.Cloaking","Invisible.Perfect","Stealth.Steps"):
            self.assertIn("State.ActorStatus.Buff."+tag,tags)
        for skill in (*skills,"Tumbling","DualStrike_Route","Item_PommelStrike",
                      "HeaterShield_ShieldSlam","Buckler_ShieldSlam","LanternShield_ShieldSlam",
                      "RoundShield_ShieldSlam","Pavise_ShieldSlam"):
            with self.subTest(skill=skill):
                imports = abilities["GA_"+skill]["imports"]
                anim, = [p.split("/")[-1] for p in imports if "/AM_" in p]
                f = Fixture(ability("GA_"+skill+"_C",montage=anim))
                f.tick(anim)
                self.assertIn("captured",f.notes)

    def test_specific_action_must_release_its_own_montage(self):
        shields = ("HeaterShield","Buckler","LanternShield","RoundShield","Pavise")
        for kind, anim in ((ROLL_GA,ROLL), ("GA_DualStrike_Route_C","AM_Skill_DualStrike"),
                           ("GA_Item_PommelStrike_C","AM_Skill_PommelStrike_RightHand"),
                           *(("GA_"+name+"_ShieldSlam_C","AM_"+name+"_Slam") for name in shields)):
            with self.subTest(kind=kind):
                f = Fixture(ability(kind,montage=anim),ability("GA_DualStrike_ItemAbility_C",montage=anim))
                for _ in range(20):
                    f.tick(anim)
                f.settle()
                self.assertEqual(f.scans,1)
                self.assertFalse(f.ended)
                f.specs[0].montage = None
                f.tick(blending=True)
                f.tick()
                self.assertFalse(f.ended)
                f.settle()
                self.assertEqual(f.ended,[kind])

    def test_other_delayed_skills_wait_for_simulated_consumption(self):
        for suffix in ("CutThroat","WeakpointAttack","VictoryStrike"):
            with self.subTest(skill=suffix):
                montage = FIGHTER if suffix == "VictoryStrike" else ROGUE
                obj = ability("GA_"+suffix+"_C",montage=montage)
                f = Fixture(obj)
                f.tick(montage)
                f.buffs.add(suffix)
                f.tick(montage)
                obj.montage = None
                for _ in range(100):
                    f.tick()
                self.assertEqual(f.notes.count("buff-active"),1)
                self.assertFalse(f.ended)
                f.tick("AM_Attack")
                f.buffs.clear()
                f.tick("AM_Attack")
                f.tick(blending=True)
                f.tick()
                self.assertFalse(f.ended)
                f.settle()
                self.assertEqual(f.ended,[obj.kind])

    def test_stealth_remnants_and_unobserved_effect(self):
        for residual in ("Invisible.Cloaking","Invisible.Perfect","Stealth.Steps",None):
            with self.subTest(residual=residual):
                f = Fixture(ability("GA_Hide_C",montage=ROGUE))
                if residual:
                    f.buffs.add("Hide")
                f.tick(ROGUE)
                f.specs[0].montage = None
                f.buffs = {residual} if residual else set()
                f.settle()
                self.assertFalse(f.ended)
                if residual:
                    f.buffs.clear()
                    f.settle()
                    self.assertFalse(f.ended)
                else:
                    self.assertIn("buff-unobserved",f.notes)

    def test_no_synthetic_completion_on_invalid_or_wrong_owner(self):
        for obj in (ability("GA_Sprint_C",montage=ROLL),ability("GA_PlayDead_C",montage=ROLL),
                    ability(ROLL_GA,montage=ROGUE),ability(ROLL_GA,montage=ROLL,instance=False),
                    ability("GA_Rupture_C",montage=ROLL),ability(ROLL_GA,montage=ROLL,avatar="other"),
                    ability(ROLL_GA,montage=ROLL,asc="other")):
            with self.subTest(spec=obj):
                f = Fixture(obj)
                f.tick(ROLL)
                obj.montage = None
                f.settle()
                self.assertFalse(f.ended)
        f = Fixture(ability(ROLL_GA,montage=ROLL),ability(ROLL_GA,montage=ROLL))
        f.tick(ROLL)
        for obj in f.specs:
            obj.montage = None
        f.settle()
        self.assertFalse(f.ended)

    def test_native_completion_recast_and_interruption(self):
        for event in ("native","recast","interrupt","death","asc","anim"):
            with self.subTest(event=event):
                obj = ability(ROLL_GA,montage=ROLL)
                f = Fixture(obj)
                f.tick(ROLL)
                obj.montage = None
                f.tick()
                if event=="native":
                    obj.active = False
                elif event=="recast":
                    obj.montage = ROLL
                    f.tick(ROLL)
                    obj.montage = None
                elif event=="interrupt":
                    f.tick("AM_Interrupt")
                elif event=="death":
                    f.state["EndingRound3744"] = True
                elif event=="asc":
                    f.asc = obj.asc = "changed"
                else:
                    f.anim = "changed"
                f.settle()
                self.assertFalse(f.ended)

    def test_idle_cost_and_first_floor(self):
        f = Fixture(ability(ROLL_GA,montage=ROLL))
        f.state["Record"] = None
        f.settle()
        f.tick("AM_Unrelated")
        self.assertEqual(f.scans,0)
        f.tick(ROLL)
        f.specs[0].montage = None
        f.settle()
        self.assertIn("SkillAction3745=ended-local",f.state["SkillActionPending3745"])
        self.assertEqual(f.scans,1)


if __name__ == "__main__":
    unittest.main()

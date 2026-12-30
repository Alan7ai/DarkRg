"""Interpret the actual shared Blueprint author graph, with fake native observations."""
from pathlib import Path
import sys
import unittest

import spider_web as sw

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "candidates/3745-rglike-1/rglike/tests/director"))
from graph_runtime import GraphRuntime


class Object:
    def __init__(self, **attrs):
        vars(self).update(attrs)


def trap():
    aura = Object(path=sw.HITBOX, profile="Custom", touch=True, query=True)
    ability = Object(path=sw.GA, active=False, instance=True)
    return Object(parts=[aura], path=sw.WEB, distance=420., collision=True, tags=set(), grants=[ability])


class Simulation(GraphRuntime):
    def __init__(self, area_route=""):
        super().__init__({})
        self.player.tags = set()
        self.overlaps, self.sent, self.logs = [], [], []
        self.placed=[]
        self.loaded=True
        self.capsule = object()
        for key, kind in dict(RoundPawn3744="object", PlanReady="bool", EndingRound3744="bool",
                              WebOverlap3745="array", WebTouch3745="array", WebPrevious3745="array",
                              WebPrimed3745="array", WebKeep3745="array", WebQuery3745="bool", WebClass3745="object",
                              WebActive3745="bool", WebGranted3745="bool", WebSlow3745="bool").items():
            self.declare(self.manager, key, kind)
        self.state.update(RoundPawn3744=self.player, PlanReady=True)
        self.add_graph(self.manager, "PollSpiderWeb3745")
        self.add_graph(self.manager, "PrimeSpiderWeb3745")
        self.env.update(manager_class="manager", boss_gas="gas", boss_asc="asc",
            crypt_actor_class=lambda obj:self.value("actor","ClassPath",obj=obj),
            crypt_soft_class_name=lambda cls:cls,
            boss_tag=lambda asc,tag:self.value("asc","Tag",asc=asc,tag=tag),
            crypt_actor_contains=lambda field,obj:self.value("array","Contains",arr=self.get(field),obj=obj),
            crypt_bool=lambda op,**args:self.value("math",op,**args))
        self.callbacks["NoteSpiderWeb3745"] = lambda Subject,Stage:self.logs.append(Stage)
        start = sw.BODY.index('g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PrimeSpiderWeb3745")')
        exec(area_route + sw.BODY[:sw.BODY.index("g=u.BlueprintGraphEditor")] + sw.BODY[start:], self.env)

    def operation(self, node, frame):
        if node.name == "GetAllActorsOfClass":
            assert self.read(node.inputs["ActorClass"],frame)==sw.WEB
            return {"OutActors":self.placed}
        if node.name == "SetClassPropertyByName":
            self.set(self.read(node.inputs["PropertyName"],frame),self.read(node.inputs["Value"],frame))
            return {}
        if node.name == "GetOverlappingActors":
            return {"OverlappingActors":self.overlaps}
        if node.name == "GetAllAbilities":
            return {"OutAbilityHandles":self.read(node.inputs["self"], frame).grants}
        if node.name == "GetGameplayAbilityFromSpecHandle":
            grant = self.read(node.inputs["AbilitySpecHandle"], frame)
            return {"ReturnValue":grant, "bIsInstance":grant.instance}
        return super().operation(node, frame)

    def return_value(self, name, a):
        obj = a.get("self")
        if name == "MakeSoftClassPath": return a["PathString"]
        if name == "Conv_SoftClassPathToSoftClassRef": return a["SoftClassPath"]
        if name == "Conv_SoftClassReferenceToClass": return a["SoftClass"] if self.loaded else None
        if name == "ClassIsChildOf": return a["TestClass"]==sw.WEB
        if name == "IsValidClass": return bool(a["Class"])
        if name == "GetDistanceTo": return a["OtherActor"].distance
        if name == "LessEqual_DoubleDouble": return float(a["A"]) <= float(a["B"])
        if name == "GetAbilitySystemComponent": return a["Actor"]
        if name == "Tag": return a["tag"] in a["asc"].tags
        if name == "GetComponentByClass": return self.capsule
        if name == "ClassPath": return a["obj"].path
        if name == "GetActorEnableCollision": return obj.collision
        if name == "K2_GetComponentsByClass": return obj.parts
        if name == "GetCollisionProfileName": return obj.profile
        if name == "EqualEqual_NameName": return a["A"] == a["B"]
        if name == "K2_IsQueryCollisionEnabled": return obj.query
        if name == "IsOverlappingComponent": return obj.touch and a["OtherComp"] is self.capsule
        if name == "Contains": return a["obj"] in a["arr"]
        if name == "IsGameplayAbilityActive": return a["GameplayAbility"].active
        if name == "SendGameplayEventToActor":
            assert a["EventTag"] == '(TagName="Ability.Props.Activate")'
            self.sent.append(a["Actor"])
            return None
        return super().return_value(name,a)

    def prime(self, *placed):
        self.placed=list(placed)
        self.run("PrimeSpiderWeb3745")

    def tick(self, *overlaps):
        self.overlaps = list(overlaps)
        self.run("PollSpiderWeb3745")


class WebTests(unittest.TestCase):
    def test_both_branches(self):
        for branch, name in (("3745", "room_graph_3744"), ("3745-rglike-1", "rgl_graph")):
            source = ROOT / "candidates" / branch / "research/lower-floor-3744/Saved/Package3744" / (name+".py")
            graph = sw.install(source.read_text(encoding="utf8"))
            compile(graph, name, "exec")
            self.assertEqual(sw.install(graph), graph)
            self.assertEqual(graph.count('FunctionName="PollSpiderWeb3745"'), 3)
            self.assertEqual(graph.count(sw.BODY), 1)

    def test_contact_edges(self):
        s, a, b = Simulation(), trap(), trap()
        a.parts *= 2
        a.grants *= 2
        s.prime(a,b)
        self.assertEqual(s.sent,[a,b])
        s.tick(a,a,b)
        s.tick(a,b)
        self.assertEqual(s.logs,["prime","prime","contact","contact"])
        s.tick(b)
        s.tick(a,b)
        s.prime(a,b)
        self.assertEqual(s.sent,[a,b])
        self.assertEqual(s.logs[-1],"contact")
        s.tick()
        self.assertFalse(s.state["WebPrevious3745"])

    def test_authority_and_end(self):
        s, a = Simulation(), trap()
        s.authority = False
        s.prime(a)
        s.tick(a)
        s.authority = True
        s.state["EndingRound3744"] = True
        s.prime(a)
        s.tick(a)
        s.state["EndingRound3744"] = False
        s.player.tags.add("Mode.Death")
        s.prime(a)
        s.tick(a)
        self.assertEqual(s.sent, [])

    def test_native_ownership(self):
        s = Simulation()
        webs = [trap() for _ in range(10)]
        webs[0].tags.add("State.Interactable.Deactivated")
        webs[1].tags.add("State.Props.Activated")
        webs[2].grants[0].active = True
        webs[3].grants = []
        webs[4].grants[0].path = "another ability"
        webs[5].parts[0].profile = "Aura"
        webs[5].parts[0].path = "unrelated component"
        webs[6].parts[0].touch = False
        webs[7].parts[0].query = False
        webs[8].collision = False
        webs[9].path = "BP_GiantSpider_CobWeb"
        s.prime(*webs)
        self.assertEqual(s.sent, [webs[1], webs[6]])
        self.assertEqual(s.logs, ["prime", "native-active", "prime"])
        s.tick(*webs)
        self.assertEqual(s.logs[3:],["native-state","contact","contact","contact"])
        webs[2].grants[0].active=False
        s.prime(*webs)
        self.assertEqual(s.sent, [webs[1], webs[6]])

    def test_deferred_grant_distance_and_unload(self):
        s,a=Simulation(),trap()
        a.distance=2201
        s.prime(a)
        self.assertFalse(s.sent)
        a.distance=2200
        grant=a.grants.pop()
        s.prime(a)
        self.assertFalse(s.sent)
        a.grants.append(grant)
        s.prime(a)
        self.assertEqual(s.sent,[a])
        a.distance=5000
        s.prime(a)
        a.distance=120
        s.prime(a)
        self.assertEqual(s.sent,[a])
        s.prime()
        self.assertFalse(s.state['WebPrimed3745'])
        b=trap()
        s.prime(b)
        self.assertEqual(s.sent,[a,b])
        s.loaded=False
        s.prime()
        self.assertFalse(s.state['WebPrimed3745'])

    def test_status_observation(self):
        s = Simulation()
        s.player.tags.add(sw.TAGS[-1])
        s.tick()
        s.tick()
        s.player.tags.clear()
        s.tick()
        s.tick()
        self.assertEqual(s.logs, ["slow-start", "slow-end"])
        self.assertEqual(s.sent, [])


if __name__ == "__main__":
    unittest.main()

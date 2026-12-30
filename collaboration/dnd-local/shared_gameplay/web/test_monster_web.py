from types import SimpleNamespace as Obj
import unittest

from test_spider_web import ROOT, Simulation, sw
import monster_web as mw


class AreaObservation(Simulation):
    def __init__(self, rogue):
        super().__init__(mw.AREA_ROUTE)
        self.rows = []
        self.add_graph(self.manager,"ObserveMonsterWeb3745")
        self.graphs["ObserveMonsterWeb3745"].add_graph_input_parameter("Subject","object")
        for name,kind in (("MonsterWebSeen3745","array"),("SkillTraceClosed3745","bool"),
                          ("IdentityRecord3744","object"),("PlanMatch","string")):
            self.declare(self.manager,name,kind)
        self.state.update(IdentityRecord3744=object(),PlanMatch="round")
        self.callbacks["QueueSkillTrace3745"] = lambda Row:self.rows.append(Row)
        self.env.update(crypt_actor_field=lambda row,k,v:self.value("record","Field",row=row,key=k,data=v),
            hallway_text=lambda kind,v:self.value("record","Text",kind=kind,value=v),
            plan_eq=lambda *_:"true",identity_common=lambda:(),
            identity_record=lambda flow,row,fields:self.after(flow,self.call("record","Write",Row=row)))
        exec(mw.BODY.replace("@TYPES@",repr(mw.WEB_TYPES)).replace("@ROGUE@",repr(rogue)),self.env)

    def return_value(self,name,a):
        if name == "StartsWith": return a["SourceString"].startswith(a["InPrefix"])
        if name == "GetComponentByClass" and a["self"] is not self.player:
            actor = a["self"]
            return actor.shape if a["ComponentClass"] == actor.component else None
        if name == "Field":
            return f'{a["row"]}|{a["key"]}={a["data"]}'
        if name == "Text":
            return getattr(a["value"],"path",str(a["value"]))
        if name == "Conv_NameToString": return a["InName"]
        if name == "Write":
            self.rows.append(a["Row"])
            return None
        return super().return_value(name,a)


class MonsterWebTests(unittest.TestCase):
    def test_install(self):
        for branch,name in (("3745","room_graph_3744"),("3745-rglike-1","rgl_graph")):
            path = ROOT / "candidates" / branch / "research/lower-floor-3744/Saved/Package3744" / (name+".py")
            source = sw.install(path.read_text(encoding="utf8"))
            graph = mw.install(source)
            compile(graph,name,"exec")
            self.assertEqual(graph,mw.install(sw.install(graph)))
            self.assertEqual(graph.count("SendGameplayEventToActor"),source.count("SendGameplayEventToActor"))
            self.assertEqual(graph.count("GetAllActorsOfClass"),source.count("GetAllActorsOfClass"))
            self.assertEqual(graph.count("K2_SetTimer"),source.count("K2_SetTimer"))

    def test_contact_route_is_not_limited_to_characters(self):
        for rogue in (False, True):
            sim=AreaObservation(rogue)
            area=Obj(path=mw.WEB_TYPES[0], collision=True,component="/Script/Engine.BoxComponent",
                     shape=Obj(profile="Aura",query=True,touch=True))
            sim.tick(Obj(path="/Game/Irrelevant"), area)
            self.assertEqual(len(sim.rows),1)
            self.assertIn("touch=True",sim.rows[0])
            self.assertFalse(sim.sent)

    def test_three_types_and_inactive_collision(self):
        for rogue in (False,True):
            s = AreaObservation(rogue)
            for index,path in enumerate(mw.WEB_TYPES):
                actor = Obj(path=path, shape=Obj(profile="NoCollision",query=False,touch=False),
                            collision=False,component="/Script/Engine."+("Sphere" if index==2 else "Box")+"Component")
                s.player.tags.clear()
                s.run("ObserveMonsterWeb3745",Subject=actor)
                self.assertIn("touch=False",s.rows[-1])
                actor.shape = Obj(profile="Aura",query=True,touch=True)
                actor.collision = True
                s.player.tags.add(mw.TAGS[0])
                if index != 2: s.player.tags.add(mw.TAGS[1])
                for _ in range(3): s.run("ObserveMonsterWeb3745",Subject=actor)
                self.assertIn("move=True",s.rows[-1])
                self.assertIn("giant="+str(index!=2),s.rows[-1])
            s.run("ObserveMonsterWeb3745",Subject=Obj(path=sw.WEB))
            self.assertEqual(len(s.rows),6)
            self.assertEqual(s.sent,[])


if __name__ == "__main__":
    unittest.main()

"""Walk the production Blueprint author's selection and filter branches offline.

This simulates engine inputs. It does not prove in-game spawn or physics.
"""
from pathlib import Path
from types import SimpleNamespace as Obj
import sys
import unittest

UE = Path(__file__).resolve().parents[2] / "framework/ue"
sys.path.insert(0, str(UE))
import room_adapter
from crypt_boss import CRYPT_D
from inferno_population import PACKAGES

GRAPH = (UE / "crypt_boss_graph.py").read_text(encoding="utf8")
PICK, FILTER = GRAPH.split('g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FilterCryptGroup3745")')
PICK = PICK.split('g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ChooseCryptBoss3745")')[1]
PICK = compile(PICK, "ChooseCryptBoss3745", "exec")
FILTER = compile(FILTER, "FilterCryptGroup3745", "exec")


class Room:
    def __init__(self, n=0):
        self.state = dict(PlanDigest="00000"+str(n)+"a"*58, ActivePlanDigest="00000"+str(n)+"a"*58,
            PlanMatch="test", BossKey3745="", BossLowerD3745=CRYPT_D, BossDefeated3745=False,
            BossSubject3745=None, CryptChoice3745=0)
        self.visible = False
        self.level = Obj(path=CRYPT_D+"_LevelInstance_30.Room:PersistentLevel",valid=True)
        self.group = Obj(kind="BP_GameSpawnerGroup_C",outer=self.level,valid=True)
        self.objects = {".BP_GameSpawnerGroup_C_0": self.group}
        self.markers = []
        for i in (0,1,2,7,8,13):
            marker = Obj(index=i,kind="BP_GameSpawner_C",outer=self.level,valid=True,parent=self.group,authority=True)
            self.objects[".BP_GameSpawner_C_"+str(i)] = marker
            self.markers.append(marker)
        self.removed = []

    def run(self):
        def value(owner, name, **kw):
            if name=="GetCharacterAsNumber":
                i=int(kw["Index"])
                return ord(kw["SourceString"][i]) if i<len(kw["SourceString"]) else 0
            if name=="StartsWith": return kw["SourceString"].startswith(kw["InPrefix"])
            if name=="GetLoadedLevel": return self.level
            if name=="IsLevelVisible": return self.visible
            if name=="Len": return len(kw["S"])
            if name=="HasAuthority": return getattr(kw.get("self"),"authority",True)
            if name=="GetAttachParentActor": return getattr(kw["self"],"parent",None)
            if name=="Concat_StrStr": return kw["A"]+kw["B"]
            raise AssertionError(name)

        def math(name, A, B):
            a,b=int(A),int(B)
            return {"Add_IntInt":lambda:a+b,"Percent_IntInt":lambda:a%b,
                    "EqualEqual_IntInt":lambda:a==b,"GreaterEqual_IntInt":lambda:a>=b}[name]()

        def store(active, key, val):
            if active: self.state[key]=val
            return active

        def after(active, node):
            owner,name,kw = node
            if active:
                if name=="ChooseCryptBoss3745": exec(PICK,env)
                else:
                    assert (owner,name)==("Actor","K2_DestroyActor")
                    marker=kw["self"]
                    assert marker.valid
                    self.removed.append(marker.index)
                    marker.valid=False
            return active

        env=dict(branch=lambda active,b:(bool(active and b),bool(active and not b)),
            join=lambda *flows:any(flows), entry=lambda:(True,"then"), after=after, value=value,
            store=store,get=self.state.get, manager_class="manager", crypt_bool=math,
            call=lambda owner,name,**kw:(owner,name,kw),ritual_path=CRYPT_D,
            valid=lambda obj:obj is not None and getattr(obj,"valid",True),
            spawner_class="BP_GameSpawner_C",plan_eq=lambda key,v:self.state[key]==v,
            group_equal=lambda a,b:a==b,equal=lambda a,b:a is b,
            panel_find=lambda level,name:self.objects.get(name),panel_outer=lambda obj:getattr(obj,"outer",None),
            crypt_actor_class=lambda obj:getattr(obj,"kind",None),crypt_class_name=lambda cls:cls,
            hallway_text=lambda k,o:o.path,
            cargo_chest_cast=lambda active,obj,kind:(bool(active and obj.kind==kind),obj))
        exec(FILTER,env)
        return self.state["CryptGroupResult3745"]


class TestCrypt(unittest.TestCase):
    def test_author(self):
        src=room_adapter.generate()
        self.assertEqual(src.count('"HoldGroup3745",Stream=' )+src.count('"HoldGroup3745",\n'),4)
        self.assertEqual(src.count('call(manager_class,"FilterCryptGroup3745"'),1)
        self.assertEqual(src.count('call(manager_class,"FilterInfernoGroups3745"'),1)
        self.assertNotIn(CRYPT_D,PACKAGES)
        self.assertIn('group_visible(retain,held,False)',src)
        self.assertIn('group_visible(finish_group,held,True)',src)
        self.assertNotIn("SpawnMonster",GRAPH)
        self.assertNotIn("SpawnProps",GRAPH)

    def test_three_choices_retries_and_repeated_calls(self):
        for i,kind in enumerate(("GhostKing","SkeletonWarlord","Lich")):
            for _ in range(3):
                room=Room(i)
                self.assertEqual(room.run(),"selected-"+kind)
                self.assertEqual(room.removed,[n for n in range(3) if i!=n])
                room.run()
                self.assertEqual([m.index for m in room.markers if m.valid],[i,7,8,13])

    def test_guards(self):
        for change in (
            lambda r:setattr(r,"visible",True),
            lambda r:setattr(r.level,"path","/Game/Other"),
            lambda r:setattr(r.group,"kind","BP_Other_C"),
            lambda r:setattr(r.markers[2],"outer",object()),
            lambda r:setattr(r.markers[2],"parent",object()),
            lambda r:setattr(r.markers[2],"kind","BP_Lich_Common_C"),
            lambda r:setattr(r.markers[2],"authority",False),
            lambda r:r.objects.pop(".BP_GameSpawner_C_2"),
            lambda r:r.state.update(ActivePlanDigest="different"),
            lambda r:r.state.update(BossLowerD3745=PACKAGES[0]),
        ):
            room=Room()
            change(room)
            room.run()
            self.assertEqual(room.removed,[])

    def test_no_duplicate_after_confirmed_kill_or_surviving_subject(self):
        for dead in [True,False]:
            room=Room()
            room.state.update(BossKey3745="test"+CRYPT_D,BossDefeated3745=dead,
                              BossSubject3745=None if dead else Obj(valid=True))
            self.assertEqual(room.run(),"existing-or-defeated")
            self.assertEqual(room.removed,[0,1,2])
            if not dead: self.assertTrue(room.state["BossSubject3745"].valid)
        other=Room()
        other.state.update(BossKey3745="old"+CRYPT_D,BossDefeated3745=True)
        self.assertEqual(other.run(),"selected-GhostKing")


if __name__=="__main__":
    unittest.main(verbosity=2)

"""Run in a fresh Python process per branch. No UE, game, saves or database."""
import copy
import json
from pathlib import Path
import sys
import unittest


def check(branch):
    here = Path(__file__).resolve().parent
    base = here.parents[3] / "candidates" / branch
    sys.path[:0] = [str(here), str(base / "qa/whirlwind")]
    import whirlwind, skill_trace
    import test_whirlwind as qa
    for module in (whirlwind, skill_trace):
        assert Path(module.__file__).resolve().parent == here
    data = json.loads((base / "qa/skill-catalog/catalog.json").read_text(encoding="utf-8"))
    waiting = {}
    excluded = {}
    prefix = "State.ActorStatus.Buff."
    for row in data["abilities"]:
        name = row["asset"].split("/")[-1][3:]
        anim = [s.split("/")[-1] for s in row["imports"] if "/AM_" in s]
        buffs = [s[len(prefix):] for s in row["tags"] if s.startswith(prefix)]
        if name == "Hide":
            waiting[name] = (anim[0], "Hide")
        elif row["parent"] == "GA_PlayerSkillInstantAndWaitForEnd_C":
            if len(anim) == len(buffs) == 1 and anim[0].endswith("_Base_Instant"):
                waiting[name] = (anim[0], buffs[0])
            else:
                excluded[name] = anim
        elif any(a.endswith("_Base_Instant") for a in anim):
            excluded[name] = anim
    assert len(waiting) == 20, waiting
    print(branch, len(data["abilities"]), "catalog entries,", len(waiting), "cast-only policies")
    print("Other shared instants and special waiters left native:", sorted(excluded))

    class Catalog(unittest.TestCase):
        def test_all_pairs_and_other_buffs(self):
            for name,(montage,buff) in waiting.items():
                for correct in (True,False):
                    with self.subTest(skill=name, correct=correct):
                        f,obj = qa.RogueInstant.state(name,buffs=False)
                        obj.montage = montage
                        before = {buff if correct else "Other", "Unrelated"}
                        f.buffs.update(before)
                        f.tick(montage)
                        self.assertIn("captured",f.notes)
                        obj.montage = None
                        f.tick(blending=True)
                        f.tick()
                        self.assertFalse(f.removed)
                        f.settle()
                        self.assertEqual(f.removed, ["Animating","Activate"] if correct else [])
                        self.assertEqual(f.buffs,before)
                        self.assertTrue(obj.active)
                        self.assertFalse(f.ended)

        def test_other_instants_and_transformations(self):
            for name,animations in excluded.items():
                for montage in animations:
                    with self.subTest(skill=name, anim=montage):
                        f,obj = qa.RogueInstant.state(name)
                        obj.montage = montage
                        f.tick(montage)
                        obj.montage = None
                        f.settle()
                        self.assertNotIn("captured",f.notes)
                        self.assertFalse(f.removed or f.ended)

        def test_synchronous_change_between_removals(self):
            for mutation in ("stack","replace","definition"):
                with self.subTest(change=mutation):
                    f,obj = qa.RogueInstant.state("RecklessAttack")
                    obj.montage = waiting["RecklessAttack"][0]
                    f.tick(obj.montage)
                    obj.montage = None
                    def mutate():
                        handle = f.effects["Activate"][0]
                        if mutation == "stack":
                            handle.count += 1
                        elif mutation == "replace":
                            f.effects["Activate"][0] = copy.copy(handle)
                        else:
                            handle.kind = "Other_C"
                    f.on_remove = mutate
                    f.settle()
                    self.assertEqual(f.removed,["Animating"])
                    self.assertTrue(obj.active)

    suite = unittest.defaultTestLoader.loadTestsFromModule(qa)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Catalog))
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    branch, = sys.argv[1:]
    assert branch in ("3745","3745-rglike-1")
    sys.exit(0 if check(branch) else 1)

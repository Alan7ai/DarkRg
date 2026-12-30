"""Execute the authored Blueprint graph with the existing combat graph fixture."""
from math import dist
from pathlib import Path
import sys
import unittest

from nav_graph import body_source

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ue_combat"))
from test_combat_graph import CombatFixture, Subject


class NavFixture(CombatFixture):
    def __init__(self):
        self.authority = True
        self.building = False
        self.nav_system = object()
        self.projector = lambda point: (True, point)
        self.projections = []
        super().__init__()
        self.state.update(RglRoomReady=True, RglRoomStillLive=True, RglRoomState=6, RglRoomClosing=False,
                          RglRoomReadyLevelA=self.arch.level, RglRoomReadyLevelD=self.level,
                          RglRoomReadyLevelS=self.scene.level, RglRoomPawn=self.pawn, RglCombatToken="s1")
        self.pawn.coords = (100, -200, 98)
        self.pawn.base = self.surface
        self.run("ResetRglNav3745")

    def graph_source(self):
        return body_source()

    def operation(self, node):
        name = node.name
        if name == "SelectVector":
            loc, success = node.args["A"], node.args["bPickA"]
            # Blueprint shares a pure node's results within a single impure
            # consumer. Both projections must be from the same function node.
            assert loc[0] is success[0] and loc[0].name == "K2_ProjectPointToNavigation"
            sample = self.operation(loc[0])
            return {"ReturnValue": sample[loc[1]] if sample[success[1]] else (1000000, 0, 0)}
        args = {key: self.read(value) for key, value in node.args.items()}
        if name == "HasAuthority":
            result = self.authority
        elif name == "Not_PreBool":
            result = not self.truth(args["A"])
        elif name == "K2_GetRootComponent":
            result = getattr(self.pawn, "root", self.pawn)
        elif name == "GetNavigationSystem":
            result = self.nav_system
        elif name == "IsNavigationBeingBuiltOrLocked":
            result = self.building
        elif name == "MakeVector":
            result = (0, 0, args["Z"])
        elif name == "Add_VectorVector":
            result = tuple(a + b for a, b in zip(args["A"], args["B"]))
        elif name == "Vector_Distance":
            result = dist(args["V1"], args["V2"])
        elif name == "LessEqual_DoubleDouble":
            result = args["A"] <= float(args["B"])
        elif name == "K2_ProjectPointToNavigation":
            assert args["QueryExtent"] == "(X=30,Y=30,Z=35)"
            self.projections.append(args["Point"])
            success, point = self.projector(args["Point"])
            return {"ReturnValue": success, "ProjectedLocation": point}
        else:
            return super().operation(node)
        return {"ReturnValue": result}

    def sample(self, seconds):
        self.time = seconds
        self.run("SampleRglNav3745")
        return self.state["RglNavResult3745"]


class NavigationSamplingTests(unittest.TestCase):
    def test_success_projects_current_capsule_foot_once_and_stays_terminal(self):
        room = NavFixture()
        self.assertEqual(room.sample(4), "nav:projected")
        self.assertEqual(room.projections, [(100, -200, 10)])
        self.assertEqual(room.sample(20), "nav:projected")
        self.assertEqual(len(room.projections), 1)
        room.run("ResetRglNav3745")
        room.pawn.coords = (110, -210, 98)
        self.assertEqual(room.sample(21), "nav:projected")
        self.assertEqual(room.projections[-1], (110, -210, 10))

    def test_busy_retries_then_returns_building_without_projection(self):
        room = NavFixture()
        room.building = True
        self.assertEqual(room.sample(4), "")
        self.assertEqual(room.sample(4.1), "")
        self.assertEqual(room.sample(6), "")
        self.assertEqual(room.sample(8), "nav:building")
        self.assertEqual(room.projections, [])
        self.assertEqual(room.state["RglNavAttempts3745"], 3)

    def test_false_and_far_projections_share_the_three_attempt_budget(self):
        room = NavFixture()
        room.projector = lambda foot: (False, foot)
        self.assertEqual(room.sample(4), "")
        self.assertEqual(room.sample(5.9), "")
        room.projector = lambda foot: (True, (foot[0], foot[1], foot[2] + 41))
        self.assertEqual(room.sample(6), "")
        self.assertEqual(room.sample(8), "nav:projection-failed")
        self.assertEqual(room.sample(16), "nav:projection-failed")
        self.assertEqual(len(room.projections), 3)

    def test_stale_room_cannot_consume_attempt_and_foreign_base_is_unavailable(self):
        room = NavFixture()
        room.state["RglCombatToken"] = "stale"
        self.assertEqual(room.sample(4), "")
        self.assertEqual(int(room.state["RglNavAttempts3745"]), 0)
        room.state["RglCombatToken"] = "s1"
        room.pawn.base = Subject("hold", room.persistent)
        self.assertEqual(room.sample(4), "")
        self.assertEqual(room.sample(6), "")
        self.assertEqual(room.sample(8), "nav:unavailable")
        self.assertEqual(room.projections, [])

    def test_recovered_ground_and_recast_can_finish_before_the_limit(self):
        room = NavFixture()
        room.pawn.base = None
        self.assertEqual(room.sample(4), "")
        room.pawn.base = room.surface
        room.building = True
        self.assertEqual(room.sample(6), "")
        room.building = False
        self.assertEqual(room.sample(8), "nav:projected")
        self.assertEqual(len(room.projections), 1)


if __name__ == "__main__":
    unittest.main()

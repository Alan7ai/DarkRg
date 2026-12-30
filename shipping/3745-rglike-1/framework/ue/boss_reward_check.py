"""Exercise the compiled manager against disposable engine GAS hosts."""
import unreal as u

from dev_gas_fixture import create_fixture
from range_check import set_field


def verify_boss_rewards(probe, actors, read, literals):
    life = read("CheckBossLife3745")
    poll = read("PollBossReward3745")
    assert life and poll and read("ScanBossDoors3745") and read("GrantBossReward3745")
    selectors = set(literals(read("FindBossSubject3745"), "B"))
    for name in ("SpectralKnight", "Banshee", "GhostKing", "SkeletonWarlord", "Lich", "DemonOverseer"):
        for grade in ("Common", "Elite"):
            assert "BP_"+name+"_"+grade+"_C" in selectors, (name, grade)
    door_classes = {v for v in literals(read("ScanBossDoors3745"), "B") if v.startswith("BP_")}
    assert door_classes == {"BP_BossRewardDoor_C", "BP_BossReward_DoubleStoneDoor_C",
                            "BP_BossReward_DoubleWoodenDoorArched_C"}, door_classes

    gas = u.get_default_object(u.load_class(None, "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"))
    library = u.get_default_object(u.load_class(None, "/Script/GameplayTags.BlueprintGameplayTagLibrary"))
    hosts = []

    def spawn():
        actor, asc = create_fixture(actors)
        hosts.append(actor)
        return actor, asc

    def tag(name):
        t = u.GameplayTag()
        t.import_text('(TagName="'+name+'")')
        return t

    def add(actor, name):
        tags = library.call_method("MakeGameplayTagContainerFromTag", (tag(name),))
        assert gas.call_method("AddLooseGameplayTags", (actor, tags, False))

    def defeated():
        return manager.get_editor_property("BossDefeated3745")

    def check(actor):
        manager.call_method("CheckBossLife3745", (actor,))

    def grant(actor):
        manager.call_method("GrantBossReward3745", (actor,))

    # Use a separate manager so that state from the test never reaches the
    # normal round-plan, travel or developer tools tests in the same commandlet.
    manager = actors.spawn_actor_from_class(probe.get_class(), u.Vector(), transient=True)
    assert manager
    try:
        primary, _ = spawn()
        corpse, _ = spawn()
        gate, gate_asc = spawn()
        clean, clean_asc = spawn()
        killed = tag("State.Special.BossKilled")
        locked = tag("State.Interactable.Locked")
        add(gate, "State.Interactable.Locked")
        add(corpse, "Type.Monster.Class.Boss")
        add(corpse, "Mode.Death")
        check(corpse)
        check(primary)
        assert not defeated() and not manager.get_editor_property("BossSubject3745")
        add(primary, "Type.Monster.Class.Boss")
        check(primary)
        assert manager.get_editor_property("BossSubject3745") == primary
        check(corpse)
        grant(gate)
        assert not defeated() and gate_asc.get_gameplay_tag_count(killed) == 0
        add(primary, "Mode.Death")
        set_field(manager, "EndingRound3744", True)
        check(primary)
        assert not defeated()
        set_field(manager, "EndingRound3744", False)
        check(primary)
        assert defeated() and not manager.get_editor_property("BossSubject3745")
        grant(clean)
        assert clean_asc.get_gameplay_tag_count(killed) == 0
        grant(gate)
        grant(gate)
        assert gate_asc.get_gameplay_tag_count(killed) == 1
        assert gate_asc.get_gameplay_tag_count(locked) == 1
        add(clean, "State.Interactable.Locked")
        add(clean, "State.Special.BossKilled")
        grant(clean)
        assert clean_asc.get_gameplay_tag_count(killed) == 1
        u.log("3745 boss identity, death transition, shutdown guard and idempotent locked interaction verified")
    finally:
        actors.destroy_actor(manager)
        for actor in reversed(hosts):
            actors.destroy_actor(actor)

"""Standalone editor check with the engine's active effect container.
Generated classes here stay in the transient editor process and are never saved.
"""
import sys
from pathlib import Path

import unreal as u

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "framework/ue"))
from dev_gas_fixture import create_fixture

gas = u.get_default_object(u.load_class(None,"/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"))
system = u.get_default_object(u.load_class(None,"/Script/Engine.KismetSystemLibrary"))
lib = u.BlueprintEditorLibrary
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
manager = u.EditorAssetLibrary.load_blueprint_class("/Game/DNDLocal/LowerFloor/BP_DNDTransit3723")
assert manager and actors


def action(name):
    return "State.Character.Act.Skill."+name


def tag(text):
    t = u.GameplayTag()
    t.import_text('(TagName="'+text+'")')
    assert text in t.export_text(), t.export_text()
    return t


def set_prop(probe, key, value):
    kind = {bool:"Bool",str:"String",float:"Double"}.get(type(value),"Object")
    system.call_method("Set"+kind+"PropertyByName",(probe,key,value))
    assert probe.get_editor_property(key) == value,key


def verify():
    sandbox = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
    assert (ROOT/"research/lower-floor-3744").resolve() in sandbox.parents
    identity = ("0f"*16,"2","a6"*32)
    slot = "DNDFirstFloorSkill3745_"+identity[0]
    assert not (sandbox/"SaveGames"/(slot+".sav")).exists()
    assert not u.GameplayStatics.does_save_game_exist(slot,0)
    path = "/Game/DNDLocal/PrivateTest/GE_Inf_TagOnly"
    assert not u.EditorAssetLibrary.does_asset_exist(path)
    bp = lib.create_blueprint_asset_with_parent(path,u.GameplayEffect)
    assert bp and lib.compile_blueprint(bp)
    fx_class = lib.generated_class(bp)
    defaults = u.get_default_object(fx_class)
    defaults.set_editor_property("duration_policy",u.GameplayEffectDurationType.INFINITE)
    player,asc=create_fixture(actors)
    other,foreign=create_fixture(actors)
    probe=actors.spawn_actor_from_class(manager,u.Vector(),transient=True)
    assert probe

    def apply(token, pawn=player, component=asc):
        spec=gas.call_method("MakeSpecHandleByClass",(fx_class,pawn,pawn,1.0))
        spec=gas.call_method("AddGrantedTag",(spec,tag(token)))
        handle=component.call_method("BP_ApplyGameplayEffectSpecToSelf",(spec,))
        assert component.get_gameplay_tag_count(tag(token))>0,token
        return handle

    try:
        set_prop(probe,"SkillActionASC3745",asc)
        set_prop(probe,"RoundPawn3744",player)
        set_prop(probe,"RogueActionStart3745",float(u.GameplayStatics.get_time_seconds(player)))
        cast = {part:apply(action(part)) for part in ("Activate","Animating")}
        apply(action("Activate"),other,foreign)
        buffs = [apply("State.ActorStatus.Buff."+part) for part in ("Hide","Rupture")]
        for part,handle in cast.items():
            query = probe.get_editor_property("Rogue"+part+"Query3745")
            assert action(part) in query.export_text(), query.export_text()
            result = asc.call_method("GetActiveEffects",(query,))
            assert len(result)==1 and gas.call_method("EqualEqual_ActiveGameplayEffectHandle",(result[0],handle)), (part,query.export_text())
        probe.call_method("BindRogueActions3745",())
        assert probe.get_editor_property("RogueActionBound3745"),list(probe.get_editor_property("SkillActionPending3745"))
        for part,handle in cast.items():
            saved = probe.get_editor_property("Rogue"+part+"3745")
            assert gas.call_method("EqualEqual_ActiveGameplayEffectHandle",(saved,handle))
            assert asc.call_method("RemoveActiveGameplayEffect",(saved,1))
        assert all(asc.get_gameplay_tag_count(tag(action(part)))==0 for part in cast)
        assert all(asc.get_gameplay_tag_count(tag("State.ActorStatus.Buff."+part))==1 for part in ("Hide","Rupture"))
        assert foreign.get_gameplay_tag_count(tag(action("Activate")))==1
        probe.call_method("ResetSkillAction3745",())
        assert not probe.get_editor_property("SkillActionASC3745")
        set_prop(probe,"SkillActionASC3745",asc)
        set_prop(probe,"RogueActionStart3745",float(u.GameplayStatics.get_time_seconds(player)))
        apply(action("Activate"))
        apply(action("Activate"))
        assert asc.get_gameplay_tag_count(tag(action("Activate")))==2
        probe.call_method("BindRogueActions3745",())
        assert not probe.get_editor_property("RogueActionBound3745")
        assert list(probe.get_editor_property("SkillActionPending3745"))[-1].startswith("SkillAction3745=cast-ambiguous ")
        u.log("3745 verified compiled query identity, two exact bound effects, both retained buffs, foreign owner and duplicate rejection")
        # Drive the actual asynchronous delegate via the engine. The health
        # and round-end flags below simulate the preceding lethal callback.
        for key,value in zip(("PlanMatch","PlanGeneration","PlanDigest"),identity):
            set_prop(probe,key,value)
        set_prop(probe,"PlanReady",True)
        probe.call_method("AttachSkillEffects3745",())
        task=probe.get_editor_property("SkillTraceEffects3745")
        assert task
        probe.call_method("AttachSkillEffects3745",())
        assert probe.get_editor_property("SkillTraceEffects3745")==task
        apply("State.ActorStatus.Buff.Hide",other,foreign)
        for part in ("Rupture","Hide"):
            apply("State.ActorStatus.Buff."+part)
        trace=probe.get_editor_property("SkillTraceRecord3745")
        assert trace and len(trace.get_editor_property("Events"))==6,trace
        set_prop(probe,"SkillTraceHitAt3745",float(u.GameplayStatics.get_time_seconds(player)))
        set_prop(probe,"SkillTraceHitSeen3745",True)
        set_prop(probe,"EndingRound3744",True)
        apply(action("Activate"))
        # No timer tick or explicit flush. The fatal event must be available
        # to the controller immediately, even before EndPlay.
        assert u.GameplayStatics.does_save_game_exist(slot,0)
        saved=list(u.GameplayStatics.load_game_from_slot(slot,0).get_editor_property("Events"))
        u.log("3745 fixture rows "+repr(saved))
        assert saved[:4]==["DNDSKILL3745.1",*identity] and len(saved)==7,saved
        for part,row in zip(("Rupture","Hide"),saved[4:6]):
            assert row.startswith("SkillAction3745=granted | time=") and row.endswith(" | object="+part),row
        assert saved[6].startswith("SkillHealth3745=coincident | time=") and "GE_Inf_TagOnly" in saved[6],saved
        assert " | instigator=" in saved[6] and " | causer=" in saved[6]
        assert player.get_name() in saved[6],saved
        for _ in range(5):
            apply(action("Activate"))
        assert len(trace.get_editor_property("Events"))==10
        probe.call_method("StopSkillEffects3745",())
        assert not probe.get_editor_property("SkillTraceEffects3745")
        apply("State.ActorStatus.Buff.Rupture")
        assert len(trace.get_editor_property("Events"))==10
        u.log("3745 verified real effect subscription, two buff grants, same-frame source, immediate fatal flush, cap and unsubscribe")
    finally:
        for actor in (probe,other,player): actors.destroy_actor(actor)
        if u.GameplayStatics.does_save_game_exist(slot,0):
            assert u.GameplayStatics.delete_game_in_slot(slot,0),slot


if __name__ == "__main__":
    verify()

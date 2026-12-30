"""Run in the isolated commandlet only, using its own navigation fixture."""
import unreal as u
from crypt_boss import CRYPT_D


def verify_crypt_boss(probe, actors, read, literals):
    hold=read("HoldGroup3745")
    check=read("CheckGroup3745")
    selection=read("FilterCryptGroup3745")
    assert read("PollGroups3745") and read("ChooseCryptBoss3745")
    assert CRYPT_D in literals(hold,"B")
    assert [s.lower() for s in literals(hold,"bInShouldBeVisible")]==["false"]
    assert [s.lower() for s in literals(check,"bInShouldBeVisible")]==["true"]
    assert "TraceTypeQuery1" in literals(check,"TraceChannel")
    targets={s for s in literals(selection,"B") if s.startswith(".BP_")}
    assert targets=={".BP_GameSpawnerGroup_C_0",*(".BP_GameSpawner_C_"+str(i) for i in range(3))},targets
    assert {"selected-GhostKing","selected-SkeletonWarlord","selected-Lich","existing-or-defeated"} <= set(
        literals(selection,"CryptGroupResult3745"))
    system=u.get_default_object(u.load_class(None,"/Script/Engine.KismetSystemLibrary"))
    original=probe.get_editor_property("PlanDigest")
    try:
        results=[]
        for digit in "012012":
            digest="00000"+digit+"f"*58
            system.call_method("SetStringPropertyByName",(probe,"PlanDigest",digest))
            probe.call_method("ChooseCryptBoss3745",())
            results.append(probe.get_editor_property("CryptChoice3745"))
        assert results==[0,1,2]*2,results
    finally:
        system.call_method("SetStringPropertyByName",(probe,"PlanDigest",original))

    # Load a world as data only. No AddToWorld, play, visibility request or
    # live actor scan. Exercise the same path conversion as panel_find.
    fixture="/Game/DNDLocal/LowerFloor/L_CryptHallwayNav3742.L_CryptHallwayNav3742"
    world=u.load_object(None,fixture)
    assert world and world!=probe.get_world()
    level=u.find_object(None,fixture+":PersistentLevel")
    assert level
    obj=next((a for name in ("NavLinkProxy_0","NavLinkProxy","WorldSettings","WorldSettings_0")
              if (a:=u.find_object(level,name))),None)
    assert obj and obj.get_outer()==level
    path=system.call_method("GetPathName",(level,))+"."+obj.get_name()
    soft_path=system.call_method("MakeSoftObjectPath",(path,))
    ref=system.call_method("Conv_SoftObjPathToSoftObjRef",(soft_path,))
    resolved=system.call_method("Conv_SoftObjectReferenceToObject",(ref,))
    assert resolved==obj and resolved.get_outer()==level
    u.log("3745 Crypt verified hidden ULevel subobject resolution "+path+" and seeded choices "+str(results))

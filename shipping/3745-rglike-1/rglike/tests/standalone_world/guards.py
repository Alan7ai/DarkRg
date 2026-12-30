"""Exercise both cooked graph inputs in a blank editor world with engine cubes.

The generated classes below are transient QA stand-ins. The only custom
socket is added to a test copy of the engine cube. No game is launched.
"""
from pathlib import Path
import json
import sys
import unreal as u

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from make_maps import check_project, WORK
from local_context import NeutralWorld, QA
from architecture import fixture

ROOT='/Game/DNDLocal/LowerFloor/'
GUARDS='/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/'


def neutral_class(name,parent):
    content=check_project()
    target=GUARDS+name
    file=content/(target[6:]+'.uasset')
    assert file.resolve()==file and not file.exists() and not u.EditorAssetLibrary.does_asset_exist(target)
    lib=u.BlueprintEditorLibrary
    bp=lib.create_blueprint_asset_with_parent(target,parent)
    assert bp and lib.compile_blueprint(bp)
    return lib.generated_class(bp)


def specimens(scene):
    content=check_project()
    cube=fixture(content,'/Game/RglQA/SK_NeutralShield.SK_NeutralShield','/Engine/EngineMeshes/SkeletalCube',u.SkeletalMesh)
    body_asset=fixture(content,'/Game/RglQA/SK_NeutralBody.SK_NeutralBody','/Engine/EngineMeshes/SkeletalCube',u.SkeletalMesh)
    guard_type=neutral_class('BP_QAStationaryGuard',u.Character)
    shield_type=neutral_class('BP_SkeletonGuardmanShield',u.SkeletalMeshActor)
    def spawn(kind):
        a=scene.actors.spawn_actor_from_class(kind,u.Vector(0,0,700+800*len(scene.spawned)),transient=True)
        assert a and a.has_authority()
        scene.spawned.append(a)
        return a
    def guard(before_movement=False,actor=None):
        a=actor if actor is not None else spawn(guard_type)
        movement=a.get_editor_property('character_movement')
        if not before_movement:
            movement.set_editor_property('run_physics_with_no_controller', True)
            movement.set_updated_component(a.get_editor_property('capsule_component'))
            assert movement.get_character_owner()==a
        mesh=a.get_editor_property('mesh')
        mesh.set_skinned_asset_and_update(body_asset,True)
        if not mesh.does_socket_exist('shield_l'):
            socket=u.new_object(u.SkeletalMeshSocket,outer=body_asset)
            scene.system.call_method('SetNamePropertyByName',(socket,'SocketName',u.Name('shield_l')))
            scene.system.call_method('SetNamePropertyByName',(socket,'BoneName',mesh.get_bone_name(0)))
            assert str(socket.get_editor_property('socket_name'))=='shield_l'
            body_asset.add_socket(socket,False)
            mesh.set_skinned_asset_and_update(body_asset,True)
        assert mesh.does_socket_exist('shield_l')
        a.set_actor_hidden_in_game(False)
        mesh.set_visibility(True,False)
        mesh.set_hidden_in_game(False,False)
        return a,mesh
    def shield(owner,attach_to=None,socket='shield_l',actor=None):
        a=actor if actor is not None else spawn(shield_type)
        mesh=a.get_component_by_class(u.SkeletalMeshComponent)
        mesh.set_mobility(u.ComponentMobility.MOVABLE)
        mesh.set_skinned_asset_and_update(cube,True)
        mesh.set_simulate_physics(False)
        a.set_owner(owner)
        if attach_to is not None:
            rule=u.AttachmentRule.SNAP_TO_TARGET
            a.attach_to_component(attach_to,socket,rule,rule,rule,False)
            assert a.get_attach_parent_actor()==attach_to.get_owner()
        a.set_actor_hidden_in_game(True)
        return a,mesh
    def visible(item,mesh):
        return (not item.get_editor_property('hidden') and mesh.is_visible()
                and not mesh.get_editor_property('hidden_in_game'))
    def mounts(who):
        return [x for x in who.get_attached_actors() if str(x.get_attach_parent_socket_name())=='shield_l']
    return spawn, guard, shield, visible, mounts


def main():
    check_project()
    scene=NeutralWorld(QA)
    report={'client':False,'mesh':'engine cubes','cases':{},'success':False}
    try:
        spawn, guard, shield, visible, mounts = specimens(scene)

        for label,cls in (('ordinary','BP_DNDTransit3723'),('rgl','BP_DNDRglRun3745')):
            manager=spawn(u.EditorAssetLibrary.load_blueprint_class(ROOT+cls))
            cases=report['cases'][label]=[]
            def setv(field,val):
                typ={str:'String',bool:'Bool',int:'Int'}[type(val)]
                scene.system.call_method('Set'+typ+'PropertyByName',(manager,field,val))
                assert manager.get_editor_property(field)==val,field
            setv('PlanReady',True)
            setv('PlanMatch', 'a'*32)
            setv('Phase',0)
            if label=='rgl':
                setv('RglActive3745',True)
            def register(who):
                entry='QueueSpawnGuardShield3745' if label=='ordinary' else 'RglRegisterGuardShield3745'
                manager.call_method(entry,(who,))
            def check(who):
                manager.call_method('CheckSpawnGuardShield3745',(who,))
                return manager.get_editor_property('SpawnGuardShieldReady3745')
            one,bone=guard(before_movement=True)
            item,mesh=shield(one,bone)
            assert one.get_velocity().length()<.1 and not one.get_current_montage()
            register(one)
            if not visible(item,mesh) or mounts(one)!=[item]:
                def inspect():
                    return {field:str(manager.get_editor_property(field)) for field in (
                        'PlanReady','PlanMatch','IdentityMatch3744','IdentityRecord3744','EndingRound3744',
                        'SpawnGuardShieldReady3745','SpawnGuardShieldCount3745','SpawnGuardShieldItem3745',
                        'GearDisplaySeen3744','GearSeen3744')}
                evidence=dict(label=label,registration=inspect(), body=one.get_class().get_path_name(),
                    item=item.get_class().get_path_name(), authority=item.has_authority(), owner=item.get_owner()==one,
                    socket=str(item.get_attach_parent_socket_name()),attached=mounts(one)==[item],
                    path=mesh.get_attach_parent()==bone, hidden=item.get_editor_property('hidden'),
                    mesh_hidden=mesh.get_editor_property('hidden_in_game'),body_visible=bone.is_visible(),
                    mesh_visible=mesh.is_visible(),body_hidden=one.get_editor_property('hidden'),
                    mesh_loaded=mesh.get_skeletal_mesh_asset()==cube, retries=check(one), after=inspect())
                report['firstIssue']=evidence
                raise AssertionError(evidence)
            cases.append('idle-actor-hidden-before-movement')
            assert check(one) and mounts(one)==[item] and item.get_owner()==one
            cases.append('already-visible-unchanged')
            for method in ('set_hidden_in_game','set_visibility'):
                getattr(mesh,method)(method=='set_hidden_in_game',False)
                assert not visible(item,mesh)
                assert check(one) and visible(item,mesh)
                cases.append(method)
            two,bone2=guard()
            wrong,bad=shield(one,bone2)
            assert not check(two) and not visible(wrong,bad) and wrong.get_owner()==one
            cases.append('wrong-owner')
            asleep,bone3=guard()
            hidden,hidden_mesh=shield(asleep,bone3)
            asleep.set_actor_hidden_in_game(True)
            assert not check(asleep) and not visible(hidden,hidden_mesh)
            cases.append('dormant')
            asleep.set_actor_hidden_in_game(False)
            assert check(asleep) and visible(hidden,hidden_mesh)
            cases.append('awake')
            three,_=guard(before_movement=True)
            detached,loose=shield(three)
            register(three)
            assert mounts(three)==[detached] and detached.get_owner()==three
            assert visible(detached,loose) and check(three)
            cases.append('detached-reattached-and-revealed')
            four,bone4=guard()
            register(four)
            assert not mounts(four)
            field='SpawnGuardPending3745' if label=='ordinary' else 'RglShieldPending3745'
            assert four in manager.get_editor_property(field)
            later,later_mesh=shield(four,bone4)
            if label=='ordinary':
                manager.call_method('PollSpawnGuardShields3745')
                assert four not in manager.get_editor_property(field)
            else:
                # The blank editor world has no game tick. Register the pawn
                # in this cell and age its due time, then exercise the real
                # retry and its stop condition rather than the inner check.
                read=manager.get_editor_property
                scene.system.call_method('SetVectorPropertyByName',(manager,'RglCombatOrigin',four.get_actor_location()))
                read('RglCombatOwned').append(four)
                assert four in read('RglCombatOwned')
                slot=list(read(field)).index(four)
                manager.call_method('RglRetrySpawnGuardShields3745')
                assert read('RglShieldAttempts3745')[slot]==0 and not visible(later,later_mesh)
                read('RglShieldRetryAt3745')[slot]=-1.0
                assert read('RglShieldRetryAt3745')[slot]<0
                manager.call_method('RglRetrySpawnGuardShields3745')
                assert read('RglShieldAttempts3745')[slot]==4
            assert visible(later,later_mesh) and mounts(four)==[later]
            cases.append('late-equipment')
            from encounters import add_asc, tag
            dead,bone6=guard()
            add_asc(dead)
            tag(dead)
            dropped,fallen=shield(dead,bone6)
            assert not check(dead) and not visible(dropped,fallen)
            cases.append('dead-tag')
            stranger=spawn(u.Character)
            if label=='rgl':
                register(stranger)
                assert stranger not in manager.get_editor_property(field)
            assert not check(stranger)
            cases.append('unrelated-pawn')
            five,_=guard()
            a,_=shield(five)
            b,_=shield(five)
            assert not check(five) and not mounts(five)
            assert not a.get_attach_parent_actor() and not b.get_attach_parent_actor()
            cases.append('ambiguous-owner-no-attachment')
            setv('EndingRound3744',True)
            item.set_actor_hidden_in_game(True)
            assert not check(one) and not visible(item,mesh)
            cases.append('round-ended')
        report['success']=True
    finally:
        scene.close()
        (WORK/'qa-guards.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    main()

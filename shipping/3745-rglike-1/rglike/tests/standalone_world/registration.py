"""Test both guard equipment registration paths with neutral actors.

The ordinary side enters the compiled OnPawnControllerChanged handler.
The Roguelike side starts at the combat poll for a real streaming level.
No shield check or queue function is called directly.
"""
import json
from pathlib import Path
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from guards import specimens, ROOT
from make_maps import WORK, check_project
from encounters import EncounterTest, add_asc

OUT = WORK / 'qa-registration.json'


class Registration(EncounterTest):
    def run(self):
        self.setup()
        add_asc(self.pawn)
        self.retired, self.seq, self.spawned = set(), 0, []
        spawn, guard, shield, visible, mounts = specimens(self.scene)
        ordinary = spawn(u.EditorAssetLibrary.load_blueprint_class(ROOT + 'BP_DNDTransit3723'))
        host_path = '/Game/DNDLocal/Performance/BP_DNDIdleSleep'
        host = spawn(u.EditorAssetLibrary.load_blueprint_class(host_path))
        self.scene.assign(host, 'RangeTransit3744', ordinary)
        assert host.get_editor_property('RangeTransit3744') == ordinary
        for typ, field, val in [('String', 'PlanMatch', 'c'*32), ('Bool', 'PlanReady', True), ('Int', 'Phase', 0)]:
            self.scene.system.call_method('Set' + typ + 'PropertyByName', (ordinary, field, val))
            assert ordinary.get_editor_property(field) == val
        bp = u.load_asset(host_path)
        events = [str(x.name) for x in u.BlueprintEditorLibrary.list_events(bp)]
        handler, = [n for n in events if n.startswith('CandidatePossessionSignature')]
        self.report['entry'] = handler
        # Pawn::PossessedBy broadcasts after assigning its Controller but
        # before the controller finishes updating the Pawn backlink.
        for attached in (True, False):
            actor, bone = guard(before_movement=True)
            controller = self.scene.spawn(u.AIController, 22000 + 800*int(attached))
            self.scene.assign(actor, 'Controller', controller)
            assert actor.get_controller() == controller
            item, comp = shield(actor, bone if attached else None)
            assert not visible(item, comp)
            try:
                host.call_method(handler, (actor,controller))
            finally:
                self.scene.assign(actor, 'Controller', None)
            assert controller in host.get_editor_property('Controllers')
            assert mounts(actor) == [item] and visible(item, comp)
            assert ordinary.get_editor_property('SpawnGuardShieldReady3745')
            assert not ordinary.get_editor_property('SpawnGuardPending3745')
            self.report['ordinary'].append('hidden-attached' if attached else 'detached')
        assert host.get_editor_property('PossessionNotifications') == 2
        stage = self.fixture['deck']['stages'][0]
        self.load(stage, hidden_d=True)
        self.current = {'samples': []}
        center = self.combat('Origin')
        guard_type, shield_type = actor.get_class(), item.get_class()
        def xyz(v):
            return [v.x,v.y,v.z]
        def live_actor(kind, offset, owner):
            transform = u.Transform(location=center + offset)
            scale = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
            who = self.scene.game.call_method('BeginDeferredActorSpawnFromClass', (
                self.world, kind, transform, u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN,
                owner, scale))
            assert who
            self.scene.spawned.append(who)
            self.scene.game.call_method('FinishSpawningActor', (who, transform, scale))
            assert who.get_level() == self.pc.get_level()
            assert who in u.GameplayStatics.get_all_actors_of_class(self.world,kind)
            return who
        def live_guard(offset):
            return guard(before_movement=True, actor=live_actor(guard_type, offset, self.pc))
        def live_shield(who, bone):
            offset = who.get_actor_location() - center + u.Vector(40,0,0)
            return shield(who, bone, actor=live_actor(shield_type, offset, who))
        # Put one character outside the room and one directly inside. The
        # first poll must only repair equipment on the newly registered guard.
        other, parent = live_guard(u.Vector(3400,0,125))
        foreign, hidden = live_shield(other, parent)
        assert other.set_actor_location(center + u.Vector(3400,0,125), False, True)
        assert (other.get_actor_location()-center).x>3200
        for i, attached in enumerate((True, False)):
            actor, bone = live_guard(u.Vector(-480,350*i,150))
            assert actor.set_actor_location(center + u.Vector(-480,350*i,150),False,True)
            add_asc(actor)
            item, comp = live_shield(actor, bone if attached else None)
            assert not visible(item, comp)
            self.call('PollRGLCombat')
            members = list(self.combat('Owned'))
            self.report['candidates'] = dict(inside=actor.get_name(), outside=other.get_name(),
                player=self.pc.get_level().get_path_name(), exact=actor.get_level().get_path_name(),
                baseline=[a.get_name() for a in self.combat('Baseline') if a],
                scan=[a.get_name() for a in u.GameplayStatics.get_all_actors_of_class(self.world,u.Character)],
                role=actor.has_authority(), active=self.combat('Active'), mode=self.combat('BossStage'),
                originLevel=self.combat('PersistentLevel').get_path_name(), alive=self.combat('Observed'),
                current=self.room('Token')==self.combat('Token'), seen=self.combat('ReadySeen'),
                origin=xyz(center), roomOrigin=xyz(self.combat('Origin')), outsideAt=xyz(other.get_actor_location()),
                insideAt=xyz(actor.get_actor_location()), members=[a.get_name() for a in members if a],
                persistent=[a.get_name() for a in self.combat('Persistent') if a])
            assert actor in members and other not in members, self.report['candidates']
            assert not visible(foreign, hidden)
            if mounts(actor) != [item] or not visible(item, comp):
                self.report['diagnostics'] = dict(
                    state={k:str(self.get(k)) for k in ('SpawnGuardShieldReady3745','SpawnGuardShieldCount3745',
                        'RglShieldPending3745','GearShieldClass3744','GearShieldCount3744','GearAttempted3744',
                        'Phase','PlanReady','EndingRound3744','GearHasShield3744','IdentityMatch3744')},
                    owner=item.get_owner()==actor, hidden=item.get_editor_property('hidden'),
                    body=bone.is_visible(),socket=str(item.get_attach_parent_socket_name()),
                    itemLevel=item.get_level().get_path_name(),
                    scan=[a.get_name() for a in u.GameplayStatics.get_all_actors_of_class(self.world,item.get_class())],
                    shield=item.get_name(),mounted=mounts(actor)==[item], meshVisible=comp.is_visible())
            assert mounts(actor) == [item] and visible(item, comp)
            assert actor not in self.get('RglShieldPending3745')
            self.report['rgl'].append('hidden-attached' if attached else 'detached')
        other.set_actor_location(center + u.Vector(500,500,125),False,True)
        self.call('PollRGLCombat')
        assert other in list(self.combat('Owned')) and visible(foreign, hidden)
        self.report['rgl'].append('only-after-entering-cell')
        self.retire(stage)
        assert not self.get('RglShieldPending3745')
        self.report['cleaned'] = True


if __name__ == '__main__':
    check_project()
    report = dict(client=False, originalMeshes=False, ordinary=[], rgl=[], success=False)
    runner = Registration(report)
    try:
        runner.run()
        report['success'] = True
    except Exception:
        report['failure'] = traceback.format_exc()
        raise
    finally:
        try:
            runner.close()
        finally:
            OUT.write_text(json.dumps(report, indent=2), encoding='utf8')

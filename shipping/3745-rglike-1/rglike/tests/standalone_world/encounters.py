"""Real compiled roster, stream, threshold, boss and retirement graph checks.
All specimens are blank editor UCharacters. No monsters, abilities or visuals
are taken from the game. The test supplies tag changes and ages graph timers.
"""
from pathlib import Path
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from transfer import RoomTest, describe, WORK
from make_maps import FLAT, PROXIES, NORMAL, SUMMON, RGL_CRYPT_BOSS_PATH, BOSS_ROOMS, CRYPT_BOSSES

OUT = WORK / 'qa-encounters.json'
DEATH = 'Mode.Death'
BOSS = 'Type.Monster.Class.Boss'
GRADES = ('Common', 'Elite', 'Nightmare')
GAS = u.get_default_object(u.load_class(None, '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'))


def add_asc(actor):
    comp = actor.call_method('AddComponentByClass', (u.AbilitySystemComponent.static_class(), False, u.Transform(), False))
    assert comp and comp.get_owner() == actor
    comp.init_stats(u.AbilitySystemTestAttributeSet, None)
    assert GAS.call_method('GetAbilitySystemComponent', (actor,)) == comp
    return comp


def tag(actor, name=DEATH, active=True):
    tags = u.GameplayTagContainer()
    tags.import_text('(GameplayTags=((TagName="' + name + '")))')
    assert name in tags.export_text(), tags.export_text()
    action = 'AddLooseGameplayTags' if active else 'RemoveLooseGameplayTags'
    assert GAS.call_method(action, (actor, tags, False)), (action, name)


class EncounterTest(RoomTest):
    def combat(self, name):
        return self.get('RglCombat' + name)

    def age(self, name, seconds):
        # No gameplay time elapses in a commandlet. Set only elapsed times.
        assert name in ('ReadyAt', 'LastChange', 'FaultSince')
        value = u.GameplayStatics.get_time_seconds(self.manager) - seconds
        self.scene.system.call_method('SetDoublePropertyByName', (self.manager, 'RglCombat' + name, value))
        assert abs(self.combat(name) - value) < .001

    def specimen(self, name=NORMAL, *, activate=True, point=None):
        klass = u.EditorAssetLibrary.load_blueprint_class(PROXIES + name)
        assert klass, name
        if point is None:
            idx = self.seq
            self.seq += 1
            center = self.combat('Origin')
            point = u.Vector(center.x-1060+(idx%6)*290, center.y-1050+(idx//6)*265, self.height+3)
        xf = u.Transform(location=point)
        scale = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
        # Explicitly attach all test spawns to a permanent level. The
        # manager must still recognise the native room bounds and owner.
        actor = self.scene.game.call_method('BeginDeferredActorSpawnFromClass', (self.world, klass, xf,
                    u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, self.pc, scale))
        assert actor and u.SystemLibrary.is_valid(actor)
        self.scene.spawned.append(actor)
        self.spawned.append(actor)
        self.scene.game.call_method('FinishSpawningActor', (actor, xf, scale))
        assert actor.get_level() == self.pc.get_level()
        if activate:
            add_asc(actor)
        return actor

    def sample(self, reason, *, age=True):
        if age:
            self.age('ReadyAt', 4)
            self.age('LastChange', 3)
        self.call('PollRGLCombat')
        row = {s: self.combat(s) for s in ('Observed','Dead','Required','Pending','Unresolved','Sealed',
                 'Cleared','BossBound','BossDead','BossAmbiguous','Late','Fault','FaultCandidate')}
        row['reason'] = reason
        self.current['samples'].append(row)
        assert not row['Fault'], row
        return row

    def seal(self, stage):
        self.call('SealRGLCombat', 'stale')
        assert not self.combat('Sealed')
        self.call('SealRGLCombat', stage['nonce'])
        assert self.combat('Sealed')
        previous = [self.combat(k) for k in ('Dead','Required','Observed')]
        if not self.combat('BossStage'):
            self.specimen()
            row = self.sample('late-after-sealing')
            assert row['Late'] == 1 and row['Cleared'] and row['Sealed'], row
        assert previous == [self.combat(k) for k in ('Dead','Required','Observed')]

    def normal(self, stage):
        number = (10, 7, 3, 1, 8, 11, 15, 5, 2, 4, 6, 9, 12, 13, 14)[stage['index'] - 1]
        goal = (number * 7 + 9)//10
        ordinary = [self.specimen() for _ in range(number-1)]
        delay = self.specimen(activate=False)
        ordinary.append(delay)
        self.specimen(SUMMON)
        corpse = self.specimen()
        tag(corpse)
        row = self.sample('pre-initialization', age=False)
        assert row['Observed'] == number and row['Pending'] == 1 and row['Required'] == goal, row
        assert not row['Cleared'] and row['Dead'] == 0
        add_asc(delay)
        row = self.sample('registered')
        assert row['Observed'] == number and row['Pending'] == 0 and not row['Cleared'], row
        for actor in ordinary[:goal-1]:
            tag(actor)
        row = self.sample('one-short')
        assert row['Dead'] == goal-1 and not row['Cleared'], row
        tag(ordinary[goal-1])
        row = self.sample('exact-threshold')
        assert row['Dead'] == goal and row['Cleared'] and not row['BossDead'], row
        if stage['index'] == 1:
            tag(ordinary[0], active=False)
            row = self.sample('revived-before-confirmation')
            assert row['Dead'] == goal-1 and not row['Cleared'], row
            tag(ordinary[0])
            row = self.sample('killed-again')
            assert row['Cleared'] and row['Dead'] == goal, row
            assert self.scene.actors.destroy_actor(ordinary[0])
            row = self.sample('corpse-removed')
            assert row['Dead'] == goal and row['Observed'] == number and row['Cleared'], row
        self.seal(stage)

    def boss(self, stage, path):
        if path == RGL_CRYPT_BOSS_PATH:
            assert self.combat('CryptPrepared') and not self.combat('CryptFailed')
            assert self.combat('CryptGround') == 'confirmed'
            selected = self.combat('CryptBoss')
            assert selected == CRYPT_BOSSES[self.combat('CryptChoice')]
            level = self.room('D').get_loaded_level()
            spawners = [a.get_name() for a in self.scene.actors.get_all_level_actors()
                        if a.get_level() == level and a.get_name().startswith('BP_GameSpawner_C_')]
            assert spawners == ['BP_GameSpawner_C_' + str(self.combat('CryptChoice'))], spawners
            self.current['spawners'] = spawners
        else:
            selected = BOSS_ROOMS[path][0]
        self.current['boss'] = selected
        grade = GRADES[stage['index']//5 - 1]
        self.current['grade'] = grade
        chosen = self.specimen('BP_' + selected + '_' + grade)
        minions = [self.specimen() for _ in range(4)]
        wrong = self.specimen('BP_' + ('DemonOverseer' if selected != 'DemonOverseer' else 'Banshee') + '_Common')
        tag(wrong, BOSS)
        row = self.sample('wrong-class-and-missing-tag', age=False)
        assert row['Pending'] == 1 and row['Observed'] == 1 and not row['BossBound'], row
        tag(chosen, BOSS)
        row = self.sample('boss-alive')
        assert row['BossBound'] and row['Observed'] == 1 and not row['BossDead'], row
        for mob in minions + [wrong]:
            tag(mob)
        row = self.sample('only-bystanders-dead')
        assert row['Dead'] == 0 and not row['Cleared'], row
        tag(chosen)
        row = self.sample('confirmed-boss-death')
        assert row['Dead'] == 1 and row['Cleared'] and row['BossDead'], row
        self.seal(stage)

    def run(self):
        self.setup()
        add_asc(self.pawn)
        self.retired = set()
        self.report.update(stages=[], gameplay_tick=False, clock='age ReadyAt and LastChange only',
                           test_inputs='neutral Characters, component attachment and loose gameplay tags',
                           geometry='flat A and empty S. D uses inert marker group in the crypt only')
        for stage in self.fixture['deck']['stages']:
            self.current = dict(index=stage['index'], samples=[])
            self.report['stages'].append(self.current)
            self.seq, self.spawned = 0, []
            boss = stage['kind'] in ('boss', 'choice')
            room_index = 2 if stage['kind'] == 'choice' else 0
            path = stage['rooms'][room_index]['pathD'] if boss else FLAT.format('D')
            # Exercise the room/combat service with the boss option already selected.
            encounter = dict(stage, kind='boss') if boss else stage
            self.current['room'] = self.load(encounter, [FLAT.format('A'),path,FLAT.format('S')], hidden_d=True)
            assert self.combat('Active')
            if boss:
                self.boss(stage, path)
            else:
                self.normal(stage)
            self.retire(stage)
            assert not self.combat('Active') and not self.combat('Token')
            assert not any(u.SystemLibrary.is_valid(a) for a in self.spawned), 'persistent actor left behind'
            self.current['retired'] = len(self.spawned)
        self.report['retired_layers'] = len(self.retired)
        assert len(self.retired) == 48


def main():
    out = {'client': False, 'editor_only': True, 'success': False}
    runner = EncounterTest(out)
    try:
        runner.run()
        out['success'] = True
    except Exception:
        out['failure'] = traceback.format_exc()
        raise
    finally:
        try:
            runner.close()
        finally:
            OUT.write_text(json.dumps(out, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()

"""Isolated non-PIE physics and GAS test. No game assets, no playable map."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_maps import WORK, check_project
from local_context import QA, NeutralWorld, W
from encounters import add_asc, tag

OUT = WORK / 'qa-web-ue.json'
WEB = '/Game/DungeonCrawler/Props/Common/Trap/SpiderWeb/BP_SpiderWeb'
HITBOX = '/Game/DungeonCrawler/Core/GameplayAbilitySystem/Component/BP_DCHitBox'
ABILITY = '/Game/DungeonCrawler/Props/Common/Trap/SpiderWeb/GameplayAbility/GA_SpiderWebActivate'
SLOW = 'State.ActorStatus.Debuff.ActionSpeed.SpiderWeb'
AOE = tuple('/Game/DungeonCrawler/Aoe/AoeDefine/' + name for name in (
    'GiantSpider/BP_GiantSpider_CobWeb', 'GiantSpider/BP_GiantSpider_CobWeb_Nightmare',
    'IceGiantSpider/BP_IceGiantSpider_SpiderWeb'))
L = u.BlueprintEditorLibrary


def empty(path, parent):
    content = check_project()
    assert path in (WEB, HITBOX, ABILITY, '/Game/RglQA/BP_QAWebContact', *AOE)
    file = content / (path[6:] + '.uasset')
    assert file.resolve() == file and file.is_relative_to(content)
    assert not file.exists() and not u.EditorAssetLibrary.does_asset_exist(path)
    bp = L.create_blueprint_asset_with_parent(path, parent)
    assert bp and L.compile_blueprint(bp)
    return bp


def contact_fixture(report):
    # The editor world has no BeginPlay overlap cache. Supply the two query
    # outputs from actual physics geometry, not from a distance approximation.
    path = W / 'rgl_graph.py'
    source = path.read_text(encoding='utf8')
    start = 'g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PollSpiderWeb3745")'
    end = 'after(web_done,call("KismetArrayLibrary","Array_Clear",TargetArray=get("WebOverlap3745")))'
    assert source.count(start) == source.count(end) == 1
    poll = source[source.index(start):source.index(end)+len(end)]
    assert WEB+'.BP_SpiderWeb_C' in poll and HITBOX+'.BP_DCHitBox_C' in poll
    assert 'SendGameplayEventToActor' not in poll and ABILITY not in poll
    report['poll_sha256'] = hashlib.sha256(poll.encode()).hexdigest()
    substitutions = {
        'web_contacts=call("PrimitiveComponent","GetOverlappingActors",self=web_capsule)\n'
        'web_flow=store(web_flow,"WebOverlap3745",(web_contacts,"OverlappingActors"))': '',
        'value("PrimitiveComponent","IsOverlappingComponent",self=web_part,OtherComp=web_capsule)':
            'crypt_actor_contains("QAComponents",web_part)',
    }
    for original, replacement in substitutions.items():
        assert poll.count(original) == 1
        poll = poll.replace(original, replacement)
    bp = empty('/Game/RglQA/BP_QAWebContact', u.Actor)
    for name in ('PlanReady','EndingRound3744','WebActive3745','WebGranted3745','WebSlow3745'):
        assert L.add_member_variable(bp, name, L.get_basic_type_by_name('bool'))
    for name in ('WebOverlap3745','WebPrevious3745','WebTouch3745'):
        assert L.add_member_variable(bp, name, L.get_array_type(L.get_object_reference_type(u.Actor)))
    assert L.add_member_variable(bp, 'RoundPawn3744', L.get_object_reference_type(u.Pawn))
    assert L.add_member_variable(bp, 'QAComponents', L.get_array_type(L.get_object_reference_type(u.PrimitiveComponent)))
    assert L.add_member_variable(bp, 'QARows', L.get_array_type(L.get_basic_type_by_name('string')))
    assert L.add_member_variable(bp, 'QAAreaActors', L.get_array_type(L.get_object_reference_type(u.Actor)))
    L.add_function_graph(bp, 'ObserveMonsterWeb3745')
    receiver = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'ObserveMonsterWeb3745')
    receiver.add_graph_input_parameter('Subject', L.get_object_reference_type(u.Actor))
    L.add_function_graph(bp, 'PollSpiderWeb3745')
    assert L.compile_blueprint(bp)
    helpers = set('pin wire call value after store get branch valid equal join foreach entry append '
                  'crypt_bool crypt_actor_class crypt_actor_contains crypt_soft_class_name boss_tag'.split())
    functions = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in helpers]
    assert len(functions) == len(helpers) and {f.name for f in functions} == helpers
    env = dict(u=u, L=L, bp=bp, bool_api='KismetMathLibrary',
               boss_gas='/Script/GameplayAbilities.AbilitySystemBlueprintLibrary',
               boss_asc='/Script/GameplayAbilities.AbilitySystemComponent')
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), env)
    env['web_note'] = lambda flow,stage,actor:env['append'](flow,'QARows',stage)
    env['manager_class'] = L.generated_class(bp).get_path_name()
    env['g'] = receiver
    env['append'](env['entry'](), 'QAAreaActors', (env['entry']()[0], 'Subject'))
    route = next(node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == 'web_observe_area')
    exec(compile(ast.Module(body=[route], type_ignores=[]), str(path), 'exec'), env)
    exec(compile(poll, '<UE geometry web fixture>', 'exec'), env)
    assert L.compile_blueprint(bp)
    return L.generated_class(bp)


def main():
    check_project()
    scene = NeutralWorld(QA)
    report = dict(client=False, game_assets=False, success=False, compiled={}, samples=[],
                  fixture_inputs=['engine box overlap on each hitbox world bound for the two contact reads', 'in-memory note sink'])
    try:
        assert scene.setup(report)
        pawn = scene.pawn
        add_asc(pawn)
        capsule = pawn.get_editor_property('capsule_component')
        capsule.set_collision_profile_name('Pawn', False)
        capsule.call_method('SetGenerateOverlapEvents', (True,))

        def spawn(cls):
            actor = scene.actors.spawn_actor_from_class(cls,u.Vector(0,0,800*len(scene.spawned)),transient=True)
            assert actor and actor.has_authority()
            scene.spawned.append(actor)
            return actor

        def manager(cls):
            obj = spawn(cls)
            scene.assign(obj, 'RoundPawn3744', pawn)
            scene.system.call_method('SetBoolPropertyByName', (obj,'PlanReady',True))
            assert obj.get_editor_property('RoundPawn3744') == pawn and obj.get_editor_property('PlanReady')
            return obj

        managers={}
        # Directly invoke both shipped candidate functions without any substitutions.
        for mode,name in (('ordinary','BP_DNDTransit3723'),('rgl','BP_DNDRglRun3745')):
            obj = manager(u.EditorAssetLibrary.load_blueprint_class('/Game/DNDLocal/LowerFloor/'+name))
            scene.system.call_method('SetStringPropertyByName',(obj,'PlanMatch','a'*32))
            managers[mode]=obj
            samples = report['compiled'][mode] = []
            for enabled in (False,True,True,False,False):
                if enabled != (samples[-1] if samples else False):
                    tag(pawn,SLOW,enabled)
                obj.call_method('PollSpiderWeb3745',())
                samples.append(bool(obj.get_editor_property('WebSlow3745')))
                assert samples[-1] == enabled and not obj.get_editor_property('WebPrevious3745')
            if mode == 'rgl':
                assert obj.get_editor_property('WebNotes3745') == 2
                record = obj.get_editor_property('SkillTraceRecord3745')
                rows = [str(row) for row in record.get_editor_property('Events') if 'SpiderWeb3745' in str(row)]
                assert len(rows) == 2 and 'slow-start' in rows[0] and 'slow-end' in rows[1], rows
                report['rgl_status'] = rows

        record_cls=u.EditorAssetLibrary.load_blueprint_class('/Game/DNDLocal/LowerFloor/BP_CryptTransitRecord')
        record=scene.game.call_method('CreateSaveGameObject',(record_cls,))
        scene.assign(managers['ordinary'],'IdentityRecord3744',record)
        scene.system.call_method('SetStringPropertyByName',(managers['ordinary'],'IdentityMatch3744','a'*32))
        fixture = manager(contact_fixture(report))
        web_class = L.generated_class(empty(WEB,u.Actor))
        # BoxComponent is not a Blueprint base. Engine cube collision lets a
        # blueprintable primitive carry the exact native path in this empty map.
        hit_class = L.generated_class(empty(HITBOX,u.StaticMeshComponent))
        cube = u.load_asset('/Engine/BasicShapes/Cube')
        assert cube
        report['hitbox_fixture'] = 'two neutral engine cubes with collision'
        assert hit_class.get_path_name() == HITBOX+'.BP_DCHitBox_C'
        web = spawn(web_class)
        report['priming'] = []

        def prime(label,expected,events):
            step = dict(stage=label, branches={})
            report['priming'].append(step)
            for mode,obj in managers.items():
                sink = record if mode == 'ordinary' else obj.get_editor_property('SkillTraceRecord3745')
                start = len(sink.get_editor_property('Events'))
                obj.call_method('PrimeSpiderWeb3745',())
                rows = [str(row) for row in sink.get_editor_property('Events')][start:]
                primes = [row for row in rows if 'SpiderWeb3745' in row and 'stage=prime' in row]
                known = list(obj.get_editor_property('WebPrimed3745'))
                step['branches'][mode] = dict(known=len(known), primes=len(primes), rows=rows)
                assert known == ([web] if expected else []), (label,mode,len(known))
                assert len(primes) == events, (label,mode,rows)

        def distance(x):
            pos = web.get_actor_location()+u.Vector(x,0,0)
            pawn.set_actor_location(pos,False,True)
            assert pawn.get_actor_location().equals(pos)

        distance(400)
        # A profile name alone must never identify a web trigger.
        decoy = web.call_method('AddComponentByClass',(u.BoxComponent.static_class(),False,u.Transform(),False))
        decoy.set_collision_profile_name('Aura',True)
        assert str(decoy.get_collision_profile_name()) == 'Aura'
        boxes = []
        for _ in range(2):
            box = web.call_method('AddComponentByClass',(hit_class,False,u.Transform(),False))
            assert box.get_class() == hit_class
            box.set_mobility(u.ComponentMobility.MOVABLE)
            assert box.set_static_mesh(cube)
            box.set_world_scale3d(u.Vector(1.2,2.2,2.4))
            box.call_method('SetGenerateOverlapEvents',(True,))
            box.set_collision_profile_name('OverlapAllDynamic',True)
            box.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            box.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
            assert str(box.get_collision_profile_name()) != 'Aura'
            assert box.call_method('K2_IsQueryCollisionEnabled',())
            boxes.append(box)
        assert boxes[0].get_world_location().equals(boxes[1].get_world_location())
        assert boxes[0].get_world_location().equals(web.get_actor_location())
        report['hitbox_profiles'] = [str(box.get_collision_profile_name()) for box in boxes]
        get = fixture.get_editor_property

        def sample(label,inside,expected,delta):
            center = boxes[0].get_world_location()
            position = center + u.Vector(0 if inside else 400,0,0)
            pawn.set_actor_location(position,False,True)
            assert pawn.get_actor_location().equals(position)
            touching = get('QAComponents')
            touching.clear()
            assert not get('WebOverlap3745')
            for box in boxes:
                # Native BoxComponent cannot be subclassed in an isolated
                # Blueprint. Query the actual scaled neutral cube's bounds.
                origin,extent,_ = u.SystemLibrary.get_component_bounds(box)
                assert origin.equals(center) and max(abs(extent.x-60),abs(extent.y-110),abs(extent.z-120)) < 0.1, (origin,extent)
                hits = u.SystemLibrary.box_overlap_components(scene.world,origin,extent,
                        [u.ObjectTypeQuery.ECC_PAWN],u.CapsuleComponent,[web]) or ()
                if capsule in hits:
                    touching.append(box)
            assert len(touching) == (2 if inside else 0), (label,len(touching),str(position),str(hits))
            if touching:
                get('WebOverlap3745').append(web)
            before = len(get('QARows'))
            fixture.call_method('PollSpiderWeb3745',())
            rows = [str(row) for row in get('QARows')][before:]
            previous = list(get('WebPrevious3745'))
            report['samples'].append(dict(stage=label,geometry=len(touching),previous=len(previous),events=rows))
            assert previous == ([web] if expected else []) and rows == delta, (label,previous,rows)
            assert not get('WebOverlap3745')

        sample('outside',False,False,[])
        sample('no-asc',True,True,['no-asc'])
        sample('leave-no-asc',False,False,[])
        asc = add_asc(web)
        prime('ungranted',False,0)
        sample('enter-two-shapes',True,True,['contact'])
        sample('remain',True,True,[])
        sample('leave',False,False,[])
        tag(web,'State.Interactable.Deactivated')
        sample('disarmed',True,True,[])
        sample('leave-disarmed',False,False,[])
        tag(web,'State.Interactable.Deactivated',False)
        tag(web,'State.Props.Activated')
        sample('already-active',True,True,['native-state'])
        sample('hold-active',True,True,[])
        sample('leave-active',False,False,[])
        tag(web,'State.Props.Activated',False)
        # An empty QA GameplayAbility has no target, attack, GE or trigger.
        ability = L.generated_class(empty(ABILITY,u.GameplayAbility))
        asc.call_method('K2_GiveAbility',(ability,1,-1))
        distance(2400)
        prime('too-far',False,0)
        distance(400)
        tag(web,'State.Interactable.Deactivated')
        prime('disarmed',False,0)
        tag(web,'State.Interactable.Deactivated',False)
        for box in boxes:
            box.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        prime('aura-decoy-only',False,0)
        get('QAComponents').clear()
        get('QAComponents').append(decoy)
        get('WebOverlap3745').append(web)
        before = len(get('QARows'))
        fixture.call_method('PollSpiderWeb3745',())
        assert not get('WebPrevious3745') and len(get('QARows')) == before
        for box in boxes:
            box.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
            assert str(box.get_collision_profile_name()) != 'Aura'
        sample('outside-before-prime',False,False,[])
        prime('near-before-contact',True,1)
        prime('remain-near',True,0)
        sample('idle-grant',True,True,['contact'])
        prime('during-contact',True,0)
        sample('held-grant',True,True,[])
        sample('exit-grant',False,False,[])
        distance(2400)
        prime('out-of-range-after-prime',True,0)
        distance(400)
        prime('back-in-range',True,0)
        sample('reenter-grant',True,True,['contact'])
        sample('leave-again',False,False,[])
        for box in boxes:
            box.set_collision_profile_name('NoCollision',True)
            assert not box.call_method('K2_IsQueryCollisionEnabled',())
        # ComponentOverlapComponents tests the supplied shape even when the source
        # no longer queries. Feed stale overlap data to test the query guard.
        get('QAComponents').clear()
        for box in boxes:
            get('QAComponents').append(box)
        get('WebOverlap3745').append(web)
        before = len(get('QARows'))
        fixture.call_method('PollSpiderWeb3745',())
        assert not get('WebPrevious3745') and len(get('QARows')) == before
        assert scene.actors.destroy_actor(web)
        prime('destroyed-released',False,0)
        get('QAComponents').clear()
        # Monster AOE objects are Actors, never Characters. Supply the overlap
        # snapshot to the very same dispatch route. Check each production receiver
        # directly as well, without assuming this world runs a real spider AI.
        report['monster_areas']=[]
        for i,asset in enumerate(AOE):
            area=spawn(L.generated_class(empty(asset,u.Actor)))
            component_type=u.SphereComponent if i==2 else u.BoxComponent
            shape=area.call_method('AddComponentByClass',(component_type.static_class(),False,u.Transform(),False))
            shape.set_collision_profile_name('Aura',True)
            assert not isinstance(area,u.Character)
            get('WebOverlap3745').append(area)
            get('WebOverlap3745').append(pawn)
            fixture.call_method('PollSpiderWeb3745',())
            assert list(get('QAAreaActors'))==[area]
            get('QAAreaActors').clear()
            count={}
            for label, obj in managers.items():
                old=len(obj.get_editor_property('MonsterWebSeen3745'))
                obj.call_method('ObserveMonsterWeb3745',(area,))
                obj.call_method('ObserveMonsterWeb3745',(area,))
                seen=[str(x) for x in obj.get_editor_property('MonsterWebSeen3745')]
                assert len(seen)==old+1 and asset in seen[-1], (label,asset,seen)
                count[label]=len(seen)-old
            report['monster_areas'].append(dict(area=asset,dispatched=True,unique=count))
        report.update(success=True, disabled_collision_rejected=True, native_damage_or_duration_tested=False)
    except Exception:
        report['exception'] = traceback.format_exc()
        raise
    finally:
        scene.close()
        OUT.write_text(json.dumps(report,indent=2), encoding='utf8')


if __name__ == '__main__':
    main()

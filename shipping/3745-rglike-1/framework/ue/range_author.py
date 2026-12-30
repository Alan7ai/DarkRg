"""Rebuild the existing one-second manager in the isolated 3744 project."""
from pathlib import Path
import hashlib
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from guard_spawn_queue import wire_range_registration

base = Path(__file__).resolve().parents[2]
source = base.parents[1]/'research/idle-sleep-3721/make_manager.py'
bootstrap = base.parents[1]/'research/lower-floor-3723/start_managers.py'
rgl_host = runpy.run_path(str(base/'rglike/ue_host/host_adapter.py'))

def pinned(file, digest):
    raw = file.read_bytes()
    assert hashlib.sha256(raw).hexdigest().upper() == digest, file
    return raw.decode('utf-8-sig').replace('\r\n','\n')

def once(text, key, value):
    assert text.count(key)==1, key
    return text.replace(key,value)

def build():
    s=pinned(source,'24A4D1B3B238D2C57520BD553E1DDEAF5DCAC7D1AF102225814D1844D1BBE2B1')
    s=once(s,'assert L.compile_blueprint(bp)\n', '''transit=u.EditorAssetLibrary.load_blueprint_class("/Game/DNDLocal/LowerFloor/BP_DNDTransit3723")
assert transit
assert L.add_member_variable(bp,"RangeTransit3744",L.get_object_reference_type(transit))
assert L.add_member_variable(bp,"RangeOwners3744",L.get_array_type(integer))
for k in ("RangeFloor3744","RangePlayer3744"):
    assert L.add_member_variable(bp,k,integer)
for k in ("RangeReady3744","RangeFar3744"):
    assert L.add_member_variable(bp,k,L.get_basic_type_by_name("bool"))
for group in (*groups,*trial_components):
    item_type=L.get_object_reference_type(u.Actor) if group=="Controller" else component_type
    if group in trial_components:
        item_type=L.get_object_reference_type(trial_components[group])
        assert L.add_member_variable(bp,"RangeSeen"+group,L.get_set_type(item_type))
    assert L.add_member_variable(bp,"RangeIndex"+group,L.get_set_type(item_type))
for group,kind in (("Sight",u.AIPerceptionComponent),("CrowdFollowing",u.CrowdFollowingComponent),
                   ("Movement",u.CharacterMovementComponent),("Animation",u.SkeletalMeshComponent)):
    assert L.add_member_variable(bp,"RangeBatch"+group,L.get_array_type(L.get_object_reference_type(kind)))
for proc in ("RefreshRange3744","ProbeRange3744"):
    L.add_function_graph(bp,proc)
test=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ProbeRange3744")
for name in ("PlayerPoint","OtherPoint"):
    test.add_graph_input_parameter(name,L.get_struct_type(u.Vector.static_struct()))
assert L.compile_blueprint(bp)
''')
    s=s[:s.index('def far_position(')]+Path(__file__).with_name('range_graph.py').read_text(encoding='utf-8')+'\n'+s[s.index('def class_path('):]
    s=once(s,'process,controller,complete=loop(enabled', '''enabled=update_range(enabled)
process,controller,complete=loop(enabled''')
    s=once(s,'process,_=branch(process,alltrue(monster(pawn),neg(pure("Pawn","IsPlayerControlled",self=pawn)),far_position(pure("Actor","K2_GetActorLocation",self=pawn))))',
        '''process,_=branch(process,alltrue(monster(pawn),neg(pure("Pawn","IsPlayerControlled",self=pawn))))
process,near=split_range(process,pure("Actor","K2_GetActorLocation",self=pawn))
near,_=branch(near,get("RangeReady3744"))
near,_=branch(near,valid(get("RangeTransit3744")))
chain(near,fun(transit.get_path_name(),"RefreshActiveGear3745",self=get("RangeTransit3744"),Subject=pawn))''')
    s=once(s,'''each,_=branch(each,alltrue(math("EqualEqual_ObjectObject",A=rate_pawn,B=pure("Controller","K2_GetPawn",self=ai)),
                           far_position(pure("Actor","K2_GetActorLocation",self=rate_pawn))))''',
           '''each,_=branch(each,math("EqualEqual_ObjectObject",A=rate_pawn,B=pure("Controller","K2_GetPawn",self=ai)))
each,_=split_range(each,pure("Actor","K2_GetActorLocation",self=rate_pawn))''')
    # Keep the original eligibility, tick ownership, release ordering and sample
    # arrays. Only the lookup mechanism and the loop inputs change.
    for expr,target in [('get("Owned"+group),comp','group,comp'),
                        ('get("OwnedSight"),comp','"Sight",comp'),
                        ('get("OwnedSteering"),comp','"Steering",comp'),
                        ('get("Kept"+group),old','group,old'),
                        ('get("Kept"+group),comp','group,comp')]:
        s=once(s,'result(arr("Contains",'+expr+'))','range_contains('+target+')')
    for prefix in ('item,old','body,comp'):
        s=once(s,prefix+',done=loop(src,get(owner))',
               'src=range_index(src,group,restore_all)\n    '+prefix+',done=loop(src,get(owner))')
    for group,paths in (("Sight","confirmed,ours"),("Steering","ours,claimed")):
        s=once(s,f'chain(join({paths}),arr("AddUnique",get("Kept{group}"),comp))',
               f'range_keep_unique(join({paths}),"{group}",comp)')
    s=once(s,'body,comp,done=loop(src,comps)','body,comp,done=range_batch(src,"Sight",comps)')
    s=once(s,'body,comp,process=loop(process,components)','body,comp,process=range_batch(process,group,components)')
    from shared_runtime.monsters.activity import wire_activity
    return wire_activity(wire_range_registration(s))

def start():
    s=pinned(bootstrap,'62D03E5436E5BA3F01B36327D8DBE28B64CD10F9F9C50E36ED4F5CEB592711AA')
    # Keep the manager spawned by this world. No per-tick actor searches.
    s=once(s,'    then = pin(finish, \'then\', True)', '''    then = pin(finish, 'then', True)
    if name=='BP_DNDTransit3723':
        node=graph.add_call_function_node('/Script/Engine.KismetSystemLibrary:SetObjectPropertyByName')
        assert pin(node,'PropertyName').set_pin_value('RangeTransit3744')
        menu=[n for n in graph.list_available_nodes([]) if str(n).lower().rsplit('|',1)[-1] in
              ('getareferencetoself','self-reference','selfreference')]
        assert len(menu)==1
        reference=graph.create_node_from_name(menu[0],ue.Vector2D(0,0),[])
        connect(library.list_output_pins(reference)[0],pin(node,'Object'))
        connect(pin(finish,'ReturnValue',True),pin(node,'Value'))
        connect(then,pin(node,'execute'))
        then=pin(node,'then',True)''')
    return rgl_host['adapt_start'](s)

def author():
    import unreal as u
    for f,script in [(source,build()),(bootstrap,start())]:
        filename=base/'research/lower-floor-3744/Saved/Package3744'/('3744_'+f.name)
        filename.write_text(script,encoding='utf-8')
        env=dict(__file__=str(f),__name__='__main__', rgl_declare_host=rgl_host['declare_host'],
                 rgl_route_host=rgl_host['route_host'])
        exec(compile(script,str(filename),'exec'),env)
        env.clear()
    u.log('3744 range manager wired to its own round plan')

if __name__=='__main__':
    author()

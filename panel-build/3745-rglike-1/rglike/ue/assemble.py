"""Assemble an alternate gameplay actor without changing the ordinary actor."""
import hashlib
from pathlib import Path
import sys

Q=Path(__file__).resolve().parents[1]
D=Q.parent
sys.path[:0]=[str(Q),str(D/'framework/ue')]
from dev_tools import install_rgl as install_dev_tools
from ue_boundary import rgl_boundary_adapter as boundary
from ue_rooms import rgl_room_adapter as rooms
from shared_runtime.switches import rgl_secret_adapter as secrets
from shared_runtime import install_world
from cooldown import install_whirlwind_cooldown
from ue_combat import combat_graph as combat
from ue_combat import boss_loot
from ue_shield import adapter as shield
from ue_exit import install as exit_adapter
from ue_host import holding_platform as hold
from ue_traits import traits_adapter as traits
from ue_gear import gear_adapter as gear
from ue_minimap import adapter as minimap
from ue_navigation import nav_graph as nav
from shop import lodge, spawn, rest, shelf, observe, market, market_send, sale
from fatal import manager as fatal_manager

WORK=D/'research/lower-floor-3744/Saved/Package3744'
BASE=WORK/'room_graph_3744.py'
VERSION='79c0173f66afb45cbe96d1e6779d1cb932e95d40ff65a63c1bee2db35f3ea684'
FIRST='\nassert L.compile_blueprint(bp)\n'
COMPILE='assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'
NAME='BP_DNDRglRun3745'
# Candidate builds include the owner-scoped GAS watcher and its instant
# modifier. The launch proof checks both dependencies in the mounted build.
RGL_FATAL_AVAILABLE=True
def replace(source, anchor, addition):
    if source.count(anchor)!=1:
        raise ValueError(f'Expected one author anchor for {anchor[:72]}')
    return source.replace(anchor,addition)

def between(source,start,stop,text):
    assert source.count(start)==source.count(stop)==1
    i=source.index(start)
    j=source.index(stop,i)
    return source[:i]+text.rstrip()+'\n'+source[j:]

def compose(include_map=True):
    assert hashlib.sha256(BASE.read_bytes()).hexdigest()==VERSION,'3745 manager changed'
    s=BASE.read_text(encoding='utf8')
    s=replace(s,'/Game/DNDLocal/LowerFloor/BP_DNDTransit3723','/Game/DNDLocal/LowerFloor/'+NAME)
    s=replace(s,'B="DND3744.3"','B="DND3744.RGL1"')
    # Keep character binding, the existing skill/death handling, diagnostics
    # and escape primitives. No ordinary floor, stairs or map updater is armed.
    s=between(s,'begin_ready = tick_enabled((begin, "then"), False)','request = g.add_custom_event_node("RequestDescent")','''
begin_ready = tick_enabled((begin, "then"), False)
begin_ready = after(begin_ready,call(L.generated_class(bp).get_path_name(),"ReadRoundPlan3744"))
begin_ready = after(begin_ready,call(L.generated_class(bp).get_path_name(),"RglBoot3745"))
after(begin_ready,call("KismetSystemLibrary","K2_SetTimer",FunctionName="AttachRoundHealth3744",
    Time="0.25",bLooping="true",bMaxOncePerFrame="true"))
''')
    s=between(s,'    bound=after(bound,call("KismetSystemLibrary","K2_SetTimer",FunctionName="PollBossReward3745"',
              '    bound=after(bound,call(L.generated_class(bp).get_path_name(),"BindAbandonRound3745"))',
              '    # RGL observes a single room. Full-map polling stays dormant.')
    for token in ['dead=store(join(check,detached),"EndingRound3744","true")',
                  'end_cleanup=join(other_end,abandon_checked)']:
        dest=token.split('=')[0]
        indent='    ' if dest=='dead' else ''
        s=replace(s,token,token+f'\n{indent}{dest}=after({dest},call(L.generated_class(bp).get_path_name(),"RglStop3745"))')
    s=rooms.install_population(s)
    s=combat.install(s)
    s=boss_loot.install(s)
    s=exit_adapter.install(s)
    mark='    bound,_=branch(bound,valid(get("HealthTask3744")))'
    s=replace(s,mark,mark+'''
    bound=store(bound,"RglHealthSource3745",component)
    bound=store(bound,"RglHealthAttribute3745",attr)
    bound=store(bound,"RglHealthBound3745","true")''')
    # Ignore a stale component's late callbacks only if the same Pawn already
    # exposes a different valid component. Detached genuine deaths still count.
    s=replace(s,'    observed=after((listener,"Changed"),call(','''
    attached,detached_source=branch((listener,"Changed"),valid(get("RoundPawn3744")))
    live_source=value(gas,"GetAbilitySystemComponent",Actor=get("RoundPawn3744"))
    attached,no_source=branch(attached,valid(live_source))
    attached,_=branch(attached,equal(get("RglHealthSource3745"),live_source))
    observed=after(join(attached,no_source,detached_source),call(''')
    declarations=[
        'rgl_boundary.ensure_wall_components(u,bp)',
        'rgl_input.declare_manager(bp,rgl_input_class)',
        'assert L.add_member_variable(bp,"RglHealthSource3745",L.get_object_reference_type(u.AbilitySystemComponent))',
        'assert L.add_member_variable(bp,"RglHealthAttribute3745",L.get_struct_type(u.GameplayAttribute.static_struct()))',
        'L.add_function_graph(bp,"RglReviewHealth3745")',
        hold.declare_source(),rooms.declare_source(),secrets.declarations_source(),
        boundary.declare_source(),traits.declare_source(),gear.declare_source(),
        lodge.declare_source(),spawn.declare_source(),rest.declare_source(),shelf.declare_source(),observe.declare_source(),
        market.declare_source(),market_send.declare_source(),sale.declare_source(),
        fatal_manager.declare_source(),
        nav.declarations_source(),
        replace((Q/'ue/run_fields.py').read_text(encoding='utf8'),'for _name,_type in {',
                'for _name,_type in {'+nav.fields_source())]
    graphs=[
        'rgl_input.build_manager(bp,rgl_input_class)',
        hold.graph_source(),secrets.helpers_source(),rooms.graph_source(),secrets.body_source(),
        boundary.graph_source(),traits.graph_source(),gear.graph_source(),
        lodge.graph_source(),spawn.graph_source(),rest.graph_source(),shelf.graph_source(),observe.graph_source(),
        market.graph_source(),market_send.graph_source(),sale.graph_source(),
        fatal_manager.graph_source(),
        nav.body_source(),(Q/'ue/health_graph.py').read_text(encoding='utf8'),
        (Q/'ue/director.py').read_text(encoding='utf8')]
    s=replace(s,FIRST,'\n'+'\n\n'.join(declarations)+'\n'+FIRST)
    s=replace(s,COMPILE,'\n'+'\n\n'.join(graphs)+'\n\n'+COMPILE)
    s=replace(s,'Transit3723 receiver compiled and saved.','RGL 3745 single-room manager compiled and saved.')
    s=shield.install(s)
    if include_map:
        s=minimap.install(s)
    s=install_dev_tools(s,fatal_available=RGL_FATAL_AVAILABLE)
    s=install_world(s,single_room=True)
    s=install_whirlwind_cooldown(s)
    compile(s,'rgl_graph.py','exec')
    return s

if __name__=='__main__':
    print('RGL author bytes',len(compose().encode('utf8')))

"""Short headless compile cycle for the new Blueprint functions only.

Uses the full signatures and the very same emitted graphs. A successful probe
is only a development check: it never saves or stages this temporary manager.
"""
import ast
from assemble import boss_loot,hold,boundary,rooms,secrets,traits,gear,Q,FIRST,COMPILE

def limited(source):
    head=source.split(FIRST)[0]+FIRST
    head=head.replace('BP_DNDRglRun3745','BP_DNDRglProbe3745')
    tree=ast.parse(source)
    lines=source.splitlines()
    helpers={'pin','wire','call','value','after','store','get','branch','valid','equal','now',
             'join','foreach','position','rotation','entry','append','current_manager',
             'reset_ref','read_item','stair_gate','item','size_is','plan_between','length','cargo_chest_cast',
             'component_is_box','spawn_guard_shield_attack','crypt_cast_widget'}
    fn={node.name:'\n'.join(lines[node.lineno-1:node.end_lineno]) for node in tree.body
          if isinstance(node,ast.FunctionDef) and node.name in helpers}
    assert set(fn)==helpers,helpers-set(fn)
    tools='\n\n'.join(fn.values())
    exit_start=source.index('# Inlined after the 3745 manager')
    exit_end=source.index('rgl_input.build_manager(bp,rgl_input_class)',exit_start)
    combat_start=source.index('def build_rgl_combat():')
    combat_end=source.index('\nbuild_rgl_combat()',combat_start)+len('\nbuild_rgl_combat()')
    fragments=[
        ('combat',source[combat_start:combat_end]),
        ('boss_loot',boss_loot.body_source()),
        ('exit',source[exit_start:exit_end]),
        ('input','rgl_input.build_manager(bp,rgl_input_class)'),
        ('platform',hold.graph_source()),
        ('secret_helpers',secrets.helpers_source()),
        ('rooms',rooms.graph_source()),
        ('secret_links',secrets.body_source()),
        ('boundary',boundary.graph_source()),
        ('traits',traits.graph_source()),
        ('gear',gear.graph_source()),
        ('director',(Q/'ue/director.py').read_text(encoding='utf-8'))
    ]
    sections=[head,tools,'manager_class=L.generated_class(bp).get_path_name()',
              'g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"EventGraph")',
              'import traceback','_rgl_problems=[]']
    for name,body in fragments:
        assert body.strip() in source,name
        sections.append(f'''
try:
    exec(compile({body!r},'rgl_fragment_{name}.py','exec'),globals())
    u.log("RGL probe OK {name}")
except Exception:
    _rgl_problems.append({name!r})
    u.log_error("RGL probe failed {name} "+traceback.format_exc())
''')
    sections.extend(['assert not _rgl_problems,_rgl_problems',COMPILE,'u.log("RGL isolated graphs compiled")'])
    probe='\n'.join(sections)
    compile(probe,'rgl_probe.py','exec')
    return probe

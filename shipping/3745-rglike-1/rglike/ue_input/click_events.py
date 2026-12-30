"""The visible UMG modal owns card clicks and its own navigation keys."""
from ue_input.author_input import COMMANDS, Graph, function

INPUT = '/Script/Engine.KismetInputLibrary'
LIB = '/Script/UMG.WidgetBlueprintLibrary'
WIDGET = '/Script/UMG.Widget'
BTN = {**{f'Pick{i}': i for i in range(1, 4)},
       **{f'PreviewPick{i}': i for i in range(1, 4)},
       **{f'Roll{i}': i+6 for i in range(1, 4)},
       'FoldButton': 6, 'ExtractButton': 4, 'AcceptButton': 4, 'BackButton': 5}
KEYS = {key: command for _, key, command in COMMANDS}


def queue_commands(bp):
    """One pending edge at a time. The input actor rechecks all run state."""
    import unreal as u
    graph = function(bp, 'RglQueuePanelCommand', Code=u.BlueprintEditorLibrary.get_basic_type_by_name('int'))
    flow, _ = graph.branch(graph.entry(), graph.get('RglModalOpen'))
    flow, _ = graph.branch(flow, graph.get('ChoicesOpen'))
    flow, _ = graph.branch(flow, graph.integer(graph.get('RglPanelCommand'), '0'))
    page = graph.get('RglPanelPage')
    cmd = graph.entry()[0], 'Code'
    accepted = []
    for number, options in ((1, (1,2,3)), (2, (1,2,3,4,6,7,8,9)), (3, (4,5))):
        active, flow = graph.branch(flow, graph.integer(page, str(number)))
        for action in options:
            row, active = graph.branch(active, graph.integer(cmd, str(action)))
            if action <= 3:
                # Recovery provides only a single visible option.
                text = graph.value('/Script/UMG.TextBlock', 'GetText', self=graph.get('Title'+str(action)))
                _, row = graph.branch(row, graph.value('KismetTextLibrary','TextIsEmpty', InText=text))
            elif action >= 7:
                for field in ('RerollPanel', 'RerollReady'):
                    visibility = graph.value(WIDGET, 'GetVisibility', self=graph.get(field + str(action-6)))
                    _, row = graph.branch(row, graph.value('KismetMathLibrary', 'EqualEqual_ByteByte',
                                                           A=visibility, B='1'))
            elif action == 4:
                row, _ = graph.branch(row, graph.get('ExtractAllowed'))
            accepted.append(row)
    graph.set(graph.join(*accepted), 'RglPanelCommand', cmd)


def bind_clicks(bp, api):
    import unreal as u
    tool = u.get_default_object(u.load_class(None, '/Script/UMGToolSet.UMGToolSet'))
    event = Graph(bp, 'EventGraph')
    for widget, code in BTN.items():
        before = {n.get_path_name() for n in event.editor.list_all_nodes()}
        assert tool.call_method('BindToEventProperty', (bp, 'OnClicked', widget, u.Button.static_class())), widget
        bound = [n for n in event.editor.list_all_nodes() if n.get_path_name() not in before]
        assert len(bound)==1 and 'ComponentBoundEvent' in bound[0].get_class().get_name(), (widget, bound)
        row = bound[0], 'then'
        # Slate may finish an already captured press after a panel switch.
        # A hidden page can neither confirm an exit nor pick a new card.
        if widget == 'AcceptButton' or widget == 'BackButton':
            row, _ = event.branch(row, event.integer(event.get('RglPanelPage'), '3'))
        elif widget.startswith('Preview'):
            row, _ = event.branch(row, event.integer(event.get('RglPanelPage'), '1'))
        elif not widget.startswith('Pick'):
            row, _ = event.branch(row, event.integer(event.get('RglPanelPage'), '2'))
        event.run(row, api, 'RglQueuePanelCommand', Code=str(code))


def key_override(bp, api):
    import unreal as u
    title = 'OnPreviewKeyDown'
    assert u.BlueprintEditorLibrary.add_function_override(bp, title)
    graph = Graph(bp, title)
    nodes = graph.editor.list_all_nodes()
    result, = [n for n in nodes if 'FunctionResult' in n.get_class().get_name()]
    graph.pin(*graph.entry(), output=True).break_pin_links()
    graph.pin(result, 'ReturnValue').break_pin_links()
    graph.pin(result, 'execute').break_pin_links()
    event = graph.entry()[0], 'InKeyEvent'
    flow, other = graph.branch(graph.entry(), graph.get('RglModalOpen'))
    repeated, flow = graph.branch(flow, graph.value(INPUT, 'InputEvent_IsRepeat', Input=event))
    handled = [repeated]
    key = graph.value(INPUT, 'GetKey', Input=event)
    for name, code in KEYS.items():
        pressed, flow = graph.branch(flow, graph.value(INPUT,'EqualEqual_KeyKey', A=key, B=name))
        handled.append(graph.run(pressed, api, 'RglQueuePanelCommand', Code=str(code)))
    graph.after(graph.join(*handled, flow), result)
    graph.wire(result, 'ReturnValue', graph.value(LIB, 'Handled'))
    passthrough = graph.editor.add_return_node()
    graph.after(other, passthrough)
    graph.wire(passthrough,'ReturnValue', graph.value(LIB,'Unhandled'))


def attach_events(blueprint):
    import unreal as u
    lib = u.BlueprintEditorLibrary
    queue_commands(blueprint)
    assert lib.compile_blueprint(blueprint)
    api = lib.generated_class(blueprint).get_path_name()
    bind_clicks(blueprint, api)
    key_override(blueprint, api)
    assert lib.compile_blueprint(blueprint)
    u.get_default_object(lib.generated_class(blueprint)).set_editor_property('is_focusable',True)

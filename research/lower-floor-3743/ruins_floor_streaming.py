"""Capture the current 3743 Ruins instances before first-floor retirement."""

from pathlib import Path


def patch_ruins_floor_streaming_source(source):
    def replace(anchor, body):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Ruins streaming anchor {anchor!r}")
        source = source.replace(anchor, body)

    anchor = 'reveal_graph = u.BlueprintGraphEditor'
    replace(anchor, '''L.add_function_graph(bp, "CaptureRuinsModule")
ruins_capture_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CaptureRuinsModule")
ruins_capture_graph.add_graph_input_parameter("ModuleActor", L.get_object_reference_type(u.Actor))
''' + anchor)
    anchor = '    "Floor1Generation":'
    replace(anchor, '''    "Floor1SeenLevels": L.get_array_type(L.get_basic_type_by_name("string")),
    "Floor1Cells": L.get_array_type(L.get_basic_type_by_name("int")),
    "Floor1InvalidLayout": L.get_basic_type_by_name("bool"),
    "Floor1RetireIndex": L.get_basic_type_by_name("int"),
    "Floor1RetirePending": L.get_basic_type_by_name("bool"),
''' + anchor)

    # Keep the scoped settings, durable checkpoint and two-observation poll.
    graph = Path(__file__).with_name("ruins_floor_streaming_graph.py").read_text(encoding="utf-8")
    begin = source.index("def floor1_discover_generation(source):")
    end = source.index('# Inlined after the accepted first-floor checkpoint and stream helpers.', begin)
    source = source[:begin] + graph + "\n\n" + source[end:]
    begin = source.index('for field in ("Floor1Packages", "Floor1Streams"):',
                         source.index('get_graph_editor_by_name(bp, "CaptureFirstFloor")'))
    end = source.index('loop, body, name = floor1_loop(capture, get("Floor1Packages"))', begin)
    fixed = next(line for line in source[begin:end].splitlines() if "capture = floor1_capture(capture, '" in line)
    source = source[:begin] + '''capture = floor1_discover_current_ruins(capture)
invalid_layout, capture = branch(capture, get("Floor1InvalidLayout"))
capture, incomplete = branch(capture, value("KismetMathLibrary", "EqualEqual_IntInt",
    A=floor1_count("Floor1Cells"), B="25"))
store(join(invalid_layout, incomplete), "Floor1NextCheck",
      value("KismetMathLibrary", "Add_DoubleDouble", A=get("CourierRoomSeconds"), B="2"))
''' + fixed + "\n" + source[end:]

    replace('save_complete, poll = branch(after_capture, floor1_state_is(3))',
            'save_complete, _ = branch(after_capture, floor1_state_is(3))')
    replace('courier_call(poll, "CheckFirstFloor")\n', '')
    begin = source.index('loop, body, stream = floor1_loop(retire, get("Floor1Streams"))')
    end = source.index('poll = store(entry(), "Floor1ConfirmedGone", "0")', begin)
    retirement = Path(__file__).with_name("ruins_floor_retirement_graph.py").read_text(encoding="utf-8")
    source = source[:begin] + retirement + "\n" + source[end:]
    replace('poll = store(entry(), "Floor1ConfirmedGone", "0")',
            'poll = store(verify_removed, "Floor1ConfirmedGone", "0")')
    replace('store(stable, "Floor1State", "3")',
            '''stable = after(stable, call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="CheckFirstFloor"))
store(stable, "Floor1State", "3")''')
    replace('end_restored_gc = after((end, "then"),',
            '''end_retirement = after((end, "then"), call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="CheckFirstFloor"))
end_restored_gc = after(end_retirement,''')
    return source

# Inlined after RetireFirstFloor opens its scoped engine settings.
retire = store(retire, "Floor1RetireIndex", "0")
retire = store(retire, "Floor1RetirePending", "false")
retire = after(retire, call("KismetSystemLibrary", "K2_SetTimer", FunctionName="CheckFirstFloor",
                            Time="0.05", bLooping="true", bMaxOncePerFrame="true"))
courier_call(retire, "CheckFirstFloor")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckFirstFloor")
active, _ = branch(entry(), value("KismetMathLibrary", "BooleanOR", A=floor1_state_is(1), B=floor1_state_is(2)))
retire_index = get("Floor1RetireIndex")
more = value("KismetMathLibrary", "Less_IntInt", A=retire_index, B=floor1_count("Floor1Packages"))
current, verify_removed = branch(active, more)
pending, request = branch(current, get("Floor1RetirePending"))

current_name = read_item("Floor1Packages", retire_index)
current_stream = read_item("Floor1Streams", retire_index)
_, absent = branch(pending, valid(floor1_registered(current_name)))
retained, removed = branch(absent, valid(current_stream))
_, unloaded = branch(retained, value("LevelStreaming", "IsLevelLoaded", self=current_stream))

advanced = store(join(removed, unloaded), "Floor1RetireIndex",
                 value("KismetMathLibrary", "Add_IntInt", A=retire_index, B="1"))
advanced = store(advanced, "Floor1RetirePending", "false")
next_request, _ = branch(advanced, more)

# Check the registered package and the original handle before touching streaming.
# A package which is already gone still has to pass the load-state check.
request = join(request, next_request)
registered = floor1_registered(current_name)
registered_path, already_absent = branch(request, valid(registered))
store(already_absent, "Floor1RetirePending", "true")
registered_path, _ = branch(registered_path, valid(current_stream))
registered_path, _ = branch(registered_path, equal(current_stream, registered))
registered_path = after(registered_path, call("LevelStreaming", "SetIsRequestingUnloadAndRemoval",
    self=current_stream, bInIsRequestingUnloadAndRemoval="true"))
registered_path = store(registered_path, "Floor1RetirePending", "true")
request_logged = floor1_record(registered_path, "Floor1UnloadRequested", floor1_package_text(current_name))
floor1_save(request_logged)

# The inherited all-gone poll observes two separate timer callbacks before release.

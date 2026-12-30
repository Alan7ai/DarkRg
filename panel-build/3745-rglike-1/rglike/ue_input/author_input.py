"""Author prompt-local Enhanced Input bindings and the manager bridge."""

FOLDER = "/Game/DNDLocal/LowerFloor"
ACTOR = "BP_DNDRglPromptInput"
EXIT_CONTEXT = "IMC_DNDRglPromptExit"
REFRESH_FIELDS = tuple(f"RglRefreshUsed{slot}" for slot in range(1, 4))
DIRECTOR_REFRESH_FIELDS = tuple(f"RglRefreshed{slot}3745" for slot in range(1, 4))
COMMANDS = (
    ("IA_DNDRglPromptExit", "F2", 4),
    ("IA_DNDRglPromptCancel", "BackSpace", 5),
    ("IA_DNDRglPromptCompact", "F1", 6),
)
CONTEXT_COMMANDS = {EXIT_CONTEXT: COMMANDS}
INPUT_ASSETS = (*(name for name, _, _ in COMMANDS), *CONTEXT_COMMANDS)
ASSETS = (*INPUT_ASSETS, ACTOR)
INTERFACE = "/Script/EnhancedInput.EnhancedInputSubsystemInterface"
MAPPING_OPTIONS = "(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=True,bNotifyUserSettings=False)"
MATH = "KismetMathLibrary"
SYSTEM = "KismetSystemLibrary"


def build_input():
    # Run before the actor authoring commandlet populates its action registry.
    import unreal as u

    def create(name, cls):
        path = FOLDER + "/" + name
        if u.EditorAssetLibrary.does_asset_exist(path):
            return u.load_asset(path)
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", cls)
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, cls, factory)
        assert asset, path
        return asset

    for context, commands in CONTEXT_COMMANDS.items():
        mapping = create(context, u.InputMappingContext)
        mapping.unmap_all()
        for action_name, physical_key, _ in commands:
            action = create(action_name, u.InputAction)
            action.set_editor_property("value_type", u.InputActionValueType.BOOLEAN)
            action.set_editor_property("consume_input", True)
            action.set_editor_property("consumes_action_and_axis_mappings", True)
            action.set_editor_property("trigger_events_that_consume_legacy_keys", 31)
            assert u.EditorAssetLibrary.save_loaded_asset(action, only_if_is_dirty=False)
            key = u.Key()
            key.import_text(physical_key)
            mapping.map_key(action, key)
        assert u.EditorAssetLibrary.save_loaded_asset(mapping, only_if_is_dirty=False)


class Graph:
    def __init__(self, bp, name):
        import unreal as u
        self.u = u
        self.library = u.BlueprintEditorLibrary
        self.editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)

    def pin(self, node, name, output=False):
        pins = (self.library.list_output_pins if output else self.library.list_input_pins)(node)
        return next(pin for pin in pins if str(pin.get_pin_name()) == name)

    def wire(self, node, name, value):
        target = self.pin(node, name)
        if isinstance(value, tuple):
            assert self.pin(*value, output=True).try_create_connection(target), (name, value)
        else:
            assert target.set_pin_value(value), (name, value)

    def after(self, source, node):
        self.wire(node, "execute", source)
        return node, "then"

    def call(self, owner, method, /, **args):
        path = owner if owner.startswith("/") else "/Script/Engine." + owner
        node = self.editor.add_call_function_node(path + ":" + method)
        assert node, (owner, method)
        for name, value in args.items():
            self.wire(node, name, value)
        return node

    def run(self, source, owner, method, /, **args):
        return self.after(source, self.call(owner, method, **args))

    def value(self, owner, method, /, **args):
        return self.call(owner, method, **args), "ReturnValue"

    def branch(self, source, condition):
        node = self.editor.add_branch_node()
        self.wire(node, "Condition", condition)
        return self.after(source, node), (node, "else")

    def join(self, *sources):
        node = self.editor.add_branch_node()
        self.wire(node, "Condition", "true")
        for source in sources:
            self.after(source, node)
        return node, "then"

    def get(self, name, owner=None, target=None):
        node = self.editor.add_get_member_variable_node(name, owner) if owner else self.editor.add_get_member_variable_node(name)
        assert node, name
        if target:
            self.wire(node, "self", target)
        return node, name

    def set(self, source, name, data=None):
        node = self.editor.add_set_member_variable_node(name)
        if data is not None:
            self.wire(node, name, data)
        return self.after(source, node)

    def entry(self):
        node = next(node for node in self.editor.list_all_nodes() if isinstance(node, self.u.K2Node_FunctionEntry))
        return node, "then"

    def valid(self, obj):
        return self.value(SYSTEM, "IsValid", Object=obj)

    def integer(self, a, b):
        return self.value(MATH, "EqualEqual_IntInt", A=a, B=b)

    def same(self, a, b):
        return self.value(MATH, "EqualEqual_ObjectObject", A=a, B=b)

    def possession(self, source, controller, pawn):
        source, no_pc = self.branch(source, self.valid(controller))
        source, no_pawn = self.branch(source, self.valid(pawn))
        source, remote = self.branch(source, self.value("Controller", "IsLocalPlayerController", self=controller))
        source, detached = self.branch(source, self.same(pawn, self.value("Controller", "K2_GetPawn", self=controller)))
        return source, self.join(no_pc, no_pawn, remote, detached)

    def actor_self(self):
        names = [name for name in self.editor.list_available_nodes([])
                 if str(name).lower().rsplit("|", 1)[-1] in
                 ("getareferencetoself", "self-reference", "selfreference")]
        assert len(names) == 1, names
        node = self.editor.create_node_from_name(names[0], self.u.Vector2D(), [])
        output, = self.library.list_output_pins(node)
        return node, str(output.get_pin_name())


def function(bp, name, **inputs):
    import unreal as u
    u.BlueprintEditorLibrary.add_function_graph(bp, name)
    graph = Graph(bp, name)
    for field, kind in inputs.items():
        graph.editor.add_graph_input_parameter(field, kind)
    return graph


def subsystem_getter(graph):
    names = [str(name) for name in graph.editor.list_available_nodes([])
             if "EnhancedInputLocalPlayerSubsystem" in str(name) and "PlayerController|" in str(name)]
    assert len(names) == 1, names
    return graph.editor.create_node_from_name(names[0], graph.u.Vector2D(), [])


def is_refresh(graph, command):
    return graph.value(MATH, "BooleanAND",
                       A=graph.value(MATH, "Greater_IntInt", A=command, B="6"),
                       B=graph.value(MATH, "LessEqual_IntInt", A=command, B="9"))


def can_refresh(graph):
    return graph.value(MATH, "BooleanAND", A=graph.get("RglCanExit"),
                       B=graph.integer(graph.get("RglOptionLimit"), "3"))


def choices_active(graph):
    room = graph.value(MATH, "Not_PreBool", A=graph.get("RglCanExit"))
    shown = graph.value(MATH, "BooleanOR", A=room, B=graph.get("RglCardsShown"))
    blocked = graph.value(MATH, "BooleanOR", A=graph.get("RglCompact"), B=graph.get("RglArmed"))
    return graph.value(MATH, "BooleanAND", A=shown, B=graph.value(MATH, "Not_PreBool", A=blocked))


def build_consume_refresh_graph(graph):
    source, _ = graph.branch(graph.entry(), is_refresh(graph, graph.get("RglChoice")))
    graph.set(source, "RglChoice", "0")


def build_command_graph(graph):
    """Apply one fresh command. Callers validate scope before dispatch."""
    command = graph.entry()[0], "Command"
    empty, _ = graph.branch(graph.entry(), graph.integer(graph.get("RglChoice"), "0"))
    cancel, other = graph.branch(empty, graph.integer(command, "5"))
    cancel, _ = graph.branch(cancel, graph.get("RglArmed"))
    cancel = graph.set(cancel, "RglConfirmShown", "false")
    cancel = graph.set(cancel, "RglCardsShown", "false")
    graph.set(cancel, "RglArmed", "false")
    compact, other = graph.branch(other, graph.integer(command, "6"))
    compact, _ = graph.branch(compact, graph.get("RglCanExit"))
    _, compact = graph.branch(compact, graph.get("RglArmed"))
    compact = graph.set(compact, "RglCardsShown", "false")
    graph.set(compact, "RglCompact", graph.value(MATH, "Not_PreBool", A=graph.get("RglCompact")))
    exit_key, options = graph.branch(other, graph.integer(command, "4"))
    exit_key, _ = graph.branch(exit_key, graph.get("RglCanExit"))
    confirm, request = graph.branch(exit_key, graph.get("RglArmed"))
    confirm, _ = graph.branch(confirm, graph.get("RglConfirmShown"))
    confirm = graph.set(confirm, "RglConfirmShown", "false")
    confirm = graph.set(confirm, "RglArmed", "false")
    graph.set(confirm, "RglChoice", "4")
    request = graph.set(request, "RglConfirmShown", "false")
    request = graph.set(request, "RglCardsShown", "false")
    graph.set(request, "RglArmed", "true")
    options, _ = graph.branch(options, choices_active(graph))
    refresh, options = graph.branch(options, is_refresh(graph, command))
    refresh, _ = graph.branch(refresh, can_refresh(graph))
    for option, used in enumerate(REFRESH_FIELDS, start=7):
        chosen, refresh = graph.branch(refresh, graph.integer(command, str(option)))
        _, available = graph.branch(chosen, graph.get(used))
        graph.set(available, "RglChoice", command)
    options, _ = graph.branch(options, graph.value(MATH, "Greater_IntInt", A=command, B="0"))
    options, _ = graph.branch(options, graph.value(MATH, "LessEqual_IntInt", A=command, B=graph.get("RglOptionLimit")))
    graph.set(options, "RglChoice", command)


def build_confirm_shown_graph(graph):
    source, _ = graph.branch(graph.entry(), graph.get("RglCanExit"))
    source, _ = graph.branch(source, graph.get("RglArmed"))
    source, _ = graph.branch(source, graph.integer(graph.get("RglChoice"), "0"))
    graph.set(source, "RglConfirmShown", "true")


def build_cards_shown_graph(graph):
    source, _ = graph.branch(graph.entry(), graph.get("RglCanExit"))
    _, source = graph.branch(source, graph.get("RglCompact"))
    _, source = graph.branch(source, graph.get("RglArmed"))
    source, _ = graph.branch(source, graph.integer(graph.get("RglChoice"), "0"))
    _, source = graph.branch(source, graph.get("RglCardsShown"))
    return graph.set(source, "RglCardsShown", "true")


def sync_context(graph, source, subsystem, context, active):
    has_context = graph.value(INTERFACE, "HasMappingContext", self=subsystem, MappingContext=context)
    add, existing = graph.branch(source, active)
    unchanged, add = graph.branch(add, has_context)
    remove, absent = graph.branch(existing, has_context)
    add = graph.run(add, INTERFACE, "AddMappingContext", self=subsystem, MappingContext=context,
                    Priority="2147483647", Options=MAPPING_OPTIONS)
    remove = graph.run(remove, INTERFACE, "RemoveMappingContext", self=subsystem,
                       MappingContext=context, Options=MAPPING_OPTIONS)
    return graph.join(unchanged, add, remove, absent)


def exit_hotkeys_active(graph):
    compact_reward = graph.value(MATH, "BooleanAND", A=graph.get("RglCanExit"), B=graph.get("RglCompact"))
    compact_reward = graph.value(MATH, "BooleanAND", A=compact_reward,
                                 B=graph.value(MATH, "Not_PreBool", A=graph.get("RglDeveloperKeys")))
    return graph.value(MATH, "BooleanAND", A=compact_reward,
                       B=graph.value(MATH, "Not_PreBool", A=graph.get("RglArmed")))


def context_scopes(graph):
    return {EXIT_CONTEXT: exit_hotkeys_active(graph)}


def build_actor():
    import unreal as u
    lib = u.BlueprintEditorLibrary
    path = FOLDER + "/" + ACTOR
    bp = lib.create_blueprint_asset_with_parent(path, u.Actor)
    assert bp, path
    ref, basic = lib.get_object_reference_type, lib.get_basic_type_by_name
    fields = {"RglDeveloperKeys": basic("bool"), "RglController": ref(u.PlayerController), "RglPawn": ref(u.Pawn),
              "RglChoice": basic("int"), "RglOptionLimit": basic("int"),
              "RglCanExit": basic("bool"), "RglArmed": basic("bool"),
              "RglConfirmShown": basic("bool"), "RglCardsShown": basic("bool"), "RglCompact": basic("bool")}
    fields.update({name: basic("bool") for name in REFRESH_FIELDS})
    function(bp, "RglMount", Controller=ref(u.PlayerController), Subject=ref(u.Pawn),
             AllowExit=basic("bool"), OptionCount=basic("int"), Compact=basic("bool"))
    # The subsystem is obtained through the PlayerController-specific getter.
    maintain = function(bp, "RglMaintain")
    lookup = subsystem_getter(maintain)
    fields["RglSubsystem"] = maintain.pin(lookup, "ReturnValue", True).get_pin_type()
    maintain.editor.remove_nodes([lookup])
    for name, kind in fields.items():
        assert lib.add_member_variable(bp, name, kind), name
    function(bp, "RglRelease")
    function(bp, "RglAuthorizeConfirmation")
    function(bp, "RglAuthorizeCards")
    function(bp, "RglConsumeRefresh")
    function(bp, "RglSyncRefreshSlots", **{name: basic("bool") for name in REFRESH_FIELDS})
    function(bp, "RglProcessCommand", Command=basic("int"))
    assert lib.compile_blueprint(bp)
    actor_class = lib.generated_class(bp)
    owner = actor_class.get_path_name()
    contexts = {name: u.load_asset(FOLDER + "/" + name).get_path_name() for name in CONTEXT_COMMANDS}

    mount = Graph(bp, "RglMount")
    entry = mount.entry()[0]
    controller, pawn = (entry, "Controller"), (entry, "Subject")
    source, _ = mount.possession(mount.entry(), controller, pawn)
    source = mount.set(source, "RglConfirmShown", "false")
    source = mount.set(source, "RglCardsShown", "false")
    source = mount.set(source, "RglArmed", "false")
    for name, data in (("RglController", controller), ("RglPawn", pawn), ("RglCanExit", (entry, "AllowExit")),
                       ("RglOptionLimit", (entry, "OptionCount")), ("RglCompact", (entry, "Compact"))):
        source = mount.set(source, name, data)
    mount.run(source, owner, "RglMaintain")

    maintain = Graph(bp, "RglMaintain")
    subsystem = maintain.get("RglSubsystem")
    controller, pawn = maintain.get("RglController"), maintain.get("RglPawn")
    source, _ = maintain.possession(maintain.entry(), controller, pawn)
    ready, attach = maintain.branch(source, maintain.valid(subsystem))
    lookup = subsystem_getter(maintain)
    maintain.wire(lookup, "PlayerController", controller)
    attach = maintain.set(attach, "RglSubsystem", (lookup, "ReturnValue"))
    attach, _ = maintain.branch(attach, maintain.valid(subsystem))
    attach = maintain.run(attach, "Actor", "EnableInput", PlayerController=controller)
    source = maintain.join(ready, attach)
    for name, active in context_scopes(maintain).items():
        source = sync_context(maintain, source, subsystem, contexts[name], active)

    release = Graph(bp, "RglRelease")
    source = release.set(release.entry(), "RglArmed", "false")
    source = release.set(source, "RglConfirmShown", "false")
    source = release.set(source, "RglCardsShown", "false")
    subsystem = release.get("RglSubsystem")
    remove, no_subsystem = release.branch(source, release.valid(subsystem))
    for context in contexts.values():
        has_context = release.value(INTERFACE, "HasMappingContext", self=subsystem, MappingContext=context)
        owned, absent = release.branch(remove, has_context)
        owned = release.run(owned, INTERFACE, "RemoveMappingContext", self=subsystem,
                            MappingContext=context, Options=MAPPING_OPTIONS)
        remove = release.join(owned, absent)
    source = release.set(release.join(remove, no_subsystem), "RglSubsystem")
    controller = release.get("RglController")
    disable, detached = release.branch(source, release.valid(controller))
    disable = release.run(disable, "Actor", "DisableInput", PlayerController=controller)
    release.set(release.set(release.join(disable, detached), "RglController"), "RglPawn")

    build_confirm_shown_graph(Graph(bp, "RglAuthorizeConfirmation"))
    cards = Graph(bp, "RglAuthorizeCards")
    cards.run(build_cards_shown_graph(cards), owner, "RglMaintain")
    build_consume_refresh_graph(Graph(bp, "RglConsumeRefresh"))
    build_command_graph(Graph(bp, "RglProcessCommand"))
    sync = Graph(bp, "RglSyncRefreshSlots")
    source = sync.entry()
    for name in REFRESH_FIELDS:
        source = sync.set(source, name, (sync.entry()[0], name))
    events = Graph(bp, "EventGraph")
    menu = [str(name) for name in events.editor.list_available_nodes([])]
    for action, _, command in COMMANDS:
        names = [name for name in menu if name.endswith("EnhancedActionEvents|" + action)]
        assert len(names) == 1, (action, names)
        node = events.editor.create_node_from_name(names[0], u.Vector2D(), [])
        source, _ = events.branch((node, "Started"), events.valid(events.get("RglSubsystem")))
        source, _ = events.possession(source, events.get("RglController"), events.get("RglPawn"))
        source, _ = events.branch(source, exit_hotkeys_active(events))
        # Home wins even if the manager has not sampled this frame yet.
        _, source = events.branch(source, events.value("PlayerController", "IsInputKeyDown",
                                                       self=events.get("RglController"), Key="Home"))
        events.run(source, owner, "RglProcessCommand", Command=str(command))
    end = lib.add_event_override(bp, "ReceiveEndPlay", u.IntPoint(0, 0))
    events.run((end, "then"), owner, "RglRelease")

    assert lib.compile_blueprint(bp)
    actor_class = lib.generated_class(bp)
    defaults = u.get_default_object(actor_class)
    defaults.set_editor_property("input_priority", 2147483647)
    defaults.set_editor_property("block_input", False)
    assert u.EditorAssetLibrary.save_loaded_asset(bp)
    return actor_class


def declare_manager(bp, actor_class):
    """Declare before the manager's first compile."""
    import unreal as u
    from ue_input import modal
    modal.declare(bp)
    lib = u.BlueprintEditorLibrary
    basic, ref = lib.get_basic_type_by_name, lib.get_object_reference_type
    for name, kind in {"RglInputActor": ref(actor_class), "RglInputController": ref(u.PlayerController),
                       "RglInputPawn": ref(u.Pawn), "RglInputChoice": basic("int"),
                       "RglInputOptionCount": basic("int"), "RglExitArmed": basic("bool"),
                       "RglInputCompact": basic("bool"), "RglInputStartCompact": basic("bool"),
                       "RglInputCanExit": basic("bool"), "RglInputActive": basic("bool"),
                       "RglInputBound": basic("bool")}.items():
        assert lib.add_member_variable(bp, name, kind), name
    function(bp, "RglInputOpen", AllowExit=basic("bool"))
    for name in ("RglInputClose", "RglInputPoll", "RglInputDropActor", "RglInputConfirmShown", "RglInputCardsShown",
                 "RglInputConsumeRefresh", "RglSyncShortcutOwner3745"):
        function(bp, name)


def build_manager(bp, actor_class, controller_field="RoundController3744", pawn_field="RoundPawn3744"):
    """Wire declared members after the manager's first compile."""
    import unreal as u
    from ue_input import modal
    modal.build(bp, actor_class)
    manager = u.BlueprintEditorLibrary.generated_class(bp).get_path_name()
    actor = actor_class.get_path_name()

    def sync_owner(graph, source, helper):
        return graph.run(source, SYSTEM, "SetBoolPropertyByName", Object=helper,
                         PropertyName="RglDeveloperKeys", Value=graph.get("DevExpanded3745"))

    # Home changes ownership synchronously. Both mapping contexts ignore
    # held keys until release, including an F2 held across a panel change.
    shortcuts = Graph(bp, "RglSyncShortcutOwner3745")
    helper = shortcuts.get("RglInputActor")
    source = shortcuts.set(shortcuts.entry(), "RglRestKeyUp3745", "false")
    source, _ = shortcuts.branch(source, shortcuts.valid(helper))
    source = sync_owner(shortcuts, source, helper)
    shortcuts.run(source, actor, "RglMaintain", self=helper)

    def sync_slots(graph, source, helper):
        used = {name: graph.get(director) for name, director in zip(REFRESH_FIELDS, DIRECTOR_REFRESH_FIELDS)}
        return graph.run(source, actor, "RglSyncRefreshSlots", self=helper, **used)

    drop = Graph(bp, "RglInputDropActor")
    source = drop.set(drop.entry(), "RglExitArmed", "false")
    pending, other = drop.branch(source, is_refresh(drop, drop.get("RglInputChoice")))
    source = drop.join(drop.set(pending, "RglInputChoice", "0"), other)
    helper = drop.get("RglInputActor")
    destroy, absent = drop.branch(source, drop.valid(helper))
    destroy = drop.run(destroy, actor, "RglRelease", self=helper)
    destroy = drop.run(destroy, "Actor", "K2_DestroyActor", self=helper)
    drop.set(drop.join(destroy, absent), "RglInputActor")

    close = Graph(bp, "RglInputClose")
    source = close.set(close.entry(), "RglInputActive", "false")
    source = close.run(source, manager, "RglPointerRelease")
    source = close.run(source, SYSTEM, "K2_ClearTimer", FunctionName="RglInputPoll")
    source = close.run(source, manager, "RglInputDropActor")
    source = close.set(source, "RglInputChoice", "0")
    source = close.set(source, "RglInputCompact", "false")
    source = close.set(source, "RglInputCanExit", "false")
    source = close.set(source, "RglInputBound", "false")
    source = close.set(source, "RglInputController")
    close.set(source, "RglInputPawn")

    open_prompt = Graph(bp, "RglInputOpen")
    source = open_prompt.run(open_prompt.entry(), manager, "RglInputClose")
    source = open_prompt.set(source, "RglInputCanExit", (open_prompt.entry()[0], "AllowExit"))
    source = open_prompt.set(source, "RglInputCompact", open_prompt.get("RglInputStartCompact"))
    source = open_prompt.set(source, "RglInputStartCompact", "false")
    source = open_prompt.set(source, "RglInputActive", "true")
    source = open_prompt.run(source, SYSTEM, "K2_SetTimer", FunctionName="RglInputPoll", Time="0.02",
                             bLooping="true", bMaxOncePerFrame="true")
    open_prompt.run(source, manager, "RglInputPoll")

    consume = Graph(bp, "RglInputConsumeRefresh")
    source, _ = consume.branch(consume.entry(), is_refresh(consume, consume.get("RglInputChoice")))
    source = consume.set(source, "RglInputChoice", "0")
    helper = consume.get("RglInputActor")
    source, _ = consume.branch(source, consume.valid(helper))
    source = sync_slots(consume, source, helper)
    consume.run(source, actor, "RglConsumeRefresh", self=helper)

    for receipt, required, authorize in (
            ("RglInputConfirmShown", "RglExitArmed", "RglAuthorizeConfirmation"),
            ("RglInputCardsShown", "RglInputCanExit", "RglAuthorizeCards")):
        visible = Graph(bp, receipt)
        source, _ = visible.branch(visible.entry(), visible.get("RglInputActive"))
        source, _ = visible.branch(source, visible.get(required))
        controller, pawn = visible.get(controller_field), visible.get(pawn_field)
        source, _ = visible.possession(source, controller, pawn)
        source, _ = visible.branch(source, visible.same(controller, visible.get("RglInputController")))
        source, _ = visible.branch(source, visible.same(pawn, visible.get("RglInputPawn")))
        helper = visible.get("RglInputActor")
        source, _ = visible.branch(source, visible.valid(helper))
        visible.run(source, actor, authorize, self=helper)

    poll = Graph(bp, "RglInputPoll")
    source, _ = poll.branch(poll.entry(), poll.get("RglInputActive"))
    controller, pawn = poll.get(controller_field), poll.get(pawn_field)
    source, lost = poll.possession(source, controller, pawn)
    known, bind = poll.branch(source, poll.get("RglInputBound"))
    known, new_pc = poll.branch(known, poll.same(controller, poll.get("RglInputController")))
    known, new_pawn = poll.branch(known, poll.same(pawn, poll.get("RglInputPawn")))
    lost = poll.run(poll.join(lost, new_pc, new_pawn), manager, "RglPointerRelease")
    poll.run(lost, manager, "RglInputDropActor")
    bind = poll.set(poll.set(bind, "RglInputController", controller), "RglInputPawn", pawn)
    bind = poll.set(bind, "RglInputBound", "true")
    helper = poll.get("RglInputActor")
    online = poll.run(poll.join(known, bind), manager, "RglPointerSync")
    read, mount = poll.branch(online, poll.valid(helper))
    read = sync_owner(poll, read, helper)
    read = poll.run(read, manager, "RglReadPanelCommand")
    read = poll.run(read, actor, "RglMaintain", self=helper)
    choice = poll.get("RglChoice", actor, helper)
    armed = poll.get("RglArmed", actor, helper)
    compact = poll.get("RglCompact", actor, helper)
    read = poll.set(poll.set(poll.set(read, "RglInputChoice", choice), "RglExitArmed", armed), "RglInputCompact", compact)
    command = poll.get("RglInputChoice")
    _, selected = poll.branch(read, poll.integer(command, "0"))
    _, selected = poll.branch(selected, is_refresh(poll, command))
    selected = poll.set(selected, "RglInputActive", "false")
    selected = poll.run(selected, SYSTEM, "K2_ClearTimer", FunctionName="RglInputPoll")
    poll.run(selected, manager, "RglInputDropActor")

    transform = poll.value(MATH, "MakeTransform")
    this = poll.actor_self()
    spawn = poll.call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=actor,
                      SpawnTransform=transform, CollisionHandlingOverride="AlwaysSpawn", Owner=this)
    deferred = spawn, "ReturnValue"
    mount, _ = poll.branch(poll.after(mount, spawn), poll.valid(deferred))
    finish = poll.call("GameplayStatics", "FinishSpawningActor", Actor=deferred, SpawnTransform=transform)
    place, failed = poll.branch(poll.after(mount, finish), poll.valid((finish, "ReturnValue")))
    poll.run(failed, "Actor", "K2_DestroyActor", self=deferred)
    place = poll.run(place, SYSTEM, "SetObjectPropertyByName", Object=this, PropertyName="RglInputActor",
                     Value=(finish, "ReturnValue"))
    place, _ = poll.branch(place, poll.valid(helper))
    place = sync_owner(poll, place, helper)
    place = sync_slots(poll, place, helper)
    count = poll.get("RglInputOptionCount")
    limit = poll.value(MATH, "Clamp", Value=count, Min="1", Max="3")
    limit = poll.value(MATH, "SelectInt", A="3", B=limit, bPickA=poll.integer(count, "0"))
    poll.run(place, actor, "RglMount", self=helper, Controller=controller, Subject=pawn,
             AllowExit=poll.get("RglInputCanExit"), OptionCount=limit, Compact=poll.get("RglInputCompact"))


if __name__ == "__main__":
    build_input()

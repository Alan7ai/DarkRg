"""Own the local viewport only while a Roguelike modal is on screen."""
from ue_input.author_input import Graph, function, SYSTEM, MATH

PC = '/Script/Engine.PlayerController'
WIDGET = '/Script/UMG.Widget'
LIB = '/Script/UMG.WidgetBlueprintLibrary'
WBP = '/Game/DNDLocal/LowerFloor/WBP_DNDRglikeChoices'


def declare(bp):
    import unreal as u
    lib = u.BlueprintEditorLibrary
    boolean = lib.get_basic_type_by_name('bool')
    assert lib.add_member_variable(bp, 'RglPointerController', lib.get_object_reference_type(u.PlayerController))
    for name in ('RglPointerOwned', 'RglPointerPriorCursor'):
        assert lib.add_member_variable(bp, name, boolean)
    for name in ('RglPointerRelease', 'RglPointerSync', 'RglReadPanelCommand'):
        function(bp, name)


def cursor(graph, row, controller, show):
    node = graph.editor.add_set_member_variable_node('bShowMouseCursor', PC)
    graph.wire(node, 'self', controller)
    graph.wire(node, 'bShowMouseCursor', show)
    return graph.after(row, node)


def build(bp, helper_class):
    import unreal as u
    lib = u.BlueprintEditorLibrary
    api = lib.generated_class(bp).get_path_name()
    widget_api = lib.generated_class(u.EditorAssetLibrary.load_asset(WBP)).get_path_name()
    actor_api = helper_class.get_path_name()

    # A submitted card may spend one director tick waiting for confirmation.
    # Releasing the input actor does not release the viewport until Dismiss.
    release = Graph(bp, 'RglPointerRelease')
    row, _ = release.branch(release.entry(), release.get('RglPointerOwned'))
    origin = release.get('RglPointerController')
    row, gone = release.branch(row, release.valid(origin))
    row, remote = release.branch(row, release.value('Controller','IsLocalPlayerController',self=origin))
    row = release.run(row, LIB, 'SetInputMode_GameOnly', PlayerController=origin, bFlushInput='true')
    row = cursor(release, row, origin, release.get('RglPointerPriorCursor'))
    # Local possession can be reassigned before the old actor's end event.
    # Undo the shared viewport ignore flag through the replacement local PC.
    current = release.value('GameplayStatics','GetPlayerController',PlayerIndex='0')
    # A rebind can briefly leave the viewport without a local controller.
    # Keep the release pending until the next close/sync actually reaches one.
    fallback, _ = release.branch(release.join(gone,remote), release.valid(current))
    fallback, _ = release.branch(fallback, release.value('Controller','IsLocalPlayerController',self=current))
    fallback = release.run(fallback, LIB, 'SetInputMode_GameOnly', PlayerController=current, bFlushInput='true')
    restored = release.set(release.join(row, fallback), 'RglPointerOwned', 'false')
    release.set(restored, 'RglPointerController')

    sync = Graph(bp, 'RglPointerSync')
    controller, view = sync.get('RglInputController'), sync.get('RglView3745')
    hidden = []
    row = sync.entry()
    for test in (sync.get('RglInputActive'), sync.valid(view), sync.valid(controller),
                 sync.get('RglModalOpen', widget_api, view),
                 sync.value(WIDGET, 'IsInViewport', self=view),
                 sync.same(controller, sync.get('RoundController3744')),
                 sync.value('Controller','IsLocalPlayerController',self=controller),
                 sync.same(controller, sync.value(WIDGET,'GetOwningPlayer',self=view))):
        row, skipped = sync.branch(row, test)
        hidden.append(skipped)
    sync.run(sync.join(*hidden), api, 'RglPointerRelease')
    owned, start = sync.branch(row, sync.get('RglPointerOwned'))
    same, changed = sync.branch(owned, sync.same(controller, sync.get('RglPointerController')))
    start = sync.join(start, sync.run(changed,api,'RglPointerRelease'))
    start = sync.set(start, 'RglPointerController', controller)
    start = sync.set(start, 'RglPointerPriorCursor', sync.get('bShowMouseCursor', PC, controller))
    start = sync.set(start, 'RglPointerOwned', 'true')
    # The backdrop and card buttons are not keyboard-focusable. Recover from
    # a focus change without flushing or reacquiring the mouse every poll.
    _, repair = sync.branch(same, sync.value(WIDGET, 'HasUserFocus', self=view, PlayerController=controller))
    sync.run(repair, WIDGET, 'SetUserFocus', self=view, PlayerController=controller)
    start = sync.run(start, LIB, 'SetInputMode_UIOnlyEx', PlayerController=controller,
                     InWidgetToFocus=view, InMouseLockMode='DoNotLock', bFlushInput='true')
    cursor(sync, start, controller, 'true')

    read = Graph(bp, 'RglReadPanelCommand')
    view, helper = read.get('RglView3745'), read.get('RglInputActor')
    cmd = read.get('RglPanelCommand', widget_api, view)
    page = read.get('RglPanelPage', widget_api, view)
    row, _ = read.branch(read.entry(), read.valid(view))
    row, _ = read.branch(row, read.value(MATH,'Greater_IntInt', A=cmd, B='0'))
    bad = []
    for test in (read.get('RglInputActive'), read.valid(helper), read.get('RglModalOpen',widget_api,view)):
        row, invalid = read.branch(row, test)
        bad.append(invalid)
    reward, room = read.branch(row, read.get('RglInputCanExit'))
    confirm, cards = read.branch(reward, read.get('RglExitArmed'))
    compact, cards = read.branch(cards, read.get('RglInputCompact'))
    bad.append(compact)
    valid = []
    for expected, src in ((1,room),(2,cards),(3,confirm)):
        okay, stale = read.branch(src, read.integer(page,str(expected)))
        valid.append(okay)
        bad.append(stale)
    # Preserve the command gate for current card count, refresh entitlement,
    # confirmation and prior consumption. Never manipulate rewards from UMG.
    used = read.run(read.join(*valid), actor_api, 'RglProcessCommand', self=helper, Command=cmd)
    read.run(read.join(used,*bad), SYSTEM, 'SetIntPropertyByName', Object=view,
             PropertyName='RglPanelCommand', Value='0')

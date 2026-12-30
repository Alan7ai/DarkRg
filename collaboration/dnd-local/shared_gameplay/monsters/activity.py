"""Shared authoring step for the two range manager loops. No runtime imports."""

_GUARD = '''def unfocused_distance_candidate(src,ai_controller):
    # The outer scan already validated the player and this AI. Only the native
    # controller may acquire or release a target. Leave the near branch alone.
    focus=pure(AI,"GetFocusActor",self=ai_controller)
    _,candidate=branch(src,math("EqualEqual_ObjectObject",A=focus,B=player))
    return candidate

'''

_CONTROLLER = 'process,near=split_range(process,pure("Actor","K2_GetActorLocation",self=pawn))\n'
_RATE = 'each,_=split_range(each,pure("Actor","K2_GetActorLocation",self=rate_pawn))\n'


def wire_activity(script: str) -> str:
    """Let normal ownership reconciliation restore the player-focused monster."""
    anchors = ("def collect_sight(src,actor):\n", _CONTROLLER, _RATE)
    if "unfocused_distance_candidate" in script or any(script.count(a) != 1 for a in anchors):
        raise ValueError("Unexpected or already wired monster range manager")
    script = script.replace(anchors[0], _GUARD + anchors[0])
    script = script.replace(_CONTROLLER, _CONTROLLER +
                            "process=unfocused_distance_candidate(process,controller)\n")
    return script.replace(_RATE, _RATE + "each=unfocused_distance_candidate(each,ai)\n")

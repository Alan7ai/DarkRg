"""Exercise the same branch graph authored into the UE input actor."""
import unittest

from author_input import (COMMANDS, EXIT_CONTEXT, INPUT_ASSETS, REFRESH_FIELDS,
                          build_cards_shown_graph, build_command_graph, build_confirm_shown_graph,
                          build_consume_refresh_graph,
                          context_scopes)


class CommandFixture:
    def __init__(self, option_count, allow_exit, compact=False, used=(False, False, False)):
        self.state = {"RglDeveloperKeys": False, "RglChoice": 0, "RglArmed": False, "RglCanExit": allow_exit,
                      "RglConfirmShown": False, "RglCardsShown": False,
                      "RglOptionLimit": option_count, "RglCompact": compact}
        self.state.update(zip(REFRESH_FIELDS, used, strict=True))
        self.links = {}
        self.command = 0
        self.graph = "entry"
        build_command_graph(self)
        self.graph = "confirm"
        build_confirm_shown_graph(self)
        self.graph = "cards"
        build_cards_shown_graph(self)
        self.graph = "consume"
        build_consume_refresh_graph(self)
        self.scopes = context_scopes(self)

    def entry(self):
        return self.graph, "then"

    def get(self, name):
        return lambda: self.state[name]

    def data(self, value):
        if value == ("entry", "Command"):
            return self.command
        if callable(value):
            return value()
        if value in ("true", "false"):
            return value == "true"
        return int(value)

    def integer(self, a, b):
        return lambda: self.data(a) == self.data(b)

    def attach(self, source, operation):
        assert source not in self.links
        node = len(self.links)
        self.links[source] = lambda: (node, operation())
        return node

    def branch(self, source, condition):
        node = self.attach(source, lambda: "then" if self.data(condition) else "else")
        return (node, "then"), (node, "else")

    def value(self, owner, method, A, B=None):
        assert owner == "KismetMathLibrary"
        if method == "Not_PreBool":
            return lambda: not self.data(A)
        if method == "BooleanAND":
            return lambda: self.data(A) and self.data(B)
        if method == "BooleanOR":
            return lambda: self.data(A) or self.data(B)
        comparisons = {"Greater_IntInt": int.__gt__, "LessEqual_IntInt": int.__le__}
        return lambda: comparisons[method](self.data(A), self.data(B))

    def set(self, source, name, data):
        def apply():
            self.state[name] = self.data(data)
            return "then"
        return self.attach(source, apply), "then"

    def press(self, command):
        self.command = command
        self.run("entry")
        return self.state["RglChoice"], self.state["RglArmed"]

    def confirm_shown(self):
        self.run("confirm")

    def cards_shown(self):
        self.run("cards")

    def consume_refresh(self, used=None):
        choice = self.state["RglChoice"]
        if 7 <= choice <= 9:
            if used is None:
                self.state[REFRESH_FIELDS[choice - 7]] = True
            else:
                self.state.update(zip(REFRESH_FIELDS, used, strict=True))
        self.run("consume")

    def active_contexts(self):
        return {name for name, condition in self.scopes.items() if self.data(condition)}

    def run(self, entry):
        flow = entry, "then"
        while flow in self.links:
            flow = self.links[flow]()


class PromptCommandTests(unittest.TestCase):
    def test_exact_physical_keys(self):
        self.assertEqual([(key, command) for _, key, command in COMMANDS],
                         [("F2", 4), ("BackSpace", 5), ("F1", 6)])
        self.assertEqual(INPUT_ASSETS, ("IA_DNDRglPromptExit", "IA_DNDRglPromptCancel",
                                       "IA_DNDRglPromptCompact", EXIT_CONTEXT))

    def test_player_shortcuts_retain_compact_reward_and_victory(self):
        for count in (1, 3):
            prompt = CommandFixture(option_count=count, allow_exit=True, compact=True)
            self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
            prompt.state["RglDeveloperKeys"] = True
            self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
            prompt.state["RglDeveloperKeys"] = False
            self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
            self.assertEqual(prompt.press(4), (0, True))
            self.assertFalse(prompt.active_contexts())

    def test_missing_options_and_room_exit_are_rejected(self):
        prompt = CommandFixture(option_count=1, allow_exit=False)
        for command in (-1, 0, 2, 3, 4, 5, 6, 18):
            self.assertEqual(prompt.press(command), (0, False))
        self.assertFalse(prompt.state["RglCompact"])
        self.assertEqual(prompt.press(1), (1, False))

    def test_select_only_once(self):
        for option in range(1, 4):
            with self.subTest(option=option):
                prompt = CommandFixture(option_count=3, allow_exit=True)
                prompt.cards_shown()
                self.assertEqual(prompt.press(option), (option, False))
                for command in (4, 4, 2, 5):
                    self.assertEqual(prompt.press(command), (option, False))

    def test_exit_is_separate_from_card_selection(self):
        prompt = CommandFixture(option_count=3, allow_exit=True)
        self.assertEqual(prompt.press(4), (0, True))
        self.assertEqual(prompt.press(2), (0, True))
        self.assertEqual(prompt.press(5), (0, False))
        prompt.cards_shown()
        self.assertEqual(prompt.press(2), (2, False))

    def test_exit_waits_for_display_receipt_and_new_edge(self):
        prompt = CommandFixture(option_count=3, allow_exit=True)
        prompt.confirm_shown()
        self.assertFalse(prompt.state["RglConfirmShown"])
        self.assertEqual(prompt.press(4), (0, True))
        self.assertEqual(prompt.press(4), (0, True))
        prompt.confirm_shown()
        self.assertEqual(prompt.state["RglChoice"], 0)
        self.assertEqual(prompt.press(4), (4, False))
        self.assertFalse(prompt.state["RglConfirmShown"])
        prompt.confirm_shown()
        self.assertFalse(prompt.state["RglConfirmShown"])
        self.assertEqual(prompt.press(4), (4, False))

    def test_cancel_discards_authorization_and_requires_a_new_receipt(self):
        prompt = CommandFixture(option_count=3, allow_exit=True)
        self.assertEqual(prompt.press(4), (0, True))
        prompt.confirm_shown()
        self.assertTrue(prompt.state["RglConfirmShown"])
        self.assertEqual(prompt.press(5), (0, False))
        self.assertFalse(prompt.state["RglConfirmShown"])
        self.assertEqual(prompt.press(4), (0, True))
        self.assertEqual(prompt.press(4), (0, True))
        prompt.confirm_shown()
        self.assertEqual(prompt.press(4), (4, False))
        self.assertEqual(prompt.press(3), (4, False))

    def test_compact_reward_blocks_cards_and_keeps_exit_controls(self):
        prompt = CommandFixture(option_count=3, allow_exit=True)
        self.assertFalse(prompt.state["RglCompact"])
        self.assertEqual(prompt.press(6), (0, False))
        self.assertTrue(prompt.state["RglCompact"])
        for card in range(1, 4):
            self.assertEqual(prompt.press(card), (0, False))
        self.assertEqual(prompt.press(4), (0, True))
        self.assertEqual(prompt.press(6), (0, True))
        self.assertTrue(prompt.state["RglCompact"])
        self.assertEqual(prompt.press(5), (0, False))
        self.assertTrue(prompt.state["RglCompact"])
        self.assertEqual(prompt.press(6), (0, False))
        self.assertFalse(prompt.state["RglCompact"])
        prompt.cards_shown()
        self.assertEqual(prompt.press(3), (3, False))

    def test_refresh_dispatch_requires_a_full_reward_page(self):
        for option_count, allow_exit in ((3, False), (1, True), (2, True)):
            with self.subTest(option_count=option_count, allow_exit=allow_exit):
                prompt = CommandFixture(option_count, allow_exit)
                prompt.cards_shown()
                self.assertEqual(prompt.active_contexts(), set())
                for refresh in (7, 8, 9):
                    self.assertEqual(prompt.press(refresh), (0, False))

    def test_exit_context_only_applies_to_an_unarmed_compact_reward(self):
        prompt = CommandFixture(3, True, compact=True)
        self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
        for command in (1, 2, 3, 7, 8, 9):
            self.assertEqual(prompt.press(command), (0, False))
        self.assertEqual(prompt.press(4), (0, True))
        self.assertEqual(prompt.active_contexts(), set())
        prompt.confirm_shown()
        self.assertEqual(prompt.press(5), (0, False))
        self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
        self.assertEqual(prompt.press(6), (0, False))
        self.assertEqual(prompt.active_contexts(), set())
        prompt.cards_shown()
        self.assertEqual(prompt.active_contexts(), set())
        self.assertEqual(prompt.press(4), (0, True))
        self.assertEqual(prompt.active_contexts(), set())
        prompt.confirm_shown()
        for command in (1, 2, 3, 6, 7, 8, 9):
            self.assertEqual(prompt.press(command), (0, True))
        self.assertEqual(prompt.press(5), (0, False))
        self.assertEqual(prompt.active_contexts(), set())
        prompt.cards_shown()
        self.assertEqual(prompt.active_contexts(), set())
        self.assertEqual(prompt.press(6), (0, False))
        self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})

    def test_refresh_receipt_leaves_the_same_prompt_open_without_replaying_other_keys(self):
        prompt = CommandFixture(3, True)
        prompt.cards_shown()
        for command in (7, 8, 9):
            self.assertEqual(prompt.press(command), (command, False))
            for blocked in (1, 4, 5, 6, command):
                self.assertEqual(prompt.press(blocked), (command, False))
            prompt.consume_refresh()
            self.assertEqual(prompt.state["RglChoice"], 0)
            self.assertEqual(prompt.press(command), (0, False))
            self.assertEqual(prompt.active_contexts(), set())
        self.assertEqual(prompt.press(2), (2, False))
        prompt.consume_refresh()
        self.assertEqual(prompt.state["RglChoice"], 2)

    def test_spent_slot_does_not_block_a_following_exit_or_card(self):
        for command in (7, 8, 9):
            for next_command, expected in ((4, (0, True)), (2, (2, False))):
                with self.subTest(command=command, next_command=next_command):
                    prompt = CommandFixture(3, True)
                    prompt.cards_shown()
                    self.assertEqual(prompt.press(command), (command, False))
                    prompt.consume_refresh()
                    self.assertEqual(prompt.press(command), (0, False))
                    self.assertEqual(prompt.press(next_command), expected)

    def test_reopen_restores_spent_slots_and_new_stage_clears_them(self):
        used = (True, False, True)
        reopened = CommandFixture(3, True, compact=True, used=used)
        reopened.press(6)
        reopened.cards_shown()
        self.assertEqual(reopened.press(7), (0, False))
        self.assertEqual(reopened.press(9), (0, False))
        self.assertEqual(reopened.press(8), (8, False))
        reopened.consume_refresh(used=used)
        self.assertEqual(reopened.press(8), (8, False))
        reopened.consume_refresh(used=(True, True, True))
        self.assertEqual(reopened.press(8), (0, False))
        next_stage = CommandFixture(3, True)
        next_stage.cards_shown()
        self.assertEqual(next_stage.press(7), (7, False))

    def test_end_and_cancel_require_a_new_full_page_receipt(self):
        for transition in ("end", "cancel"):
            for command in (1, 7):
                with self.subTest(transition=transition, command=command):
                    prompt = CommandFixture(3, True)
                    prompt.cards_shown()
                    if transition == "end":
                        prompt.press(6)
                        prompt.cards_shown()
                        self.assertFalse(prompt.state["RglCardsShown"])
                        prompt.press(6)
                    else:
                        prompt.press(4)
                        prompt.confirm_shown()
                        prompt.cards_shown()
                        self.assertFalse(prompt.state["RglCardsShown"])
                        prompt.press(5)
                    self.assertEqual(prompt.press(command), (0, False))
                    prompt.cards_shown()
                    self.assertEqual(prompt.state["RglChoice"], 0)
                    self.assertEqual(prompt.press(command), (command, False))

    def test_replacement_actor_starts_unacknowledged_and_room_selection_stays_immediate(self):
        old = CommandFixture(3, True)
        old.cards_shown()
        self.assertTrue(old.state["RglCardsShown"])
        replacement = CommandFixture(3, True)
        self.assertEqual(replacement.press(1), (0, False))
        self.assertEqual(replacement.press(7), (0, False))
        replacement.cards_shown()
        self.assertEqual(replacement.press(1), (1, False))
        room = CommandFixture(3, False)
        self.assertEqual(room.press(1), (1, False))


if __name__ == "__main__":
    unittest.main()

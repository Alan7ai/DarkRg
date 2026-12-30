"""Run the authored director and gear graphs without Unreal or player files."""

from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys
import unittest

from graph_runtime import GraphRuntime, as_bool

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ue"))
from presentation import thumbnail_index, build_index, bonus_steps
THUMBS = thumbnail_index()
BUILDS = build_index()
sys.path.insert(0, str(ROOT / "ue_input"))
from author_input import COMMANDS, EXIT_CONTEXT
from test_author_input import CommandFixture

sys.path.insert(0, str(ROOT / "ue_ui"))
from test_author_ui import GraphRecorder, mock_authoring

SCHEMA = json.loads((ROOT / "core/format.json").read_text(encoding="utf8"))
KEYS = {key: command for _, key, command in COMMANDS}
REQUEST = "DNDRglGearReq3745_"
RECEIPT = "DNDRglGearAck3745_"
SETUP, SELECT, STREAM, FIGHT, REWARD, CLAIM, RETIRE, EXTRACT, FAULT = range(1, 10)
REST, VICTORY = 10, 11
REST_STAGES = (3, 6, 9, 12)


@lru_cache(maxsize=4)
def decks(legacy=False, tier=1):
    """Use the real deck planner and flattening, with disposable identities."""
    script = """
    const plan = require('./core/plan.cjs');
    const data = [1, 2].map(generation => {
        const digit = String(generation);
        const identity = {matchKey: digit.repeat(32), generation, planDigest: digit.repeat(64)};
        const deck = plan.buildDeck({seed: 'director-test-' + digit, identity, tier:Number(process.argv[2])});
        if (process.argv[1] !== 'legacy') {
            const events = plan.deckEvents(deck);
            return {identity, events, stages: plan.readDeck(events).stages};
        }
        const {createHash} = require('node:crypto');
        const {candidatesFor} = require('./gear_pool/consumables.cjs');
        const {header, room, reward, stage: fields} = plan.format;
        const row = (keys, record) => keys.map(key => String(record[key]));
        deck.magic = 'DNDRGL3745.2';
        for (const stage of deck.stages) {
            stage.rerolls = stage.rerolls.slice(0, 3);
            if (stage.kind === 'choice') {
                stage.kind = 'boss';
                stage.rooms = [{...stage.rooms[2], boon: '', boonLabel: '', boonText: ''}];
            }
        }
        const [initial, replacement] = candidatesFor([2]);
        deck.stages[0].rewards[2] = initial.card;
        deck.stages[0].rerolls[2] = replacement.card;
        deck.deckDigest = createHash('sha256').update(JSON.stringify(deck.stages)).digest('hex');
        const events = row(header, {...deck, stages: deck.stages.length});
        for (const stage of deck.stages) {
            events.push(...row(fields, stage), ...stage.rooms.flatMap(card => row(room, card)));
            events.push(...Array((3 - stage.rooms.length) * room.length).fill(''));
            events.push(...[...stage.rewards, ...stage.rerolls].flatMap(card => row(reward, card)));
            if (stage.index === 15) events.push(...Array(6 * reward.length).fill(''));
        }
        return {identity, events, stages: plan.readDeck(events).stages};
    });
    process.stdout.write(JSON.stringify(data));
    """
    result = subprocess.run(["node", "-e", script, "legacy" if legacy else "current", str(tier)], cwd=ROOT, check=True,
                            encoding="utf8", stdout=subprocess.PIPE, timeout=30)
    return json.loads(result.stdout)


def no_effect(**_args):
    pass


class WidgetFixture:
    def __init__(self):
        self.author, _ = mock_authoring()
        self.controls = {}
        self.captions = {}
        self.variables = {f"OptionCard{i}": f"Slot{i}" for i in (1, 2, 3)}
        self.variables.update({f"{field}{i}": f"{field}{i}" for i in (1, 2, 3)
                               for field in ("RoomPreview", "Title", "RerollReady", "RerollUsed", "RerollPanel")})
        self.variables["ChoicesPanelSize"] = "ChoicesPanelSize"

    @property
    def panels(self):
        return tuple(panel for panel in self.author.CONTAINERS if self.controls.get(panel))

    def callback(self, name):
        def invoke(**args):
            graph = GraphRecorder.definitions[name]
            graph.variables = self.variables
            graph.controls = self.controls
            graph.captions = self.captions
            graph.loaded.clear()
            parameters = self.author.FUNCTIONS[name]
            graph.execute(graph.start, {field: as_bool(args[field]) if kind == "bool" else args[field]
                                        for field, kind in parameters})
        return invoke


class Director(GraphRuntime):
    def __init__(self, deck=None, my_round=None, *, simulate_floor=True):
        super().__init__(SCHEMA)
        if simulate_floor:
            self.after_save = self.floor_reply
        self.deck = deck if deck is not None else decks()[1]
        self.my_round = my_round if my_round is not None else decks()[1]
        self.slots[SCHEMA["name"]] = list(self.deck["events"])
        self.prompt = None
        self.trait_result = True
        self.lodge_visible = False
        self.smuggler_can_open = True
        self.rest_advance_pending = False
        self.env.update(rgl_previews=THUMBS, rgl_builds=BUILDS, rgl_bonus_steps=bonus_steps())
        self.callbacks.update(
            RglInputOpen=self.open_input, RglInputClose=self.close_input,
            RglInputConfirmShown=self.confirm_input_shown,
            RglInputCardsShown=self.input_cards_shown,
            RglInputConsumeRefresh=self.consume_refresh,
            RglPointerSync=no_effect,
            RglCaptureInitialRoom=lambda **_: self.set("RglRoomAdoptedInitial", True),
            RglPrepareHold3745=no_effect,
            RglReviewHealth3745=no_effect,
            ResetRglDevFatal3745=no_effect,
            RglSyncFatal3745=no_effect, RglClearFatal3745=no_effect,
            RglShowLodge3745=self.show_lodge, RglHideLodge3745=self.hide_lodge,
            RglResetShopObservation3745=no_effect, RglObserveShop3745=no_effect,
            RglBindShelf3745=lambda: self.set("RglShopBound3745", True),
            RglRestoreShelf3745=lambda: self.set("RglShopBound3745", False),
            RglOpenSmuggler3745=self.open_smuggler, RglCloseSmuggler3745=self.close_smuggler,
            RglRestInput3745=self.poll_rest_input,
            RglEnterHold3745=lambda **_: self.set("RglOnHold3745", True),
            RglReleaseRoomMovement=no_effect,
            RglRequestRoom=self.request_room, RglCloseRoom=self.close_room, RglTickRoom=no_effect,
            RglInspectReadyRoom=no_effect,
            ResetRglNav3745=lambda: self.set("RglNavResult3745", ""),
            SampleRglNav3745=no_effect,
            ApplyRglTrait3745=self.apply_trait,
            AuditRglTraits3745=lambda: self.set("RglTraitAuditPassed3745", True),
            ClearRglTraits3745=no_effect, EndRGLCombat=no_effect,
            SealRGLCombat=lambda Token: self.set('RglCombatSealed', Token == self.state["RglCombatToken"]
                                               and self.state["RglCombatCleared"]),
            RequestRglExit3745=self.request_exit,
            FailRglExit3745=lambda: self.set("RglExitStatus3745", 4),
            ResolveRglExitTimeout3745=lambda: self.set("RglExitStatus3745", 4),
        )
        inputs = {
            "bool": ("PlanReady", "EndingRound3744", "AbandonStairAccepted3745", "RglRoomReady",
                     "RglRoomUsedStartBackup", "RglRoomUsedEarlyStart",
                     "RglRoomAdoptedInitial", "RglRoomStillLive", "RglOnHold3745", "RglCombatBossBound", "RglCombatBossDead",
                     "RglCombatCleared", "RglCombatSealed", "RglTraitRemovalPending3745",
                     "RglExitArmed", "RglInputCompact", "RglInputStartCompact", "RglTraitApplied3745",
                     "RglTraitAuditPassed3745", "RglSmugglerReady3745", "RglRestContinue3745", "RglShopBound3745"),
            "real": ("RglCombatFaultSince",),
            "int": ("RglCombatDead", "RglCombatObserved", "RglCombatPending", "RglCombatRequired", "RglRoomState",
                    "RglCombatRecovered",
                    "RglInputChoice", "RglInputOptionCount", "RglExitStatus3745"),
            "string": ("PlanMatch", "PlanDigest", "PlanGeneration", "RglCombatToken", "RglRoomToken", "RglNavResult3745",
                       "RglRoomFailure", "RglRoomCaptureFailure", "RglCombatFault", "RglCombatFaultCandidate"),
            "object": ("HealthTask3744", "RoundController3744", "RoundPawn3744", "RglHoldFloor3745",
                       "RglHoldLocation3745", "RglHoldRotation3745"),
            "array": ("RglTraitIds3745",),
        }
        for kind, names in inputs.items():
            for name in names:
                self.declare(self.manager, name, kind)
        identity = self.my_round["identity"]
        self.state.update(PlanReady=True, PlanMatch=identity["matchKey"], PlanDigest=identity["planDigest"],
                          PlanGeneration=str(identity["generation"]), HealthTask3744=object(),
                          RoundController3744=self.controller, RoundPawn3744=self.player,
                          RglHoldFloor3745=object(), RglHoldLocation3745=(0, 0, 0),
                          RglHoldRotation3745=(0, 0, 0))
        for file in ("ue/run_fields.py", "ue_gear/members.py", "ue_gear/graphs.py", "ue/director.py"):
            self.load(ROOT / file)

    def get_field(self, name):
        return self.state[f"Rgl{name}3745"]

    def apply_trait(self, TraitId, ClaimId):
        if self.trait_result:
            self.state["RglTraitIds3745"].append(TraitId)
        self.set("RglTraitApplied3745", self.trait_result)

    def direct(self, procedure):
        self.run(f"Rgl{procedure}3745")

    @property
    def stage(self):
        return self.get_field("Stage")

    @property
    def phase(self):
        return self.get_field("Phase")

    @property
    def stage_plan(self):
        return self.my_round["stages"][self.stage - 1]

    @property
    def history(self):
        return [tuple(row.split("|", 3)[:3]) for row in self.get_field("History")]

    def calls(self, name):
        return [args for called, args in self.effects if name == called]

    @property
    def curtain(self):
        # The selection page and load request both reassert the same cover.
        states = [as_bool(args["Visible"]) for args in self.calls("SetHoldCurtain")]
        return [value for i, value in enumerate(states) if not i or states[i-1] != value]

    def refresh_bits(self):
        return tuple(as_bool(self.get_field("Refreshed" + str(i))) for i in (1, 2, 3))

    def open_input(self, AllowExit):
        compact = as_bool(self.state["RglInputStartCompact"]) and as_bool(AllowExit)
        self.prompt = CommandFixture(self.state["RglInputOptionCount"], as_bool(AllowExit), compact=compact,
                                     used=self.refresh_bits())
        self.state.update(RglInputCompact=compact, RglInputStartCompact=False)

    def consume_refresh(self):
        assert self.prompt is not None
        self.prompt.consume_refresh(used=self.refresh_bits())
        self.state["RglInputChoice"] = self.prompt.state["RglChoice"]

    def close_input(self):
        self.prompt = None
        self.state.update(RglInputChoice=0, RglExitArmed=False, RglInputCompact=False)

    def confirm_input_shown(self):
        if self.prompt is not None:
            self.prompt.confirm_shown()

    def input_cards_shown(self):
        if self.prompt is not None:
            assert not as_bool(self.get_field("Compact"))
            assert not as_bool(self.get_field("ExitPrompt"))
            assert int(self.get_field("Phase")) in (REWARD, VICTORY)
            self.prompt.cards_shown()

    def press(self, key):
        if self.phase == REST:
            if key == "F1":
                self.rest_advance_pending = True
            return
        if key not in KEYS or self.prompt is None:
            return
        if EXIT_CONTEXT in self.prompt.active_contexts():
            self.command(KEYS[key])
        elif self.phase in (REWARD, VICTORY):
            # A modal receives these keys through its UMG keyboard focus.
            if as_bool(self.get_field("ExitPrompt")):
                if key in ("F2", "BackSpace"):
                    self.command(KEYS[key])
            elif not as_bool(self.get_field("Compact")) and key in ("F2", "F1"):
                self.command(KEYS[key])

    def command(self, command):
        if self.prompt is not None:
            choice, armed = self.prompt.press(command)
            self.state.update(RglInputChoice=choice, RglExitArmed=armed,
                              RglInputCompact=self.prompt.state["RglCompact"])

    def floor_reply(self, slot, rows):
        if slot.startswith("DNDRglFloorReq3745_"):
            assert len(rows) == 9 and rows[0] == "DND3745.RglFloor.Request.1"
            base = 3021 if self.stage_plan.get("tier", 1) > 1 else 2021
            band = str(base + (int(rows[4])-1)//5)
            self.slots["DNDRglFloorAck3745_" + rows[1]] = [
                "DND3745.RglFloor.Receipt.1", *rows[1:], band]

    def request_room(self, Token, **_args):
        self.state.update(RglRoomToken=Token, RglRoomState=1, RglRoomReady=False, RglCombatToken="",
                          RglCombatSealed=False, RglCombatFault="",
                          RglCombatCleared=False, RglCombatBossDead=False, RglCombatBossBound=False)

    def close_room(self, Token):
        assert Token == self.state["RglRoomToken"]
        self.state.update(RglRoomState=3, RglRoomReady=False)

    def show_lodge(self):
        self.lodge_visible = True

    def hide_lodge(self):
        self.lodge_visible = False
        self.rest_advance_pending = False

    def open_smuggler(self):
        self.set("RglSmugglerReady3745", self.smuggler_can_open)

    def close_smuggler(self):
        self.set("RglSmugglerReady3745", False)

    def poll_rest_input(self):
        self.set("RglRestContinue3745", self.rest_advance_pending)
        self.rest_advance_pending = False

    def request_exit(self, **_args):
        self.set("RglExitStatus3745", 1)
        self.timers.add("PollRglExit3745")

    def tick(self, seconds=0.1, times=1):
        for _ in range(times):
            self.time += seconds
            for timer in ("RglBoot3745", "RglPollGear3745", "RglDispatch3745"):
                if timer in self.timers:
                    self.run(timer)

    def boot(self):
        self.direct("Boot")
        self.tick()

    def land(self, token=None):
        self.state.update(RglRoomState=6, RglRoomReady=True, RglRoomStillLive=True,
                          RglCombatToken=self.state["RglRoomToken"] if token is None else token,
                          RglCombatObserved=7, RglCombatRequired=5, RglCombatDead=0, RglCombatPending=0)
        self.tick()
        if self.phase == STREAM:
            assert self.curtain[-1] and as_bool(self.get_field("ArrivalSeen"))
            self.tick()

    def fight(self, command=1):
        if self.stage_plan["kind"] == "boss":
            assert self.prompt is None and not as_bool(self.get_field("CardsOpen"))
        else:
            self.command(command)
        self.tick()
        self.land()

    def defeat(self, boss_dead=True):
        self.state.update(RglCombatCleared=True, RglCombatDead=5, RglCombatBossDead=boss_dead)
        self.tick()

    def reward(self, option=1):
        if self.prompt and as_bool(self.get_field("Compact")) and not as_bool(self.get_field("ExitPrompt")):
            self.press("F1")
            self.tick()
        if isinstance(option, str):
            choices = self.stage_plan["rewards"]
            slot = next((index for index, card in enumerate(choices, 1) if card["kind"] == option), None)
            assert slot is not None, option
            option = slot
        self.command(option)
        self.tick()

    def collect(self, option=1):
        self.reward(option)
        assert self.phase == CLAIM
        self.reply("granted")
        self.tick()

    def reply(self, result, rows=None):
        match = self.state["PlanMatch"]
        rows = self.slots[REQUEST + match] if rows is None else rows
        self.slots[RECEIPT + match] = ["DND3745.RglGear.Receipt.1", *rows[1:], result]

    def drain(self, token=None):
        self.state["RglRoomState"] = 0
        if token is not None:
            self.state["RglRoomToken"] = token
        self.tick()

    def finish_rest(self):
        self.direct("FinishRest")

    def gear_requests(self):
        return [call["rows"] for call in self.calls("SaveGameToSlot") if call["slot"].startswith(REQUEST)]


class DirectorTests(unittest.TestCase):
    def assert_stage(self, run, stage, phase):
        self.assertEqual((run.stage, run.phase), (stage, phase))

    def advance_to(self, run, stage):
        run.boot()
        for index in range(1, stage):
            self.assert_stage(run, index, SELECT)
            run.fight()
            run.defeat()
            run.collect()
            run.drain()
            if index in REST_STAGES:
                self.assert_stage(run, index, REST)
                run.finish_rest()
        self.assert_stage(run, stage, SELECT)

    def test_nav_sampling_is_once_per_room_and_does_not_block_unlock(self):
        run = Director()
        run.boot()
        run.fight()
        began = run.get_field("BeganAt")
        run.tick(seconds=3.5)
        self.assertFalse(run.calls("SampleRglNav3745"))
        run.tick(seconds=.6)
        self.assertEqual(len(run.calls("SampleRglNav3745")), 1)
        run.set("RglNavResult3745", "nav:building")
        run.tick(times=12)
        self.assertEqual(len(run.calls("SampleRglNav3745")), 2)
        self.assertEqual(began, run.get_field("BeganAt"))
        self.assertEqual([row for row in run.history if row[2].startswith("nav:")], [("1", "4", "nav:building")])
        run.defeat()
        run.collect()
        run.drain()
        self.assert_stage(run, 2, SELECT)
        self.assertFalse(run.state["RglNavResult3745"])
        self.assertFalse(as_bool(run.get_field("NavReported")))
        run.fight()
        run.state.update(RglCombatCleared=True, RglCombatDead=5)
        run.tick(seconds=4.5)
        self.assert_stage(run, 2, REWARD)
        self.assertEqual(len(run.calls("SampleRglNav3745")), 2)

    def test_frozen_tier_bands_and_missing_receipt(self):
        for tier in (2, 3):
            deck = decks(tier=tier)[1]
            run = Director(deck, deck)
            self.advance_to(run, 14)
            run.fight()
            run.defeat()
            run.collect()
            run.drain()
            run.fight()
            self.assertEqual([row[2] for row in run.history if row[2].startswith("band:")],
                             ["band:" + str(3021 + i//5) for i in range(15)])
            run = Director(deck, deck, simulate_floor=False)
            run.boot()
            run.command(1)
            run.tick()
            run.tick(seconds=5.1)
            self.assert_stage(run, 1, FAULT)
            self.assertFalse(run.curtain[-1])
            self.assertFalse(run.calls("RglTickRoom"))
            self.assertEqual(run.get_field("Fault"), "tier-band-unconfirmed")

    def test_floor_retry_precedes_stream_and_does_not_repeat_map_bonus(self):
        for lag in (0, 1, 2, 3, None):
            with self.subTest(pulses=lag):
                run = Director(simulate_floor=False)
                requests = []
                def reply(slot, rows):
                    if not slot.startswith("DNDRglFloorReq3745_"):
                        return
                    requests.append(rows)
                    run.floor_reply(slot, rows)
                    if lag is None or len(requests) <= lag:
                        run.slots["DNDRglFloorAck3745_" + rows[1]][5] = "other-stage"
                run.after_save = reply
                run.boot()
                run.command(3)
                run.tick()
                pulses = lag if lag is not None else 3
                for _ in range(pulses):
                    self.assertFalse(run.get_field("BandChecked"))
                    self.assertFalse(run.get_field("Band"))
                    run.tick()
                self.assertTrue(run.get_field("BandChecked"))
                self.assertEqual(run.get_field("BandTries"), 1+pulses)
                self.assertFalse(run.calls("RglTickRoom"))
                self.assertEqual(len(requests), 1+pulses)
                self.assertEqual(len(set(map(tuple, requests))), 1)
                self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)
                self.assertEqual(len(run.calls("RglRequestRoom")), 1)
                status = "unconfirmed" if lag is None else "2021"
                self.assertEqual([row[2] for row in run.history if row[2].startswith("band:")], ["band:"+status])
                run.tick()
                self.assertEqual(len(run.calls("RglTickRoom")), 1)
                run.land()
                self.assert_stage(run, 1, FIGHT)
                self.assertEqual(len(requests), 1+pulses)

    def test_complete_run_all_15_stages(self):
        run = Director()
        run.boot()
        origins = set()
        claimed = []
        effects = [name for name, _ in run.effects]
        self.assertLess(effects.index("SetHoldCurtain"), effects.index("RglEnterHold3745"))
        for index in range(1, 16):
            with self.subTest(stage=index):
                self.assert_stage(run, index, SELECT)
                self.assertIs(run.curtain[-1], True)
                stage = run.stage_plan
                self.assertEqual(run.get_field("Nonce"), stage["nonce"])
                if index < 15:
                    cards = run.calls("ShowChoices")[-1]
                    self.assertFalse(as_bool(cards["CanExtract"]))
                    self.assertEqual(len({cards[f"Title{pick}"] for pick in range(1, 4)}), 3)
                    if index in (5, 10):
                        boss = stage["rooms"][2]
                        self.assertEqual(cards["Title3"], "首领 · " + boss["label"])
                        self.assertEqual(cards["Subtitle3"], boss["boonLabel"])
                        self.assertTrue(cards["Detail3"].endswith("\n击败后每格刷新 +2"))
                    selected = (index - 1) % 3
                    run.command(1 + selected)
                else:
                    selected = 0
                    self.assertIsNone(run.prompt)
                    self.assertEqual(len(stage["rooms"]), 1)
                    self.assertTrue(as_bool(run.get_field("ChoiceLocked")))
                    self.assertEqual(run.get_field("RoomId"), stage["rooms"][0]["id"])
                    self.assertFalse(as_bool(run.get_field("CardsOpen")))
                    self.assertEqual(len(run.calls("ShowChoices")), (index - 1) * 2)
                run.tick(times=3)
                self.assert_stage(run, index, STREAM)
                self.assertIs(run.curtain[-1], True)
                self.assertEqual(len(run.calls("RglRequestRoom")), index)
                call = run.calls("RglRequestRoom")[-1]
                self.assertEqual(call["Token"], stage["nonce"])
                self.assertEqual(call["PathA"], stage["rooms"][selected]["pathA"])
                self.assertEqual(as_bool(call["BossStage"]), index == 15 or (index in (5, 10) and selected == 2))
                self.assertNotIn(call["Origin"], origins)
                origins.add(call["Origin"])
                run.land()
                self.assert_stage(run, index, FIGHT)
                self.assertIs(run.curtain[-1], False)
                run.tick(times=3)
                self.assert_stage(run, index, FIGHT)
                if index == 15:
                    run.defeat(boss_dead=False)
                    self.assert_stage(run, 15, FIGHT)
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    run.defeat()
                    self.assert_stage(run, 15, VICTORY)
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    self.assertEqual(len(run.calls("ShowVictory")), 1)
                    run.press("F2")
                    run.tick()
                    self.assert_stage(run, 15, VICTORY)
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    run.press("F2")
                    run.tick()
                    break
                run.defeat()
                self.assert_stage(run, index, REWARD)
                self.assertIs(run.curtain[-1], False)
                self.assertTrue(as_bool(run.calls("ShowChoices")[-1]["CanExtract"]))
                self.assertTrue(as_bool(run.get_field("Compact")))
                self.assertEqual({card["kind"] for card in stage["rewards"] + stage["rerolls"]}, {"gear"})
                option = (index - 1) % 3 + 1
                claimed.append(stage["rewards"][option - 1]["id"])
                run.reward(option)
                self.assert_stage(run, index, CLAIM)
                self.assertIs(run.curtain[-1], False)
                before_retire = len(run.effects)
                run.reply("granted")
                run.tick()
                self.assert_stage(run, index, RETIRE)
                self.assertIs(run.curtain[-1], True)
                retire_effects = [name for name, _ in run.effects[before_retire:]]
                self.assertLess(retire_effects.index("SetHoldCurtain"), retire_effects.index("RglCloseRoom"))
                run.tick(times=4)
                self.assert_stage(run, index, RETIRE)
                run.drain()
                if index in REST_STAGES:
                    self.assert_stage(run, index, REST)
                    self.assertEqual(run.get_field("RoomId"), stage["rooms"][selected]["id"])
                    self.assertEqual(run.get_field("Nonce"), stage["nonce"])
                    run.finish_rest()
        self.assert_stage(run, 15, EXTRACT)
        run.tick(times=30)
        self.assertEqual(len(run.calls("RglCloseRoom")), 14)
        self.assertEqual(len(run.gear_requests()), 14)
        self.assertEqual([request[7] for request in run.gear_requests()], claimed)
        self.assertIs(run.curtain[-1], False)
        self.assertEqual([(r["Stage"], r["Outcome"], r["Completion"]) for r in run.calls("RequestRglExit3745")],
                         [(15, "cleared", "boss")])
        self.assertEqual([int(stage) for stage, _, step in run.history if step == "select"],
                         list(range(1, 15)))
        self.assertEqual([int(stage) for stage, _, step in run.history if step == "boss-room"], [15])
        self.assertEqual(len(run.calls("ShowChoices")), 28)
        self.assertEqual(len(run.calls("RglInputOpen")), 29)
        self.assertEqual([int(stage) for stage, phase, step in run.history if phase == "10" and step == "rest"],
                         list(REST_STAGES))
        self.assertEqual([step for stage, phase, step in run.history if stage == "15" and phase == "11"],
                         ["victory-loot"])
        self.assertEqual([int(stage) for stage, _, step in run.history if step == "earned"], list(range(1, 15)))
        self.assertEqual(len({call["ClaimId"] for call in run.calls("ApplyRglTrait3745")}), 14)

    def test_optional_bosses_award_refresh_budget_once_and_keep_each_slot_independent(self):
        for boss_stages in ((), (5,), (10,), (5, 10)):
            with self.subTest(boss_stages=boss_stages):
                run = Director()
                run.boot()
                budget = 1
                for index in range(1, 15):
                    stage = run.stage_plan
                    self.assert_stage(run, index, SELECT)
                    self.assertEqual(run.get_field("RefreshBudget"), budget)
                    boss = index in boss_stages
                    option = 3 if boss else 1
                    run.fight(option)
                    self.assertEqual(as_bool(run.calls("RglRequestRoom")[-1]["BossStage"]), boss)
                    self.assertEqual(run.calls("ApplyRglTrait3745")[-1]["TraitId"], stage["rooms"][option - 1]["boon"])
                    if boss:
                        run.defeat(boss_dead=False)
                        self.assert_stage(run, index, FIGHT)
                        self.assertEqual(run.get_field("RefreshBudget"), budget)
                        budget += 2
                    run.defeat()
                    self.assert_stage(run, index, REWARD)
                    run.direct("Unlock")
                    self.assertEqual(run.get_field("RefreshBudget"), budget)
                    self.assertEqual([run.calls("SetRerolls")[-1][f"Left{slot}"] for slot in (1, 2, 3)], [budget] * 3)
                    run.press("F1")
                    run.tick()
                    slot = (index - 1) % 3
                    gear_ids = {f"Id{i}": card["id"] for i, card in enumerate(stage["rewards"], 1)}
                    for count in range(1, budget + 1):
                        run.command(7 + slot)
                        run.tick()
                        card = stage["rerolls"][3 * (count - 1) + slot]
                        gear_ids[f"Id{slot+1}"] = card["id"]
                        self.assertEqual(run.calls("ShowGearArt")[-1], gear_ids)
                        self.assertEqual(run.calls("SetRerolls")[-1][f"Left{slot+1}"], budget - count)
                    run.command(7 + slot)
                    run.tick()
                    self.assertEqual(run.refresh_bits(), tuple(i == slot for i in range(3)))
                    used_field = f"RefreshUsed{slot+1}"
                    self.assertEqual(run.get_field(used_field), budget)
                    run.press("F1")
                    run.tick()
                    run.press("F1")
                    run.tick()
                    self.assertEqual(run.get_field(used_field), budget)
                    run.collect(slot + 1)
                    self.assertEqual(run.gear_requests()[-1][6:8], [str(slot + 1 + 3 * budget), card["id"]])
                    reroll_step = f"reroll:{slot+1}"
                    self.assertEqual(sum(step == reroll_step and int(room) == index for room, _, step in run.history), budget)
                    run.drain()
                    if index in REST_STAGES:
                        self.assert_stage(run, index, REST)
                        run.finish_rest()
                run.direct("Stop")
                restarted = Director()
                restarted.boot()
                self.assertEqual(restarted.get_field("RefreshBudget"), 1)

    def test_unavailable_smuggler_does_not_block_end_or_open_the_exit(self):
        run = Director()
        self.advance_to(run, 3)
        run.smuggler_can_open = False
        run.fight()
        run.defeat()
        run.collect()
        self.assert_stage(run, 3, RETIRE)
        self.assertFalse(run.calls("RglOpenSmuggler3745"))
        run.drain()
        run.tick(seconds=6.2)
        self.assert_stage(run, 3, REST)
        self.assertTrue(run.calls("RglOpenSmuggler3745"))
        self.assertFalse(run.get_field("SmugglerReady"))
        self.assertFalse(run.calls("RglObserveShop3745"))
        self.assertIn("商人暂未到达", run.calls("ShowProgress")[-1]["ObjectiveText"])
        self.assertIsNone(run.prompt)
        run.press("F2")
        run.tick()
        self.assert_stage(run, 3, REST)
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.press("F1")
        run.tick()
        self.assert_stage(run, 4, SELECT)
        self.assertFalse(run.lodge_visible)
        self.assertTrue(run.calls("RglCloseSmuggler3745"))
        self.assertEqual(len(run.calls("RglResetShopObservation3745")), 2)
        run.finish_rest()
        self.assert_stage(run, 4, SELECT)

    def test_world_stop_cleans_smuggler_and_next_run_reopens_it(self):
        prior, restarted = Director(), Director(my_round=decks()[0], deck=decks()[0])
        for run in (prior, restarted):
            self.advance_to(run, 3)
            run.fight()
            run.defeat()
            run.collect()
            run.drain()
            run.tick()
            self.assert_stage(run, 3, REST)
            self.assertTrue(run.lodge_visible and run.get_field("SmugglerReady"))
            run.set("EndingRound3744", True)
            run.direct("Stop")
            self.assertFalse(run.lodge_visible or run.get_field("SmugglerReady"))
            self.assertFalse(run.get_field("Active"))
            run.set("RglRestContinue3745", True)
            run.tick(times=3)
            self.assertEqual(run.stage, 3)
            self.assertFalse(run.calls("RequestRglExit3745"))

    def test_victory_cancels_stale_confirmation_and_restores_looting_before_retry(self):
        run = Director()
        self.advance_to(run, 15)
        run.fight()
        run.defeat()
        self.assert_stage(run, 15, VICTORY)
        self.assertTrue(as_bool(run.calls("RglInputOpen")[-1]["AllowExit"]))
        self.assertEqual(run.state["RglInputOptionCount"], 1)
        self.assertTrue(run.state["RglInputCompact"])
        run.command(1)
        run.tick()
        self.assert_stage(run, 15, VICTORY)
        self.assertEqual(len(run.gear_requests()), 14)
        run.press("F2")
        run.tick()
        self.assertTrue(run.get_field("ExitPrompt"))
        run.press("BackSpace")
        run.tick()
        self.assertFalse(run.get_field("ExitPrompt"))
        self.assert_stage(run, 15, VICTORY)
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.press("F2")
        run.tick()
        self.assertTrue(run.get_field("ExitPrompt"))
        run.controller.pawn = None
        run.tick()
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.controller.pawn = run.player
        run.tick(times=3)
        self.assert_stage(run, 15, VICTORY)
        self.assertFalse(run.get_field("ExitPrompt"))
        run.press("F2")
        run.tick()
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.press("F2")
        run.tick()
        self.assert_stage(run, 15, EXTRACT)
        self.assertEqual(len(run.calls("RequestRglExit3745")), 1)
        initial = run.calls("RequestRglExit3745")[-1]
        run.set("RglExitStatus3745", 4)
        run.tick(seconds=3)
        self.assertEqual(run.calls("RequestRglExit3745"), [initial, initial])
        self.assertEqual(len(run.gear_requests()), 14)

    def test_death_after_victory_discards_unconfirmed_exit(self):
        run = Director()
        self.advance_to(run, 15)
        run.fight()
        run.defeat()
        self.assert_stage(run, 15, VICTORY)
        run.press("F2")
        run.tick()
        self.assertTrue(run.get_field("ExitPrompt"))
        run.set("EndingRound3744", True)
        run.direct("Stop")
        run.press("F2")
        run.tick(times=5)
        self.assertFalse(run.calls("RequestRglExit3745"))
        self.assertIsNone(run.prompt)
        self.assertIsNone(run.get_field("View"))
        self.assertFalse(run.timers)

    def test_curtain_covers_repaint_and_waits_for_stable_scene(self):
        run = Director()
        run.boot()
        self.assertTrue(run.curtain[-1])
        run.command(1)
        run.tick()
        run.state.update(RglRoomState=6, RglRoomReady=True, RglRoomStillLive=True,
                         RglCombatToken=run.state["RglRoomToken"])
        run.tick()
        self.assert_stage(run, 1, STREAM)
        run.state.update(RglRoomStillLive=False)
        run.tick()
        self.assertFalse(as_bool(run.get_field("ArrivalSeen")))
        run.state.update(RglRoomStillLive=True)
        run.tick()
        self.assert_stage(run, 1, STREAM)
        self.assertEqual(run.curtain, [True])
        run.tick()
        self.assert_stage(run, 1, FIGHT)
        self.assertEqual(run.curtain, [True, False])

    def test_curtain_clears_after_room_binding_fault_or_world_stop(self):
        run = Director()
        run.boot()
        run.command(1)
        run.tick()
        self.assert_stage(run, 1, STREAM)
        self.assertEqual(run.curtain, [True])
        run.land(token="wrong-combat-token")
        self.assert_stage(run, 1, FAULT)
        self.assertEqual(run.get_field("Fault"), "combat-binding")
        self.assertEqual(run.curtain, [True, False])

        run = Director()
        run.boot()
        self.assertEqual(run.curtain, [True])
        run.direct("Stop")
        self.assertIsNone(run.get_field("View"))
        self.assertEqual(len(run.calls("RemoveFromParent")), 1)

    def test_legacy_consumable_hands_remain_readable_for_archive_only(self):
        legacy = decks(legacy=True)[1]
        self.assertEqual(legacy["stages"][0]["rewards"][2]["kind"], "consumable")
        self.assertEqual(legacy["stages"][0]["rerolls"][2]["kind"], "consumable")
        run = Director(deck=legacy, my_round=legacy)
        run.boot()
        run.tick(seconds=.5, times=18)
        self.assertEqual(run.phase, FAULT)
        self.assertFalse(run.get_field("Active"))
        self.assertFalse(run.calls("RglRequestRoom") or run.gear_requests())

    def test_recovered_targets_have_one_audit_record_and_do_not_award_credits(self):
        run = Director()
        run.boot()
        run.fight()
        run.tick()
        regular = run.get_field("LastProgress")
        run.state.update(RglCombatFaultCandidate="ordinary-outside-room", RglCombatFaultSince=run.time)
        run.tick(seconds=7)
        self.assertEqual(run.get_field("LastProgress"), regular)
        run.tick(seconds=2)
        self.assertIn("返回位置", run.get_field("LastProgress"))
        run.state.update(RglCombatFaultCandidate="", RglCombatRecovered=2)
        run.tick(times=3)
        self.assertEqual(run.get_field("LastProgress"), regular)
        self.assertEqual([row for row in run.history if row[2].startswith("enemy-return:")],
                         [("1", "4", "enemy-return:2")])
        self.assertEqual(run.phase, FIGHT)
        self.assertEqual(run.state["RglCombatDead"], 0)
        self.assertIsNone(run.prompt)

    def test_verified_start_is_only_logged_at_the_corresponding_landing(self):
        for used, captured in ((True, False), (False, False), (False, True)):
            run = Director()
            run.boot()
            run.state["RglRoomUsedStartBackup"] = used
            run.state["RglRoomUsedEarlyStart"] = captured
            run.fight()
            run.tick()
            run.tick()
            self.assertEqual([row for row in run.history if row[2] == "start-backup"],
                             [("1", "3", "start-backup")] if used else [])
            self.assertEqual([row for row in run.history if row[2] == "start-captured"],
                             [("1", "3", "start-captured")] if captured else [])
            self.assertEqual(sum(row[2] == "landed" for row in run.history), 1)
            self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)

    def test_map_previews_and_reward_art_follow_the_displayed_cards(self):
        run = Director()
        run.boot()
        cards = run.stage_plan["rooms"]
        self.assertEqual([run.calls("ShowRoomPreviews")[0][f"Path{i}"] for i in (1, 2, 3)],
                         [THUMBS[card["id"]] for card in cards])
        run.run("RglResolveThumb3745", Room="/Game/Unexpected/FakeAsset")
        self.assertEqual(run.get_field("Thumb"), "")
        before = run.calls("ShowChoices")[0]
        for i, card in enumerate(cards, 1):
            self.assertEqual(before[f"Subtitle{i}"], card["boonLabel"])
            self.assertEqual(before[f"Detail{i}"], card["boonText"])
        self.assertFalse(run.calls("ShowGearArt"))
        run.fight()
        run.defeat()
        self.assertEqual(run.state["RglTraitIds3745"], [cards[0]["boon"]])
        self.assertEqual(run.calls("ShowGearArt")[-1],
                         {f"Id{i}": card["id"] for i, card in enumerate(run.stage_plan["rewards"], 1)})
        shown = run.calls("ShowChoices")[-1]
        for i, choice in enumerate(run.stage_plan["rewards"], 1):
            quality, *_ = choice["detail"].split("　")
            self.assertEqual(shown[f"Subtitle{i}"], quality)
            self.assertEqual(shown[f"Detail{i}"], choice["detail"])
        run.collect(3)
        run.drain()
        self.assertEqual(run.state["RglTraitIds3745"], [cards[0]["boon"]])
        run.direct("Draw")
        self.assertFalse(run.calls("ShowBuildSummary"))

    def test_previews_count_owned_stat_only_and_never_grant_from_redraw(self):
        run = Director()
        run.boot()
        history = run.state["RglTraitIds3745"]
        for trait_id, (points, unit, limit) in bonus_steps().items():
            for count in range(limit):
                history[:] = ["unrelated"] + [trait_id] * count
                run.run("RglPreviewTrait3745", TraitId=trait_id)
                self.assertEqual(run.get_field("PreviewBonus"),
                                 f"\n选后累计 +{points*(count+1)}{unit}" if count else "")
                self.assertEqual(len(history), 1 + count)
        history[:] = []
        cards = run.stage_plan["rooms"]
        for n, card in enumerate(cards):
            history.extend([card["boon"]] * (n+1))
        held = list(history)
        run.direct("Draw")
        run.direct("Draw")
        display = run.calls("ShowChoices")[-1]
        for i, card in enumerate(cards, 1):
            points, unit, limit = bonus_steps()[card["boon"]]
            self.assertGreater(limit, i)
            self.assertEqual(display[f"Detail{i}"], card["boonText"] +
                             f"\n选后累计 +{points*(i+1)}{unit}")
        self.assertEqual(history, held)
        history.clear()
        run.direct("Draw")
        for i, card in enumerate(cards, 1):
            self.assertEqual(run.calls("ShowChoices")[-1][f"Detail{i}"], card["boonText"])

    def test_end_compact_and_cancel_restore_reward(self):
        run = Director()
        widget = WidgetFixture()
        run.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
        run.boot()
        self.assertEqual(widget.panels, ("ChoicesPanel",))
        run.fight()
        self.assertEqual(widget.panels, ())
        run.defeat()
        self.assertEqual(widget.panels, ("CompactPanel",))
        saved_titles = tuple(widget.captions[f"Title{index}"] for index in range(1, 4))
        run.command(1)
        run.tick()
        self.assert_stage(run, 1, REWARD)
        run.press("F2")
        run.tick()
        self.assertEqual(widget.panels, ("ConfirmPanel",))
        run.press("F1")
        run.tick()
        run.reward(3)
        self.assert_stage(run, 1, REWARD)
        run.press("BackSpace")
        run.tick()
        self.assertEqual(widget.panels, ("CompactPanel",))
        run.press("F1")
        run.tick()
        self.assertEqual(widget.panels, ("ChoicesPanel",))
        self.assertEqual(tuple(widget.captions[f"Title{index}"] for index in range(1, 4)), saved_titles)
        run.collect(3)
        self.assert_stage(run, 1, RETIRE)
        self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)
        self.assertFalse(run.calls("RequestRglExit3745"))

    def test_withdrawal_confirm_excludes_rewards_and_freezes_retry(self):
        run = Director()
        run.boot()
        for key in ("F2", "F2", "F2", "F1"):
            run.press(key)
            run.tick()
        self.assert_stage(run, 1, SELECT)
        run.fight()
        run.defeat()
        run.press("F2")
        run.tick()
        run.press("BackSpace")
        run.tick()
        run.press("F2")
        run.tick()
        self.assert_stage(run, 1, REWARD)
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.reward(3)
        run.press("F2")
        run.tick(times=3)
        self.assert_stage(run, 1, EXTRACT)
        for _ in range(3):
            run.state["RglExitStatus3745"] = 4
            run.tick(seconds=0.1, times=2)
            run.reward()
            run.tick(seconds=9)
        requests = run.calls("RequestRglExit3745")
        self.assertEqual(len(requests), 4)
        self.assertEqual(requests, [dict(Stage=1, StageNonce=run.stage_plan["nonce"], Outcome="withdrawn",
                                         Completion="kills")] * 4)
        run.state.update(RglExitStatus3745=3, AbandonStairAccepted3745=True)
        run.tick(seconds=9, times=4)
        self.assertEqual(run.calls("RequestRglExit3745"), requests)
        self.assertFalse(run.gear_requests())
        self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)
        self.assertFalse(run.calls("RglCloseRoom"))

    def test_early_f8_cannot_withdraw_before_confirmation_is_shown(self):
        run = Director()
        widget = WidgetFixture()
        run.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
        run.boot()
        run.fight()
        run.defeat()
        for _ in range(2):
            run.press("F2")
        self.assertFalse(run.calls("RequestRglExit3745"))
        self.assertNotIn("ConfirmPanel", widget.panels)
        run.tick()
        self.assert_stage(run, 1, REWARD)
        self.assertEqual(widget.panels, ("ConfirmPanel",))
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.press("F2")
        run.tick()
        self.assert_stage(run, 1, EXTRACT)
        self.assertEqual(len(run.calls("RequestRglExit3745")), 1)

    def test_component_change_discards_previous_confirmation_without_accepting_input(self):
        run = Director()
        run.boot()
        run.fight()
        run.defeat()
        run.press("F2")
        run.tick()
        self.assertTrue(run.prompt.state["RglConfirmShown"])
        run.state["RglHealthChanging3745"] = True
        run.press("F2")
        run.tick()
        self.assertTrue(run.get_field("AwaitRebind"))
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.state["RglHealthChanging3745"] = False
        run.tick(times=3)
        self.assert_stage(run, 1, REWARD)
        self.assertFalse(run.prompt.state["RglArmed"])
        self.assertFalse(run.prompt.state["RglConfirmShown"])
        self.assertFalse(run.calls("RequestRglExit3745"))

    def test_no_item_or_reroll_before_end_or_cancel_redraws_the_cards(self):
        for command in (1, 2, 3, 7, 8, 9):
            for cancel in (False, True):
                with self.subTest(command=command, cancel=cancel):
                    run = Director()
                    run.boot()
                    run.fight()
                    run.defeat()
                    run.press("F1")
                    if cancel:
                        run.tick()
                        run.press("F2")
                        run.tick()
                        run.press("BackSpace")
                    run.command(command)
                    run.tick(times=2)
                    self.assert_stage(run, 1, REWARD)
                    self.assertFalse(any(run.refresh_bits()))
                    self.assertFalse(run.get_field("Compact"))
                    self.assertFalse(run.get_field("ExitPrompt"))
                    self.assertFalse(run.get_field("LastClaim"))
                    run.command(command)
                    run.tick()
                    if command <= 3:
                        self.assert_stage(run, 1, CLAIM)
                    else:
                        self.assertEqual(sum(run.refresh_bits()), 1)

    def test_short_rebind_discards_the_previous_confirmation_receipt(self):
        run = Director()
        run.boot()
        run.fight()
        run.defeat()
        run.press("F2")
        run.tick()
        self.assertTrue(run.prompt.state["RglConfirmShown"])
        run.controller.pawn = None
        run.tick()
        run.controller.pawn = run.player
        run.tick(times=3)
        self.assert_stage(run, 1, REWARD)
        self.assertFalse(run.prompt.state["RglArmed"])
        self.assertFalse(run.prompt.state["RglConfirmShown"])
        run.press("F2")
        run.press("F2")
        run.tick()
        self.assertFalse(run.calls("RequestRglExit3745"))
        run.press("F2")
        run.tick()
        self.assertEqual(len(run.calls("RequestRglExit3745")), 1)

    def test_reads_wrong_previous_round_slot_safely(self):
        old, current = decks()
        for mutate in (None, 1, 2, 3):
            with self.subTest(identity_field=mutate):
                run = Director(deck=old if mutate is None else current)
                if mutate is not None:
                    run.slots[SCHEMA["name"]][mutate] = old["events"][mutate]
                run.boot()
                self.assertFalse(run.get_field("Active"))
                run.tick(seconds=0.5, times=18)
                self.assert_stage(run, 0, FAULT)
                self.assertFalse(run.get_field("Active"))
                self.assertEqual(run.get_field("Fault"), "round-or-deck-unbound")
                self.assertFalse(run.timers)
                self.assertFalse(run.calls("ShowChoices"))
        accepted = Director()
        accepted.boot()
        self.assert_stage(accepted, 1, SELECT)

    def test_missing_or_malformed_slot_stays_unbound(self):
        for damage in ("missing", "short", "magic", "stage count", "digest length"):
            with self.subTest(damage=damage):
                run = Director()
                slot = SCHEMA["name"]
                if damage == "missing":
                    del run.slots[slot]
                elif damage == "short":
                    run.slots[slot].pop()
                else:
                    index, bad = {"magic": (0, "unknown"), "stage count": (5, "14"),
                                  "digest length": (4, "f" * 63)}[damage]
                    run.slots[slot][index] = bad
                run.boot()
                run.tick(seconds=0.5, times=18)
                self.assert_stage(run, 0, FAULT)
                self.assertFalse(run.get_field("Active"))
                self.assertFalse(run.timers)

    def test_startup_retries_a_transient_short_read_and_binds_only_the_expected_deck(self):
        run = Director()
        good = run.slots.pop(SCHEMA["name"])
        run.boot()
        self.assertEqual(run.timers, {"RglBoot3745"})
        run.slots[SCHEMA["name"]] = decks()[0]["events"]
        run.tick(seconds=0.5, times=3)
        self.assertFalse(run.calls("ShowChoices"))
        run.slots[SCHEMA["name"]] = good
        run.tick(seconds=0.5, times=4)
        self.assert_stage(run, 1, SELECT)
        self.assertEqual(len(run.calls("ShowChoices")), 1)
        self.assertEqual(run.timers, {"RglDispatch3745"})
        self.assertIn(("1", "1", "bound-after-retry"), run.history)
        run = Director()
        run.state["PlanReady"] = False
        run.boot()
        run.direct("Stop")
        run.state["PlanReady"] = True
        run.tick(times=20)
        self.assertFalse(run.timers or run.get_field("Active") or run.calls("ShowChoices"))

    def test_gear_retry_ignores_previous_request_and_late_receipt_is_consumed_once(self):
        run = Director()
        run.boot()
        run.fight()
        run.defeat()
        run.reward()
        self.assert_stage(run, 1, CLAIM)
        first, = run.gear_requests()
        run.reply("retry")
        run.tick()
        self.assert_stage(run, 1, REWARD)
        self.assertEqual(run.curtain, [True, False])
        run.reward()
        self.assert_stage(run, 1, CLAIM)
        old, new = run.gear_requests()
        self.assertEqual(old, first)
        self.assertEqual(old[:-1], new[:-1])
        self.assertNotEqual(old[-1], new[-1])
        for index in range(1, 8):
            stale = list(new)
            stale[index] = old[0]
            run.reply("granted", rows=stale)
            run.tick()
            self.assert_stage(run, 1, CLAIM)
        run.reply("granted", rows=old)
        run.tick(seconds=9, times=2)
        self.assertEqual(run.get_field("GearStatus"), 4)
        for key in ("F2", "F2", "F1"):
            run.press(key)
            run.tick()
        for option in (3, 1):
            run.command(option)
            run.tick()
        self.assert_stage(run, 1, CLAIM)
        self.assertEqual(run.gear_requests()[:2], [old, new])
        self.assertTrue(all(rows == new for rows in run.gear_requests()[2:]))
        self.assertFalse(run.calls("RequestRglExit3745"))
        self.assertEqual([event["ClaimId"] for event in run.calls("ApplyRglTrait3745")],
                         [run.stage_plan["nonce"] + "|map"])
        run.reply("granted", rows=new)
        run.tick(times=10)
        self.assert_stage(run, 1, RETIRE)
        self.assertEqual(run.curtain, [True, False, True])
        self.assertEqual(len(run.calls("RglCloseRoom")), 1)
        run.drain()
        run.tick(times=10)
        self.assert_stage(run, 2, SELECT)
        self.assertEqual(len({tuple(rows) for rows in run.gear_requests()}), 2)
        self.assertEqual(sum(step.startswith("in-bag:") for _, _, step in run.history), 1)

    def test_gear_receipt_after_brief_binding_loss_uses_same_request_without_double_award(self):
        for field in ("RoundPawn3744", "RoundController3744"):
            with self.subTest(field=field):
                run = Director()
                run.boot()
                run.fight()
                run.defeat()
                run.reward()
                issued, = run.gear_requests()
                original = run.state[field]
                run.state[field] = None
                run.tick()
                run.reply("granted")
                run.tick(seconds=2.4)
                self.assert_stage(run, 1, CLAIM)
                self.assertIn("RglPollGear3745", run.timers)
                self.assertEqual(run.gear_requests(), [issued])
                self.assertFalse(any(step.startswith("in-bag:") for _, _, step in run.history))
                run.state[field] = original
                run.tick(times=4)
                self.assert_stage(run, 1, RETIRE)
                self.assertNotIn("RglPollGear3745", run.timers)
                self.assertEqual(run.gear_requests(), [issued])
                self.assertEqual(sum(step.startswith("in-bag:") for _, _, step in run.history), 1)
                run.run("RglPollGear3745")
                self.assertEqual(run.get_field("GearStatus"), 0)

    def test_receipt_between_the_last_gear_poll_and_overall_limit_wins(self):
        for result,phase in (("granted", RETIRE), ("retry", REWARD)):
            with self.subTest(result=result):
                run = Director()
                run.boot()
                run.fight()
                run.defeat()
                run.reward()
                run.tick(seconds=34.99)
                run.timers.discard("RglPollGear3745")
                run.reply(result)
                run.tick(seconds=0.1)
                self.assert_stage(run, 1, phase)
                self.assertFalse(run.get_field("Recovering"))
                self.assertFalse(any(step == "gear-unverified" for _, _, step in run.history))

    def test_permanently_unconfirmed_delivery_only_allows_continue_or_withdraw(self):
        for withdraw in (False, True):
            run = Director()
            run.boot()
            run.fight()
            run.defeat()
            run.reward()
            run.reply("blocked")
            run.tick(seconds=5, times=8)
            self.assert_stage(run, 1, REWARD)
            self.assertTrue(run.get_field("Recovering"))
            self.assertEqual(run.state["RglInputOptionCount"], 1)
            self.assertNotIn("RglPollGear3745", run.timers)
            run.reply("granted")
            for dropped in (2, 3):
                run.command(dropped)
                run.tick()
            self.assert_stage(run, 1, REWARD)
            self.assertEqual(len({tuple(rows) for rows in run.gear_requests()}), 1)
            self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)
            if withdraw:
                run.press("F2")
            else:
                run.command(1)
            run.tick()
            if not withdraw:
                self.assert_stage(run, 1, RETIRE)
                self.assertIn(("1", "5", "continued-with-bag"), run.history)
                run.drain()
                self.assert_stage(run, 2, SELECT)
                self.assertFalse(run.get_field("Recovering"))
                self.assertEqual(run.state["RglInputOptionCount"], 3)
            else:
                run.press("F2")
                run.tick(times=2)
                self.assert_stage(run, 1, EXTRACT)
                self.assertEqual(len(run.calls("RequestRglExit3745")), 1)
            self.assertFalse(any(step.startswith("in-bag:") for _, _, step in run.history))

    def test_ready_room_or_player_loss_never_advances_or_consumes_a_choice(self):
        run = Director()
        run.boot()
        run.command(2)
        run.controller.pawn = None
        run.tick()
        self.assertTrue(run.get_field("AwaitRebind"))
        self.assertFalse(run.calls("RglRequestRoom"))
        run.controller.pawn = run.player
        run.tick(times=3)
        self.assert_stage(run, 1, SELECT)
        self.assertFalse(run.get_field("AwaitRebind"))
        self.assertFalse(run.calls("RglRequestRoom"))
        run.fight()
        run.state.update(RglRoomStillLive=False, RglCombatCleared=True)
        run.tick(seconds=0.5, times=5)
        self.assert_stage(run, 1, FIGHT)
        run.state.update(RglRoomStillLive=True)
        run.tick(times=3)
        self.assert_stage(run, 1, REWARD)
        run.state["RglCombatToken"] = "wrong-room"
        run.reward(3)
        run.tick(seconds=1.0, times=7)
        self.assert_stage(run, 1, FAULT)
        self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)
        self.assertFalse(run.calls("RglCloseRoom"))
        self.assertFalse(run.get_field("CardsOpen") or run.timers)
        self.assertTrue(run.calls("RglReleaseRoomMovement"))

    def test_death_stops_pending_gear_and_dispatch(self):
        run = Director()
        run.boot()
        run.fight()
        run.defeat()
        run.reward()
        self.assertEqual(run.timers, {"RglPollGear3745", "RglDispatch3745"})
        run.state["EndingRound3744"] = True
        run.direct("Stop")  # The native round death hook invokes this function.
        run.reply("granted")
        run.tick(seconds=20, times=10)
        run.direct("Dispatch")  # Even a queued dispatch must see the termination flag.
        self.assertFalse(run.get_field("Active"))
        self.assertFalse(run.get_field("CardsOpen"))
        self.assertIsNone(run.get_field("View"))
        self.assertFalse(run.timers)
        self.assertFalse(run.calls("RglCloseRoom"))
        self.assertFalse(run.calls("RequestRglExit3745"))
        self.assertEqual(len(run.calls("EndRGLCombat")), 1)
        self.assertEqual(len(run.calls("ClearRglTraits3745")), 1)

    def test_no_card_before_final_combat_resample_and_no_reward_on_fault(self):
        run = Director()
        run.boot()
        run.fight()
        run.callbacks['SealRGLCombat'] = lambda Token: run.set('RglCombatCleared', False)
        run.defeat()
        self.assertEqual(run.get_field("Phase"), 4)
        self.assertFalse(run.get_field("CardsOpen"))
        self.assertFalse(run.calls('RequestRglExit3745'))
        run.state.update(RglCombatFault='ordinary-roster-unresolved', RglCombatCleared=True)
        run.tick()
        self.assertEqual(run.get_field('Fault'), 'combat:ordinary-roster-unresolved')
        self.assertFalse(run.get_field("CardsOpen"))
        self.assertFalse(run.calls('RequestRglExit3745'))

    def test_endplay_retries_pending_trait_removal_without_double_teardown(self):
        run = Director()
        run.boot()
        run.fight()
        run.direct('Stop')
        run.set('RglTraitRemovalPending3745', True)
        run.callbacks['ClearRglTraits3745'] = lambda: run.set('RglTraitRemovalPending3745', False)
        run.direct('Stop')
        run.direct('Stop')
        self.assertEqual(len(run.calls("ClearRglTraits3745")), 2)
        self.assertEqual(len(run.calls("EndRGLCombat")), 1)

    def test_death_after_exit_request_clears_both_timers(self):
        run = Director()
        run.boot()
        run.fight()
        run.defeat()
        for _ in range(2):
            run.press("F2")
            run.tick(times=2)
        self.assert_stage(run, 1, EXTRACT)
        self.assertEqual(run.timers, {"PollRglExit3745", "RglDispatch3745"})
        run.state.update(EndingRound3744=True, RglExitStatus3745=4)
        run.tick(seconds=10)
        self.assertEqual(len(run.calls("RequestRglExit3745")), 1)
        run.direct("Stop")
        self.assertFalse(run.timers)
        run.tick(seconds=10)
        self.assertEqual(len(run.calls("RequestRglExit3745")), 1)

    def test_stale_room_and_drain_callbacks_cannot_advance(self):
        run = Director()
        run.boot()
        run.command(1)
        run.tick()
        run.land(token=decks()[0]["stages"][0]["nonce"])
        self.assert_stage(run, 1, FAULT)
        self.assertEqual(run.get_field("Fault"), "combat-binding")
        run.tick(times=5)
        self.assertFalse(run.timers)

        run = Director()
        run.boot()
        run.fight()
        run.defeat()
        run.collect(3)
        run.drain(token=decks()[0]["stages"][0]["nonce"])
        self.assert_stage(run, 1, FAULT)
        self.assertEqual(run.get_field("Fault"), "drained-another-room")
        run.tick(times=5)
        self.assertEqual(len(run.calls("RglRequestRoom")), 1)

    def test_independent_refreshes_survive_compact_confirm_rebind_and_full_backpack(self):
        run = Director()
        widget = WidgetFixture()
        run.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
        run.boot()
        for command in range(7, 10):
            run.command(command)
            run.tick()
        self.assert_stage(run, 1, SELECT)
        self.assertFalse(run.calls("SetRerolls"))
        run.fight(2)
        run.defeat()
        first = run.stage_plan["rewards"]
        replacements = run.stage_plan["rerolls"]
        def assert_cards(changed):
            self.assertEqual(widget.panels, ("ChoicesPanel",))
            for i in range(3):
                slot = i + 1
                card = (replacements if slot in changed else first)[i]
                self.assertEqual(widget.captions[f"Title{slot}"], card["label"])
                self.assertTrue(widget.controls[f"RerollPanel{slot}"])
                self.assertEqual(widget.controls[f"RerollReady{slot}"], slot not in changed)
                self.assertEqual(widget.controls[f"RerollUsed{slot}"], slot in changed)
        def press(key):
            run.press(key)
            run.tick()
        def submit(command):
            run.command(command)
            run.tick()
        for command in (1, 7, 2, 9):
            submit(command)
            self.assertEqual(widget.panels, ("CompactPanel",))
        self.assertFalse(run.gear_requests())
        press("F1")
        assert_cards(set())
        submit(7)
        assert_cards({1})
        submit(7)
        submit(9)
        assert_cards({1,3})
        press("F2")
        submit(8)
        press("BackSpace")
        assert_cards({1,3})
        press("F1")
        submit(8)
        press("F1")
        assert_cards({1,3})
        run.controller.pawn = None
        run.tick()
        self.assertFalse(widget.panels)
        run.controller.pawn = run.player
        run.tick(times=3)
        assert_cards({1,3})
        submit(3)
        self.assert_stage(run, 1, CLAIM)
        self.assertEqual(run.gear_requests()[-1][6:8], ["6", replacements[2]["id"]])
        run.reply("retry")
        run.tick()
        assert_cards({1,3})
        submit(8)
        submit(9)
        submit(7)
        assert_cards({1,2,3})
        self.assertEqual([step for _, _, step in run.history if step.startswith("reroll:")],
                         ["reroll:1", "reroll:3", "reroll:2"])
        submit(1)
        self.assert_stage(run, 1, CLAIM)
        self.assertEqual(run.gear_requests()[-1][6:8], ["4", replacements[0]["id"]])
        run.reply("granted")
        run.tick()
        run.drain()
        self.assert_stage(run, 2, SELECT)
        self.assertEqual(len(run.calls("ApplyRglTrait3745")), 1)
        self.assertEqual(len(run.calls("RglCloseRoom")), 1)
        run.fight()
        run.defeat()
        press("F1")
        self.assertEqual([run.calls("SetRerolls")[-1][f"Left{slot}"] for slot in (1,2,3)], [1,1,1])

    def test_all_eight_refresh_combinations_and_all_three_picks_submit_only_the_displayed_item(self):
        for mask in range(8):
            for pick in range(3):
                with self.subTest(mask=mask, pick=pick):
                    run = Director()
                    run.boot()
                    run.fight()
                    run.defeat()
                    run.press("F1")
                    run.tick()
                    for index in range(3):
                        if mask & (1 << index):
                            run.command(7 + index)
                            run.tick()
                    offered_cards = [run.stage_plan["rerolls" if mask & (1 << index) else "rewards"][index]
                                     for index in range(3)]
                    offered = offered_cards[pick]
                    self.assertEqual(run.calls("ShowChoices")[-1][f"Title{pick+1}"], offered["label"])
                    self.assertEqual(run.calls("ShowGearArt")[-1],
                                     {f"Id{i}": card["id"] for i, card in enumerate(offered_cards, 1)})
                    run.command(1 + pick)
                    run.tick()
                    self.assert_stage(run, 1, CLAIM)
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    request, = run.gear_requests()
                    self.assertEqual(request[6:8], [str(pick+1+(3 if mask & (1 << pick) else 0)), offered["id"]])
                    run.reply("granted")
                    run.tick()
                    self.assert_stage(run, 1, RETIRE)

    def test_rejected_trait_reopens_same_maps_and_repeated_commands_cannot_skip(self):
        run = Director()
        run.boot()
        options = run.calls("ShowChoices")[-1]
        run.trait_result = False
        run.command(2)
        run.tick()
        self.assert_stage(run, 1, SELECT)
        self.assertEqual(options, run.calls("ShowChoices")[-1])
        self.assertEqual(run.curtain, [True])
        self.assertEqual(run.state["RglTraitIds3745"], [])
        self.assertFalse(run.calls("RglRequestRoom"))
        run.trait_result = True
        run.fight(3)
        self.assertEqual(run.curtain, [True, False])
        self.assertEqual(run.state["RglTraitIds3745"], [run.stage_plan["rooms"][2]["boon"]])
        for _ in range(4):
            run.command(1)
            run.press("F2")
            run.tick()
        self.assert_stage(run, 1, FIGHT)
        run.defeat()
        run.collect()
        for _ in range(4):
            run.command(1)
            run.press("F2")
            run.tick()
        self.assert_stage(run, 1, RETIRE)
        run.drain()
        run.tick(times=4)
        self.assert_stage(run, 2, SELECT)
        self.assertEqual(len(run.calls("RglCloseRoom")), 1)
        self.assertEqual(len(run.calls("RglRequestRoom")), 1)
        self.assertFalse(run.calls("RequestRglExit3745"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

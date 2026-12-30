"""Feed one isolated backend plan through the actual director, combat and gear graphs.

The actor roster, health transitions, layer notifications and the player's
decisions are synthetic. No UE process, client or physical input is involved.
"""
import json
from pathlib import Path
import sys

Q = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Q / "tests/director"), str(Q / "ue_combat")]
from test_director import Director, RECEIPT, FIGHT, CLAIM, RETIRE, SELECT, REWARD, EXTRACT, REST, VICTORY
from test_combat_graph import CombatFixture, BOSS_ROOMS, CRYPT_BOSSES, RGL_CRYPT_BOSS_PATH, Subject

REST_STAGES = (3, 6, 9, 12)


def build_roster(stage, room, token, route):
    package = room["pathD"]
    boss = stage["kind"] == "boss" or (stage["kind"] == "choice" and room == stage["rooms"][2])
    scene = CombatFixture(package)
    scene.state["RglRoomToken"] = token
    ghost = scene.add(scene.persistent)
    scene.begin(package, boss="true" if boss else "false")
    monster = None
    name = None
    if boss:
        if package == RGL_CRYPT_BOSS_PATH:
            scene.choice = route
            group = Subject("BP_GameSpawnerGroup_C", scene.level)
            markers = [Subject("BP_GameSpawner_C", scene.level, parent=group) for _ in CRYPT_BOSSES]
            scene.marker_paths[scene.level.path + ".BP_GameSpawnerGroup_C_0"] = group
            scene.marker_paths.update({scene.level.path + ".BP_GameSpawner_C_" + str(n): p
                                       for n, p in enumerate(markers)})
            scene.run("PrepareRglCryptBoss")
            assert scene.field("CryptPrepared") == "true" and sum(m.live for m in markers) == 1
            assert scene.field("CryptBoss") == CRYPT_BOSSES[route]
            name = scene.field("CryptBoss")
        else:
            name, = BOSS_ROOMS[package]
        monster = scene.add(scene.level, "BP_" + name + "_Elite_C", ["Type.Monster.Class.Boss"])
    scene.stream.visible = True
    # Vary the number of real participants across stages. A preexisting
    # persistent outsider cannot be credited, even when it dies nearby.
    count = (stage["index"] * 5 + route * 3) % 14 + 1
    creatures = [scene.add([scene.level, scene.arch.level, scene.scene.level][n % 3])
                 for n in range(count)]
    scene.poll(0.25, ready=False)
    scene.poll(0.5)
    ghost.asc.add("Mode.Death")
    assert ghost not in scene.field("Owned")
    # Boss-room adds are still encounter occupants, but only bosses count
    # towards the victory objective in stages 5/10/15.
    assert all(actor in scene.field("Owned") for actor in creatures)
    assert scene.field("Observed") == (1 if boss else count), (stage["index"], scene.field("Observed"), count)
    return scene, creatures, monster, name


def report_battle(run, scene, seconds):
    scene.poll(seconds)
    def seal(Token):
        scene.run("SealRGLCombat", Token=Token)
        run.set("RglCombatSealed", scene.field("Sealed"))
        run.set("RglCombatCleared", scene.field("Cleared"))
    run.callbacks["SealRGLCombat"] = seal
    for key in ("Observed", "Dead", "Required", "Pending", "Cleared", "BossDead", "BossBound", "Sealed", "Fault"):
        run.set("RglCombat" + key, scene.field(key))
    run.tick(seconds=0.4)


def play(example):
    source = example["deck"]
    identity = {name: source[name] for name in ("matchKey", "generation", "planDigest")}
    fixture = dict(identity=identity, events=example["rows"], stages=source["stages"])
    run = Director(fixture, fixture, simulate_floor=False)
    route = example["route"]
    ending = example["outcome"]
    last = example["last"]
    boss_choices = set(example.get("bossChoices", (5, 10)))
    assert ending in ("cleared", "withdrawn", "death")
    assert 1 <= last <= 15 and (ending == "cleared") == (last == 15)
    assert route in range(3)
    assert boss_choices <= {5, 10}
    run.boot()
    requests = []
    floor_requests = []
    stages = []
    expected_traits = []
    refresh_budget = 1
    for n in range(1, last + 1):
        assert (run.stage, run.phase) == (n, SELECT)
        stage = run.stage_plan
        if n == 15:
            pick = 0
        elif n in (5, 10):
            pick = 2 if n in boss_choices else route % 2
        else:
            pick = (n - 1 + route) % 3
        card = stage["rooms"][pick]
        band = str(2021 + (n-1)//5)
        scope = [identity["matchKey"], str(identity["generation"]), identity["planDigest"],
                 str(n), stage["nonce"], str(pick+1), card["id"], source["deckDigest"]]
        ack = ["DND3745.RglFloor.Receipt.1", *scope, band]
        response = example["floorReceipts"][n-1] if "floorReceipts" in example else ack
        assert response == ack
        run.slots["DNDRglFloorAck3745_" + identity["matchKey"]] = response
        run.fight(1 + pick)
        assert run.phase == FIGHT and run.get_field("RoomId") == card["id"]
        if n != 15:
            expected_traits.append(card["boon"])
        assert run.state["RglTraitIds3745"] == expected_traits
        assert run.get_field("Band") == band
        sent = [call["rows"] for call in run.calls("SaveGameToSlot")
                if call["slot"] == "DNDRglFloorReq3745_" + identity["matchKey"]]
        assert len(sent) == n and sent[-1] == ["DND3745.RglFloor.Request.1", *scope]
        floor_requests.append(sent[-1])
        room_call = run.calls("RglRequestRoom")[-1]
        assert room_call["Token"] == stage["nonce"]
        for layer in ("A", "D", "S"):
            assert room_call["Path" + layer] == card["path" + layer]
        combat, enemies, boss, name = build_roster(stage, card, room_call["Token"], route)
        count = len(enemies)
        quota = (7 * count + 9) // 10
        report_battle(run, combat, 4)
        assert run.phase == FIGHT
        result = dict(stage=n, room=card["id"], choice=pick if n != 15 else None, enemies=count,
                      boss=name, required=1 if boss else quota)
        stages.append(result)
        if n == last and ending == "death":
            run.state["EndingRound3744"] = True
            run.direct("Stop")
            run.tick(seconds=1.0, times=3)
            assert not run.timers and not run.calls("RequestRglExit3745")
            break
        if boss:
            for subject in enemies:
                subject.asc.add("Mode.Death")
            report_battle(run, combat, 5)
            assert run.phase == FIGHT and combat.field("Boss") is boss
            boss.asc.add("Mode.Death")
        else:
            assert combat.field("Required") == quota
            for enemy in enemies[:quota - 1]:
                enemy.asc.add("Mode.Death")
            report_battle(run, combat, 5)
            assert run.phase == FIGHT
            enemies[quota - 1].asc.add("Mode.Death")
        report_battle(run, combat, 6)
        assert combat.field("Cleared") == "true" and combat.field("Sealed") == "true"
        if boss:
            assert combat.field("BossDead") == "true"
        if n == 15:
            assert run.phase == VICTORY
            assert stage["rewards"] == stage["rerolls"] == []
            run.tick(seconds=2.0, times=2)
            assert not run.calls("RequestRglExit3745")
            run.press("F2")
            run.tick()
            assert run.phase == VICTORY and run.get_field("ExitPrompt")
            run.press("F2")
            run.tick()
            assert run.phase == EXTRACT
            break
        if boss:
            refresh_budget += 2
        assert int(run.state["RglRefreshBudget3745"]) == refresh_budget
        result["refreshBudget"] = refresh_budget
        assert len(stage["rewards"]) == 3 and len(stage["rerolls"]) == 15
        assert all(card["kind"] == "gear" for card in stage["rewards"] + stage["rerolls"])
        assert run.phase == REWARD
        assert run.get_field("Compact") and run.state["RglInputCompact"]
        run.command(2)
        run.tick()
        assert run.phase == REWARD and run.get_field("Compact")
        run.press("F1")
        run.tick()
        assert not run.get_field("Compact")
        if n == last:
            assert ending == "withdrawn"
            run.command(7)
            run.tick()
            run.press("F1")
            run.tick()
            run.press("F2")
            run.tick()
            assert run.phase == REWARD and run.get_field("ExitPrompt")
            run.command(4)
            run.tick()
            assert run.phase == EXTRACT
            break
        pos = (n - 2 + route) % 3
        refresh_count = (n - 2 + route) // 3 % (refresh_budget + 1)
        if n == 1:
            pos = route
            refresh_count = 0
        elif n == last-1:
            pos = 2
            refresh_count = refresh_budget
        option = pos + 3 * refresh_count
        other_pos = (pos + 1) % 3
        if n % 2:
            run.command(7 + other_pos)
            run.tick()
        cards = stage["rewards"] + stage["rerolls"]
        for round_number in range(1, refresh_count + 1):
            run.command(7 + pos)
            run.tick()
            visible = run.calls("ShowChoices")[-1]
            assert visible["Title" + str(pos+1)] == cards[pos + 3 * round_number]["label"]
            assert visible["Title" + str(other_pos+1)] == cards[other_pos + (3 if n % 2 else 0)]["label"]
        if refresh_count == refresh_budget:
            run.command(7 + pos)
            run.tick()
            assert int(run.state["RglRefreshUsed" + str(pos+1) + "3745"]) == refresh_count
        item = cards[option]
        assert run.calls("ShowChoices")[-1]["Title" + str(pos+1)] == item["label"]
        result.update(reward=item["kind"], item=item["id"], option=option+1)
        run.command(1 + pos)
        run.tick()
        assert run.phase == CLAIM
        idx = len(requests)
        req = run.gear_requests()[-1]
        assert req[5:8] == [stage["nonce"], str(option+1), item["id"]]
        requests.append(req)
        if "receipts" in example:
            response = example["receipts"][idx]
            assert response[1:-1] == req[1:] and response[-1] == "granted"
            run.slots[RECEIPT + identity["matchKey"]] = response
        else:
            run.reply("granted")
        run.tick()
        assert run.phase == RETIRE
        assert len(run.calls("RglCloseRoom")) == n
        run.drain()
        if n in REST_STAGES:
            assert run.phase == REST and run.stage == n
            assert not run.calls("RequestRglExit3745")
            run.finish_rest()
            assert (run.stage, run.phase) == (n + 1, SELECT)
    assert len(requests) == len(run.gear_requests()) == last - 1
    terminal = None
    if ending != "death":
        terminal, = run.calls("RequestRglExit3745")
        assert terminal["Outcome"] == ending and int(terminal["Stage"]) == last
        assert terminal["StageNonce"] == run.stage_plan["nonce"]
        run.state["AbandonStairAccepted3745"] = True
        run.state["RglExitStatus3745"] = 3
        run.direct("Stop")
        assert not run.timers
    return dict(stages=stages, requests=requests, floorRequests=floor_requests, history=run.get_field("History"),
                terminal=terminal, claims=run.state["RglTraitIds3745"])


if __name__ == "__main__":
    values = json.loads(sys.stdin.buffer.read())
    sys.stdout.buffer.write(json.dumps(play(values), ensure_ascii=False).encode("utf-8"))

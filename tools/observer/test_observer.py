"""Offline regression tests. Never starts, writes to, or attaches to a game."""
import importlib.util
import json
import struct
from uuid import uuid4
import unittest

from hud import _rounded, _hash, _Frame, MASK
from client import delta
from recordings import FIRST, SECOND, archive, replay, table
from runner import Journal, Monitor, WORK
from telemetry import Attempt, LogFilter, Tail, public_hud, damage
from viewer import Cache

HUD = dict(name="Rowan", level=1, xp=74, life=[110, 110],
           stamina=[100, 100], ammo=[22, 22], zone="Trollmire (1)")


class FakeSource:
    def __init__(self):
        self.pid = 11
        self.value = HUD
        self.status = "ok"

    def poll(self):
        return self.value

    def close(self):
        self.pid = None
        self.value = None
        self.status = "offline"


class ZoneExport(unittest.TestCase):
    def test_rank_distribution_weights_observations(self):
        from export_linden import rank_distribution
        rows = [[5, "normal", "a", 3, 1, 2, 3, [1, 2, 3]],
                [5, "normal", "b", 1, 7, 7, 7, [7]],
                [6, "elite", "c", 1, 20, 20, 20, [20]]]
        self.assertEqual(list(rank_distribution(rows)), [
            [5, "normal", 4, 1, 1.75, 2.5, 4, 7],
            [6, "elite", 1, 20, 20, 20, 20, 20]])

    def test_sorcerer_hit_separates_blocked_values_and_ally(self):
        from export_linden import sorcerer_hit
        line = ("Linden's Shoot hits Argoniel for (604 to bones), 0 physical, "
                "10 light, 6 arcane, 8 light, 14 light, (61 to bones), 0 fire (37 total damage).")
        self.assertEqual(sorcerer_hit(line), ["Argoniel", "Linden's Shoot", 37, 0, 665, 0])
        self.assertEqual(sorcerer_hit("Linden's Vital Shot hits Elandar for 1999 physical damage.")[2], 1999)
        self.assertIsNone(sorcerer_hit("High Sun Paladin Aeryn hits Elandar for 78 light damage."))

    def test_named_quiver_with_capacity_and_next_change(self):
        from export_linden import shot_equipment
        old = "barbed quiver of elven-wood arrows of corruption (20/20, 58-81 power, 14 apr)"
        named = "Layilraldana (18/18, 58-81 power, 14 apr)"
        new = "quiver of dragonbone arrows of annihilation (20/20, 66-92 power, 21 apr)"
        bow = "elm longbow"
        for start, end in ((old, named), (named, new)):
            msg = f"Linden wears (replacing {start}): {end}."
            self.assertEqual(shot_equipment(msg, bow, start), (bow, end))
        self.assertEqual(shot_equipment("Linden wears: sword (11-16 power, 3 apr).",
                                         bow, new), (bow, new))

    def test_boss_rounded_percent_retains_highest_until_kill(self):
        run = Attempt(3, "Linden", zone="Vor Armoury (2)")
        for hp in (3612, 3620, 3619):
            run.emit("card", [35, "boss", "Warmaster Gnarg", hp, 100])
        run.emit("msg", "Linden's Shoot killed Warmaster Gnarg!")
        run.emit("card", [35, "boss", "Warmaster Gnarg", 3612, 100])
        for hp in (501, 502):
            run.emit("card", [35, "normal", "orc", hp, 100])
        self.assertEqual([s[5] for s in run.samples if s[-1]], [3620, 3612, 501, 502])

    def test_self_target_is_not_an_enemy(self):
        run = Attempt(3, "Linden")
        run.emit("card", [25, "elite", "Linden", 611, 100])
        run.emit("card", [27, "normal", "Ivywe, the injured seer", 400, 100])
        self.assertFalse(run.samples[-1][-1])
        self.assertEqual(run.summary()["enemies"], [])
        self.assertEqual(run.review, 0)

    def test_sanctum_allies_only_excluded_in_verified_encounter(self):
        run = Attempt(3, "Linden", zone="High Peak: The Sanctum")
        ally = [71, "elite_boss", "High Sun Paladin Aeryn", 10582, 100]
        run.emit("card", ally)
        run.emit("card", [66, "critter", "Mirror Image", 10424, 98])
        run.emit("card", [75, "elite_boss", "Elandar", 14340, 100])
        self.assertEqual([s[2] for s in run.summary()["enemies"]], ["Elandar"])
        self.assertEqual(run.non_enemy(ally[2]), "友方援军")
        run.record_card(ally, 10, "Other zone", [])
        self.assertTrue(run.samples[-1][-1])
        self.assertIsNone(Attempt(4, "Linden", zone=run.zone).non_enemy(ally[2]))

    def test_sorcerers_one_full_reading_each_across_long_fight(self):
        run = Attempt(3, "Linden", zone="High Peak: The Sanctum")
        for count, name, hp in [(1, "Argoniel", 16637), (1, "Elandar", 14340),
                                (775, "Argoniel", 16647), (790, "Argoniel", 16647),
                                (1700, "Elandar", 14340)]:
            run.record_card([75, "elite_boss", name, hp, 100], count, run.zone, [])
        self.assertEqual([s[5] for s in run.samples if s[-1]], [14340, 16647])
        self.assertEqual(len(run.samples), 5)

    def test_delayed_target_cannot_count_its_own_kill(self):
        from runner import CardTimeline
        log = CardTimeline()
        run = Attempt(3, "Linden", zone="Dreadfell (7)", level=24)
        card = [33, "normal", "skeleton archer", 492, 100]
        run.emit("card", card)
        log.mark(900, run)
        run.emit("msg", "Welcome to level 25 [Linden].")
        run.emit("msg", "Linden's Vital Shot killed Skeleton archer!")
        log.mark(1260, run)
        count, level = log.at("1000000910.png", run)
        self.assertEqual(log.at("10000009100001.png", run), (count, level))
        self.assertEqual(level, 24)
        run.record_card(card, count, run.zone, run.recent)
        self.assertFalse(run.samples[-1][-1])
        count, level = log.at("1000001261.png", run)
        self.assertEqual(level, 25)
        run.record_card(card, count, run.zone, run.recent)
        self.assertTrue(run.samples[-1][-1])
        self.assertEqual(run.kills, 1)

    def test_delayed_shot_damage_across_two_level_notices(self):
        from export_linden import pending_level
        prior = None
        for msg in ("Welcome to level 4 [Linden].", "Welcome to level 5 [Linden].",
                    "Linden has 6 stat point(s).", "Linden's Shoot hits Prox the Mighty for 65 physical damage."):
            prior = pending_level(prior, "msg", msg)
        self.assertEqual(prior, 3)
        self.assertIsNone(pending_level(prior, "msg", "Linden shoots!"))
        self.assertIsNone(pending_level(prior, "clock", "20:11"))
        self.assertEqual(pending_level(None, "msg", "Welcome to level 25 [Linden]."), 24)

    def test_zone_detail_uses_totals_and_allows_overlap(self):
        from export_linden import zone_detail
        msgs = " / ".join(["Linden's Volley hits Something for 17 physical damage.",
                           "Something hits Something for 100 fire damage.",
                           "Something hits Linden for (46 absorbed), 0 fire (0 total damage).",
                           "Wolf hits Linden for 4 physical, 6 fire (10 total damage).",
                           "Wolf hits Linden for 5 physical damage."])
        timing = [("A", 9, "", "", 60, 17, msgs), ("A", 9, "", "", 180, 0, "")]
        self.assertEqual(list(zone_detail(timing)), [[9, "A", 240, 3, 15, 10, 6.25, 17, 17]])

    def test_weighted_zone_output_keeps_zero_damage_and_splits_levels(self):
        from export_linden import zone_output
        timing = [
            ("A", 9, "", "", 60, 240, ""),
            ("B", 9, "", "", 60, 120, ""),
            ("A", 9, "", "", 180, 0, ""),
            ("A", 10, "", "", 120, 420, ""),
        ]
        self.assertEqual(list(zone_output(timing)), [
            [9, "A", 2, 240, 240, 100, 1],
            [9, "B", 1, 60, 120, 200, 2],
            [10, "A", 1, 120, 420, 350, 3.5],
        ])


class Safety(unittest.TestCase):
    def test_stale_mouse_key_does_not_hide_the_next_hud_field(self):
        key = b"res:shield"
        h = _hash(key)
        base = 0x40000
        first, second = base + (h & 1) * 24, base + (1 - (h & 1)) * 24
        expected = struct.pack("<II", 0x50000, MASK - 11)
        data = {
            (first + 8, 12): struct.pack("<III", 0x20000, MASK - 4, second),
            (0x20000, 16): bytes(16),
            (second + 8, 12): struct.pack("<III", 0x30000, MASK - 4, 0),
            (0x30000, 16): struct.pack("<5xB2xII", 4, h, len(key)),
            (0x30010, len(key)): key,
            (second, 8): expected,
        }
        frame = _Frame(lambda addr, size: data[addr, size])
        frame.tables[0x10000] = base, 1
        self.assertEqual(frame._field(0x10000, key), expected)

    def test_whitelist(self):
        data = (b"[DEBUG] unseen boss 55123\nThe time is 09:23.\n"
                b"[LOG]\t#WHITE#Something#LAST# hits Rowan for 3 damage.\n"
                b"[LOG]\t#00FF80##UID:7319:0#iron mace#LAST#\n"
                b"[LOG][debug]\tnever visible\n[LOG]\tUID:999 leaked\n"
                b"[LOG]\tDo not persist 0xDEADBEEF\nUpdating zone name\tTrollmire (1)\n")
        self.assertEqual(LogFilter().parse(data), [
            ("msg", "Something hits Rowan for 3 damage."), ("msg", "iron mace"), ("zone", "Trollmire (1)")])

    def test_temporal_context(self):
        f = LogFilter()
        self.assertEqual(f.parse(b"[LOG]\tToday is the 13th...\r\n"), [])
        self.assertEqual(f.parse(b"The time is 09:23.\r\n"), [("clock", "09:23")])
        self.assertEqual(f.parse(b"[LOG]\tToday is the 13th...\n\nThe time is 09:23.\n"), [])
        self.assertEqual(f.parse(b"[LOG]\ttemporary\n[LOG][remove]\t1277\ttemporary\n"), [])

    def test_fail_closed(self):
        self.assertEqual(public_hud(HUD), HUD)
        for key, value in [("map", "hidden"), ("xp", 74.62), ("ammo", [2.1, 4]),
                           ("level", True), ("name", "#UID:232#Hidden"), ("life", [1, 0])]:
            self.assertIsNone(public_hud({**HUD, key: value}))
        self.assertEqual(_rounded(109.5), 110)
        self.assertEqual(_rounded(-.5), -1)
        self.assertEqual(_hash(b"game"), 2468344471)


class Numbers(unittest.TestCase):
    def test_archive(self):
        for number, expected in [(1, (21, 1101, 854, 624, 381)), (2, (1, 23, 25, 22, 12))]:
            a = archive(number)
            self.assertEqual((a.level, a.kills, len(a.samples), sum(i[-1] for i in a.samples),
                              len(a.summary()["enemies"])), expected)
            self.assertEqual(a.dead, number == 1)
        old = archive(1)
        self.assertIsNone(old.levels[1]["turn"])
        self.assertEqual(old.levels[20]["dps"], 2.5045)

    def test_second_run_full_replay(self):
        events = list(replay())
        self.assertEqual(len(events), 366)
        a = Attempt(2)
        for event in events:
            a.emit(*event)
        self.assertEqual(a.kills, 23)
        self.assertEqual(a.levels[1], {"level": 1, "dps": .2479, "seconds": 4680, "total": 1160, "turn": 24.79})

    def test_time_crosses_midnight(self):
        a = Attempt(1, zone="Trollmire (1)")
        a.tick("23:59")
        a.emit("msg", "Rowan's Shoot hits Wolf for 194 physical, 13 nature (208 total damage).")
        a.emit("msg", "Welcome to level 2 [Rowan].")
        a.tick("00:01")
        self.assertEqual(a.levels[1]["total"], 208)
        self.assertEqual(a.levels[1]["seconds"], 120)
        for text in ["Ran for 3 turns", "Rested for 2 turns", "Saving done."]:
            a.tick("01:00")
            a.emit("msg", text)
            a.tick("01:01")
        a.tick("02:00")
        a.emit("zone", "Trollmire (2)")
        a.tick("02:01")
        self.assertNotIn(2, a.levels)
        self.assertIsNone(damage("Wolf hits Rowan for 8 physical damage.", "Rowan"))
        self.assertEqual(damage("Bleeding from Rowan hits Wolf for 7 physical damage.", "Rowan"), 7)

    def test_nearby_repeats_and_partial(self):
        a = Attempt(1)
        row = [3, "normal", "wolf", 51, 100]
        a.emit("card", row)
        a.emit("card", row)
        a.emit("card", [3, "normal", "wolf", 30, 59])
        a.emit("msg", "Rowan's Shoot killed Wolf!")
        a.emit("card", row)
        a.emit("card", None)
        self.assertEqual([r[-1] for r in a.samples], [True, False, False, True])
        self.assertEqual(a.review, 1)

    @unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "optional OCR")
    def test_unseen_cards(self):
        from cards import Reader
        reader = Reader([FIRST])
        valid = 0
        for row in table(SECOND / "enemy-observations.csv"):
            pred = reader.read(SECOND / row["面板截图"])
            if pred:
                self.assertEqual(pred, [int(row["敌人等级"]), row["位阶"], row["单位"],
                                        int(row["面板当前生命"]), int(row["面板百分比"])])
                valid += 1
        self.assertGreaterEqual(valid, 18)


class Continuity(unittest.TestCase):
    def setUp(self):
        WORK.mkdir(parents=True, exist_ok=True)
        tmp = WORK / ("fixture-" + uuid4().hex)
        tmp.mkdir()
        self.addCleanup(tmp.rmdir)
        self.log = tmp / "te4_log.txt"
        self.log.touch()
        self.journal = tmp / "public.jsonl"
        self.addCleanup(self.log.unlink, missing_ok=True)
        self.addCleanup(self.journal.unlink, missing_ok=True)

    def add(self, s):
        with self.log.open("ab") as f:
            f.write(s.encode())

    def monitor(self, source=None):
        return Monitor(source=source or FakeSource(), log=self.log, journal=self.journal, cards=None)

    def test_reused_offset_retains_only_the_available_screenshot(self):
        journal = Journal(self.journal)
        card = "1018656894.png"
        journal.write({"events": [["card", [card, 1, [28, "normal", "stone troll", 582, 100]]],
                                  ["msg", "Linden uses Volley."]]})
        journal.write({"events": [["card", [card, 2, None]], ["card", ["10186568940001.png", 3, None]]]})
        self.assertEqual([len(row["events"]) for row in journal.replay_batches()], [1, 2])
        self.assertEqual([len(row["events"]) for row in journal.batches()], [2, 2])

    def test_partial_and_truncation(self):
        f = Tail(self.log)
        self.add("[LOG]\tvisible")
        self.assertEqual(f.poll()[1], [])
        self.add(" text\r\n")
        self.assertEqual(f.poll()[1], [("msg", "visible text")])
        self.assertEqual(f.poll()[1], [])
        self.log.write_bytes(b"[LOG]\treplaced log even longer\n")
        self.assertEqual(f.poll(), (True, [("msg", "replaced log even longer")]))
        self.log.write_bytes(b"")
        self.assertEqual(f.poll(), (True, []))

    def test_dashboard_live_separation_and_resume(self):
        m = self.monitor()
        self.add("[debug]\tcannot-use-this\n[LOG]\tRowan's Shoot killed Wolf!\n")
        m.step()
        self.assertEqual(m.run.kills, 24)
        self.assertEqual(m.observe()["hud"], HUD)
        self.assertEqual(m.observe()["events"], [])
        self.add("[LOG]\t#WHITE#Something#LAST# misses Rowan.\n[LOG][remove]\t81\tcannot-use-this\n")
        m.step()
        self.assertEqual(m.observe()["events"][-1][2], "Something misses Rowan.")
        self.assertNotIn("cannot-use-this", self.journal.read_text(encoding="utf8"))
        self.assertNotIn("enemies", m.observe())
        self.assertNotIn("levels", m.observe())
        self.add("[LOG][remove]\t222\t#WHITE#Something#LAST# misses Rowan.\n")
        m.step()
        self.assertEqual(m.observe()["events"], [])
        m.source.value = {**HUD, "secret": 55}
        m.step()
        self.assertTrue(m.observe()["hold"])
        self.assertIsNone(m.observe()["hud"])
        m.source.close()
        m.step()
        self.assertEqual(m.observe()["events"], [])
        self.assertIsNone(m.observe()["hud"])
        self.assertEqual(m.panel()["runs"][-1]["hud"], HUD)
        restarted = self.monitor()
        restarted.step()
        self.assertEqual(restarted.run.kills, 24)
        self.assertFalse(restarted.observe()["hold"])

    def test_same_name_after_death(self):
        m = self.monitor()
        m.step()
        self.add("[LOG]\tRowan the level 1 cornac archer was slain on level 1 of Trollmire.\n")
        m.step()
        self.assertTrue(m.observe()["hold"])
        self.add("[LOG]\tCharacter control switched to Rowan.\n" * 2)
        m.step()
        self.assertEqual(len(m.runs), 3)
        self.assertEqual(m.run.kills, 0)
        self.assertFalse(m.run.dead)
        self.assertEqual(m.run.levels, {})
        self.assertFalse(any("slain" in e[2] for e in m.observe()["events"]))

    def test_exploration_and_manual_review(self):
        m = self.monitor()
        m.accept("session", None)
        m.accept("msg", "Character control switched to Linden.")
        m.accept("hud", {**HUD, "name": "Linden"})
        m.accept("card", ["123.png", 2, None])
        before = m.observe()
        m.review_path = self.log.with_suffix(".txt.review")
        self.addCleanup(m.review_path.unlink, missing_ok=True)
        m.review_path.write_text("123 13 boss 748 100 The Shade\n", encoding="utf8")
        self.assertTrue(m.refresh_reviews())
        self.assertFalse(m.refresh_reviews())
        self.assertEqual(before, m.observe())
        self.assertEqual(m.run.review, 0)
        self.assertEqual(m.run.samples[-1][2:], [13, "boss", "The Shade", 748, 100, True])
        m.accept("msg", "Linden the level 1 cornac archer was slain on level 1 of Trollmire.")
        m.accept("msg", "Character control switched to Linden.")
        self.assertEqual(m.run.deaths, 1)
        self.assertFalse(m.run.dead)
        self.assertEqual(m.run.number, 3)

    def test_load_without_character_control_line(self):
        source = FakeSource()
        source.value = {**HUD, "name": "ObserverTest", "xp": 0, "zone": "Trollmire (2)"}
        m = self.monitor(source)
        self.add("Updating zone name\tTrollmire (2)\n")
        m.step()
        self.assertEqual(m.observe()["hud"], source.value)
        self.assertEqual(m.run.name, "ObserverTest")
        self.assertEqual(m.run.kills, 0)
        self.assertEqual(m.runs[1].kills, 23)
        self.assertEqual(m.runs[1].zone, "Trollmire (1)")
        self.assertEqual(m.run.zone, "Trollmire (2)")
        source.value = {**HUD, "name": "Temporary actor"}
        m.step()
        self.assertTrue(m.observe()["hold"])
        self.assertEqual(len(m.runs), 3)

    def test_crash_recovery(self):
        j = Journal(self.journal)
        j.write({"n": 1})
        with self.journal.open("ab") as f:
            f.write(b'{"incomplete":')
        self.assertEqual(list(j.batches()), [{"n": 1}])
        j.write({"n": 2})
        self.assertEqual(list(j.batches()), [{"n": 1}, {"n": 2}])

    def test_slow_sampler(self):
        m = self.monitor()
        m.step()
        c = Cache(m)
        code, data = c.read(True, "")
        self.assertEqual(code, 200)
        self.assertFalse(json.loads(data)["hold"])
        c.last -= 4
        self.assertEqual(c.read(True, "")[0], 503)

    def test_incremental_consumer(self):
        m = self.monitor()
        m.step()
        first = m.observe()
        self.assertEqual(delta(None, first)["review"], "baseline")
        self.add("[LOG]\tWolf misses Rowan.\n")
        m.step()
        second = m.observe()
        change = delta(first, second)
        self.assertFalse(change["hold"])
        self.assertEqual(change["events"], [[1, "msg", "Wolf misses Rowan."]])
        self.assertEqual(delta(second, second)["events"], [])
        self.add("[LOG]\tPublic event.\n" * 112)
        m.step()
        gap = delta(second, m.observe())
        self.assertTrue(gap["hold"])
        self.assertEqual(gap["review"], "gap")
        self.assertEqual(gap["events"], [])
        self.log.write_bytes(b"[LOG]\tLog reset.\n")
        m.step()
        self.assertEqual(delta(second, m.observe())["review"], "reconnect")


if __name__ == "__main__":
    unittest.main()

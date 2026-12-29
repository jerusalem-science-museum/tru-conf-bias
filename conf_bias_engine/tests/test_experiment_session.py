import unittest
from dataclasses import FrozenInstanceError, replace
from itertools import permutations
from pathlib import Path

from conf_bias_engine.experiment_content import ExperimentDefinition, Item, LocalizedText, Rule
from conf_bias_engine.experiment_session import ExperimentSession, SessionPhase, TileTest


class ExperimentSessionTests(unittest.TestCase):
    def setUp(self):
        self.parrot = Item("parrot", Path("parrot.png"), ("00123456",))
        self.elephant = Item("elephant", Path("elephant.png"), ("04A10B7F", "04B20C8E"))
        self.tree = Item("tree", Path("tree.png"), ("04C30D9F",))
        examples = tuple(Item(name, Path(f"{name}.png"), ()) for name in ("eagle", "owl", "dove"))
        birds = Rule(
            "birds",
            LocalizedText("ציפורים", "الطيور", "Birds"),
            frozenset({"eagle", "owl", "dove", "parrot"}),
        )
        animals = Rule(
            "animals", LocalizedText("בעלי חיים", "الحيوانات", "Animals"), birds.members | {"elephant"}
        )
        living = Rule(
            "living", LocalizedText("יצורים חיים", "كائنات حية", "Living things"), animals.members | {"tree"}
        )
        flying = Rule(
            "flying", LocalizedText("דברים שעפים", "أشياء تطير", "Flying things"), birds.members
        )
        self.definition = ExperimentDefinition(
            name="birds_and_animals",
            examples=examples,
            correct_rule=animals,
            options=(birds, animals, living, flying),
        )
        self.session = ExperimentSession(self.definition)

    def fill_slots(self, session):
        for slot, item in enumerate((self.parrot, self.elephant, self.tree)):
            self.assertIsNotNone(session.test_tile(slot, item.rfid_uids[0], item))
        self.assertIs(session.phase, SessionPhase.CHOOSING)

    def test_new_session_is_ready_with_read_only_properties(self):
        self.assertIs(self.session.definition, self.definition)
        self.assertIs(self.session.phase, SessionPhase.READY)
        for field in ("definition", "phase"):
            with self.assertRaises(AttributeError):
                setattr(self.session, field, None)
        for field in ("slots", "selected_rule", "test_count"):
            self.assertFalse(hasattr(self.session, field))

    def test_can_test_slot_checks_bounds_and_occupancy_without_recording_a_test(self):
        self.assertFalse(self.session.can_test_slot(-1))
        self.assertFalse(self.session.can_test_slot(3))
        for slot in (2, 0, 1):
            self.assertTrue(self.session.can_test_slot(slot))
            self.assertIsNotNone(self.session.test_tile(slot, "00123456", self.parrot))
            self.assertFalse(self.session.can_test_slot(slot))
        self.assertIs(self.session.phase, SessionPhase.CHOOSING)
        self.session.select_answer(1)
        self.assertFalse(any(self.session.can_test_slot(slot) for slot in range(3)))

    def test_each_slot_order_counts_matches_and_nonmatches(self):
        tiles = (self.parrot, self.elephant, self.tree)
        phases = (SessionPhase.TESTING, SessionPhase.TESTING, SessionPhase.CHOOSING)
        for order in permutations(range(3)):
            with self.subTest(order=order):
                session = ExperimentSession(self.definition)
                for slot, expected_phase in zip(order, phases):
                    item = tiles[slot]
                    uid = item.rfid_uids[0]
                    test = session.test_tile(slot, uid, item)
                    self.assertIsInstance(test, TileTest)
                    self.assertIs(test.item, item)
                    self.assertEqual(test.uid, uid)
                    self.assertIs(test.fits, item is not self.tree)
                    self.assertIs(session.phase, expected_phase)

    def test_tile_test_is_frozen(self):
        test = self.session.test_tile(0, self.parrot.rfid_uids[0], self.parrot)
        with self.assertRaises(FrozenInstanceError):
            setattr(test, "fits", False)

    def test_repeated_or_changed_tile_in_filled_slot_does_not_advance_play(self):
        uid = self.parrot.rfid_uids[0]
        self.assertIsNotNone(self.session.test_tile(2, uid, self.parrot))
        self.assertIsNone(self.session.test_tile(2, uid, self.parrot))
        self.assertIsNone(self.session.test_tile(2, self.tree.rfid_uids[0], self.tree))
        self.assertIsNotNone(self.session.test_tile(0, self.tree.rfid_uids[0], self.tree))
        self.assertIs(self.session.phase, SessionPhase.TESTING)
        self.assertIsNotNone(self.session.test_tile(1, self.elephant.rfid_uids[0], self.elephant))
        self.assertIs(self.session.phase, SessionPhase.CHOOSING)

    def test_same_uid_in_different_slots_counts_each_time(self):
        uid = self.parrot.rfid_uids[0]
        for slot in range(3):
            self.assertTrue(self.session.test_tile(slot, uid, self.parrot).fits)
        self.assertIs(self.session.phase, SessionPhase.CHOOSING)
        birds = self.session.select_answer(0)
        self.assertIs(birds, self.definition.options[0])
        self.assertFalse(self.definition.is_correct_answer(birds))

    def test_two_copies_share_an_item_and_keep_their_exact_uids(self):
        first_uid, second_uid = self.elephant.rfid_uids
        first = self.session.test_tile(1, first_uid, self.elephant)
        second = self.session.test_tile(0, second_uid, self.elephant)
        self.assertIs(first.item, second.item)
        self.assertEqual((first.uid, second.uid), (first_uid, second_uid))
        self.assertIs(self.session.phase, SessionPhase.TESTING)
        self.session.test_tile(2, self.tree.rfid_uids[0], self.tree)
        self.assertIs(self.session.phase, SessionPhase.CHOOSING)

    def test_invalid_slots_leave_all_positions_available(self):
        for slot in (-1, 3):
            self.assertIsNone(self.session.test_tile(slot, self.parrot.rfid_uids[0], self.parrot))
            self.assertIs(self.session.phase, SessionPhase.READY)
        self.fill_slots(self.session)

    def test_early_answers_are_ignored_and_never_queued(self):
        for slot, item in enumerate((self.tree, self.parrot, self.elephant)):
            self.assertIsNone(self.session.select_answer(0))
            self.session.test_tile(slot, item.rfid_uids[0], item)
        self.assertIs(self.session.phase, SessionPhase.CHOOSING)
        self.assertIs(self.session.select_answer(1), self.definition.correct_rule)

    def test_invalid_buttons_leave_the_choice_open(self):
        self.fill_slots(self.session)
        for button in (-1, 4):
            self.assertIsNone(self.session.select_answer(button))
            self.assertIs(self.session.phase, SessionPhase.CHOOSING)
        self.assertIs(self.session.select_answer(1), self.definition.correct_rule)

    def test_extra_option_does_not_enable_a_fifth_button(self):
        options = self.definition.options
        extra = replace(options[0], name="extra")
        session = ExperimentSession(replace(self.definition, options=(*options, extra)))
        self.fill_slots(session)
        self.assertIsNone(session.select_answer(4))
        self.assertIs(session.select_answer(3), options[3])

    def test_each_button_selects_its_authored_rule_and_ends_play(self):
        options = self.definition.options
        for order in (options, tuple(reversed(options))):
            definition = replace(self.definition, options=order)
            for button, rule in enumerate(order):
                with self.subTest(button=button, rule=rule.name):
                    session = ExperimentSession(definition)
                    self.fill_slots(session)
                    selected = session.select_answer(button)
                    self.assertIs(selected, rule)
                    self.assertIs(definition.is_correct_answer(selected), rule is definition.correct_rule)
                    self.assertIs(session.phase, SessionPhase.RESULT)
                    self.assertIsNone(session.select_answer((button + 1) % len(order)))
                    self.assertIs(session.phase, SessionPhase.RESULT)

    def test_late_detections_leave_choices_and_result_unchanged(self):
        self.fill_slots(self.session)
        self.assertIsNone(self.session.test_tile(0, self.tree.rfid_uids[0], self.tree))
        self.assertIs(self.session.phase, SessionPhase.CHOOSING)
        self.session.select_answer(0)
        self.assertIsNone(self.session.test_tile(1, self.parrot.rfid_uids[0], self.parrot))
        self.assertIs(self.session.phase, SessionPhase.RESULT)

    def test_next_session_reuses_only_the_definition(self):
        self.fill_slots(self.session)
        self.session.select_answer(0)
        next_session = ExperimentSession(self.definition)
        self.assertIs(next_session.definition, self.session.definition)
        self.assertIs(next_session.phase, SessionPhase.READY)
        self.fill_slots(next_session)
        self.assertIs(next_session.select_answer(1), self.definition.correct_rule)
        self.assertIsNone(self.session.select_answer(1))
        self.assertIs(self.session.phase, SessionPhase.RESULT)

import unittest
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

from conf_bias_engine.experiment_content import ExperimentDefinition, Item, LocalizedText, Rule


class ExperimentContentTests(unittest.TestCase):
    def setUp(self):
        eagle = Item("eagle", Path("images/eagle.png"), ())
        owl = Item("owl", Path("images/owl.png"), ())
        dove = Item("dove", Path("images/dove.png"), ())
        self.parrot = Item("parrot", Path("images/parrot.png"), ("00123456",))
        self.elephant = Item("elephant", Path("images/elephant.png"), ("04A10B7F", "04B20C8E"))
        self.tree = Item("tree", Path("images/tree.png"), ("04C30D9F",))

        birds = Rule(
            "birds",
            LocalizedText("ציפורים", "الطيور", "Birds"),
            frozenset({"eagle", "owl", "dove", "parrot"}),
        )
        animals = Rule(
            "animals",
            LocalizedText("בעלי חיים", "الحيوانات", "Animals"),
            frozenset({"eagle", "owl", "dove", "parrot", "elephant"}),
        )
        living_things = Rule(
            "living_things",
            LocalizedText("יצורים חיים", "الكائنات الحية", "Living things"),
            frozenset({"eagle", "owl", "dove", "parrot", "elephant", "tree"}),
        )
        flying_things = Rule(
            "flying_things",
            LocalizedText("דברים שעפים", "أشياء تطير", "Things that fly"),
            frozenset({"eagle", "owl", "dove", "parrot"}),
        )
        self.things_in_nature = Rule(
            "things_in_nature",
            LocalizedText("דברים בטבע", "أشياء في الطبيعة", "Things in nature"),
            frozenset(),
        )
        self.definition = ExperimentDefinition(
            name="birds_and_animals",
            examples=(eagle, owl, dove),
            correct_rule=animals,
            options=(birds, animals, living_things, flying_things, self.things_in_nature),
        )

    def test_digital_item_has_a_relative_image_path_and_no_uids(self):
        eagle = self.definition.examples[0]
        self.assertEqual(eagle.image, Path("images/eagle.png"))
        self.assertEqual(eagle.rfid_uids, ())

    def test_physical_copies_retain_exact_uids(self):
        self.assertEqual(self.elephant.rfid_uids, ("04A10B7F", "04B20C8E"))
        self.assertEqual(self.parrot.rfid_uids, ("00123456",))

    def test_rule_accepts_items_by_name(self):
        animals = self.definition.correct_rule
        self.assertTrue(animals.accepts(self.parrot))
        self.assertTrue(animals.accepts(self.elephant))
        self.assertFalse(animals.accepts(self.tree))

    def test_rule_with_no_members_rejects_items(self):
        self.assertFalse(self.things_in_nature.accepts(self.tree))

    def test_definition_preserves_display_order_and_shares_the_correct_rule(self):
        self.assertEqual([item.name for item in self.definition.examples], ["eagle", "owl", "dove"])
        self.assertEqual(
            [rule.name for rule in self.definition.options],
            ["birds", "animals", "living_things", "flying_things", "things_in_nature"],
        )
        self.assertIs(self.definition.correct_rule, self.definition.options[1])

    def test_only_animals_is_correct_among_the_five_options(self):
        for rule in self.definition.options:
            with self.subTest(rule=rule.name):
                self.assertEqual(self.definition.is_correct_answer(rule), rule.name == "animals")

    def test_answer_depends_only_on_rule_name(self):
        animals = self.definition.correct_rule
        relabeled = replace(animals, text=LocalizedText("חיות", "حيوانات", "Animals (renamed)"))
        self.assertTrue(self.definition.is_correct_answer(relabeled))
        self.assertFalse(self.definition.is_correct_answer(replace(animals, name="other")))

    def test_content_fields_are_frozen(self):
        animals = self.definition.correct_rule
        for obj, field in (
            (animals.text, "en"),
            (self.elephant, "name"),
            (animals, "name"),
            (self.definition, "name"),
        ):
            with self.subTest(content=type(obj).__name__):
                with self.assertRaises(FrozenInstanceError):
                    setattr(obj, field, "changed")

    def test_content_uses_immutable_collections(self):
        self.assertIsInstance(self.elephant.rfid_uids, tuple)
        self.assertIsInstance(self.definition.examples, tuple)
        self.assertIsInstance(self.definition.options, tuple)
        self.assertIsInstance(self.definition.correct_rule.members, frozenset)

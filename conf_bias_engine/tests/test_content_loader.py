import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

import yaml

from conf_bias_engine.content_loader import ContentLoadError, load_content
from conf_bias_engine.experiment_content import LocalizedText


ITEMS = """\
eagle: {image: images/eagle.png, rfid_uids: []}
owl: {image: images/owl.png, rfid_uids: []}
dove: {image: images/dove.png, rfid_uids: []}
parrot: {image: images/parrot.png, rfid_uids: ["00123456"]}
elephant: {image: images/elephant.png, rfid_uids: ["04A10B7F", "04B20C8E"]}
tree: {image: images/tree.png, rfid_uids: ["04C30D9F"]}
"""

RULES = """\
birds:
  text: {he: "ציפורים", ar: "الطيور", en: "Birds"}
  members: [eagle, owl, dove, parrot]
animals:
  text: {he: "בעלי חיים", ar: "الحيوانات", en: "Animals"}
  members: [eagle, owl, dove, parrot, elephant]
living:
  text: {he: "יצורים חיים", ar: "الكائنات الحية", en: "Living things"}
  members: [eagle, owl, dove, parrot, elephant, tree]
flying:
  text: {he: "דברים שעפים", ar: "أشياء تطير", en: "Things that fly"}
  members: []
nature:
  text: {he: "דברים בטבע", ar: "أشياء في الطبيعة", en: "Things in nature"}
  members: []
"""

EXPERIMENT = """\
name: birds_and_animals
examples: [eagle, owl, dove]
correct_rule: animals
options: [birds, animals, living, flying]
"""


class ContentLoaderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.items = self.root / "items.yaml"
        self.rules = self.root / "rules.yaml"
        self.experiments = self.root / "experiments"
        self.experiments.mkdir()
        self.first = self.experiments / "first.yaml"
        self.items.write_text(ITEMS, encoding="utf-8")
        self.rules.write_text(RULES, encoding="utf-8")
        self.first.write_text(EXPERIMENT, encoding="utf-8")

    def assert_load_fails(self, path, *details):
        with self.assertLogs("experiment", level="ERROR") as logs:
            with self.assertRaises(ContentLoadError) as caught:
                load_content(self.root)
        message = str(caught.exception)
        self.assertEqual([record.getMessage() for record in logs.records], [message])
        self.assertIn(str(path), message)
        for detail in details:
            self.assertIn(detail, message)
        return caught.exception

    def test_loads_catalogs_and_uid_lookup_without_artwork(self):
        content = load_content(self.root)
        self.assertEqual(len(content.items_by_name), 6)
        self.assertEqual(len(content.rules_by_name), 5)
        eagle = content.items_by_name["eagle"]
        self.assertEqual(eagle.image, Path("images/eagle.png"))
        self.assertEqual(eagle.rfid_uids, ())
        self.assertEqual(set(content.items_by_uid), {"00123456", "04A10B7F", "04B20C8E", "04C30D9F"})
        self.assertIs(content.items_by_uid["00123456"], content.items_by_name["parrot"])
        elephant = content.items_by_name["elephant"]
        self.assertEqual(elephant.rfid_uids, ("04A10B7F", "04B20C8E"))
        for uid in elephant.rfid_uids:
            self.assertIs(content.items_by_uid[uid], elephant)
        self.assertIsNone(content.items_by_uid.get("FFFFFFFF"))

        animals = content.rules_by_name["animals"]
        self.assertEqual(animals.text, LocalizedText("בעלי חיים", "الحيوانات", "Animals"))
        self.assertTrue(animals.accepts(elephant))
        self.assertFalse(animals.accepts(content.items_by_name["tree"]))

    def test_four_options_preserve_button_order_from_a_larger_catalog(self):
        content = load_content(self.root)
        definition = content.experiments[0]
        self.assertIn("nature", content.rules_by_name)
        self.assertEqual(
            [rule.name for rule in definition.options], ["birds", "animals", "living", "flying"]
        )
        self.assertIs(definition.correct_rule, definition.options[1])

    def test_empty_member_lists_become_frozen_empty_sets(self):
        content = load_content(self.root)
        for name in ("nature", "flying"):
            members = content.rules_by_name[name].members
            self.assertIsInstance(members, frozenset)
            self.assertEqual(members, frozenset())

    def test_members_must_be_a_list(self):
        for field in ("members:", "members: null", "members: eagle"):
            with self.subTest(field=field):
                data = RULES.replace("members: []", field, 1)
                self.rules.write_text(data, encoding="utf-8")
                self.assert_load_fails(self.rules, "flying", "members", "[]")

    def test_discovers_only_direct_yaml_files_and_reuses_shared_objects(self):
        # Create a second experiment whose filename sorts before the first one.
        (self.experiments / "another.yaml").write_text(
            "name: other\nexamples: [dove, owl, eagle]\ncorrect_rule: birds\n"
            "options: [living, nature, birds, animals]\n",
            encoding="utf-8",
        )
        (self.experiments / "notes.txt").write_text("ignored", encoding="utf-8")
        nested = self.experiments / "drafts"
        nested.mkdir()
        (nested / "unfinished.yaml").write_text("ignored", encoding="utf-8")

        content = load_content(self.root)
        self.assertIsInstance(content.experiments, tuple)
        other, original = content.experiments
        self.assertEqual((other.name, original.name), ("other", "birds_and_animals"))
        self.assertEqual(tuple(item.name for item in other.examples), ("dove", "owl", "eagle"))
        self.assertEqual(
            tuple(rule.name for rule in other.options), ("living", "nature", "birds", "animals")
        )
        self.assertIs(other.examples[2], original.examples[0])
        self.assertIs(original.examples[0], content.items_by_name["eagle"])
        self.assertIs(original.correct_rule, original.options[1])
        self.assertIs(original.correct_rule, other.options[3])
        self.assertIs(original.correct_rule, content.rules_by_name["animals"])
        self.assertIs(other.correct_rule, other.options[2])

    def test_result_and_all_three_lookups_are_read_only(self):
        content = load_content(self.root)
        with self.assertRaises(FrozenInstanceError):
            setattr(content, "experiments", ())
        for lookup in (content.items_by_name, content.rules_by_name, content.items_by_uid):
            with self.assertRaises(TypeError):
                lookup["new"] = None

    def test_missing_file_preserves_cause(self):
        self.items.unlink()
        error = self.assert_load_fails(self.items)
        self.assertIsInstance(error.__cause__, FileNotFoundError)

    def test_unreadable_file_preserves_cause(self):
        with patch.object(Path, "open", side_effect=PermissionError("Access denied")):
            error = self.assert_load_fails(self.items, "Access denied")
        self.assertIsInstance(error.__cause__, PermissionError)

    def test_malformed_yaml_preserves_cause(self):
        self.rules.write_text("animals: [", encoding="utf-8")
        error = self.assert_load_fails(self.rules)
        self.assertIsInstance(error.__cause__, yaml.YAMLError)

    def test_invalid_yaml_date_reports_source_file(self):
        # PyYAML raises ValueError when it tries to construct this date.
        self.first.write_text("name: 2025-08-45", encoding="utf-8")
        error = self.assert_load_fails(self.first)
        self.assertIsInstance(error.__cause__, ValueError)

    def test_missing_required_fields_identify_record_and_key(self):
        for path, data, record, field in (
            (self.items, "eagle: {rfid_uids: []}", "eagle", "image"),
            (self.rules, "animals: {text: {he: x, ar: y, en: z}}", "animals", "members"),
            (self.rules, RULES.replace('en: "Animals"', ""), "animals", "en"),
            (self.first, EXPERIMENT.replace("correct_rule: animals", ""), "first.yaml", "correct_rule"),
        ):
            with self.subTest(field=field):
                original = path.read_text(encoding="utf-8")
                path.write_text(data, encoding="utf-8")
                self.assert_load_fails(path, record, field)
                path.write_text(original, encoding="utf-8")

    def test_conflicting_uid_identifies_both_items(self):
        self.items.write_text(ITEMS.replace("04C30D9F", "04A10B7F"), encoding="utf-8")
        self.assert_load_fails(self.items, "elephant", "tree", "04A10B7F")

    def test_numeric_uid_reports_quoting_error(self):
        self.items.write_text(ITEMS.replace('"00123456"', "00123456"), encoding="utf-8")
        self.assert_load_fails(self.items, "parrot", "Quote")

    def test_rule_with_unknown_member_fails(self):
        self.rules.write_text(RULES.replace("parrot, elephant", "parrot, elefant"), encoding="utf-8")
        self.assert_load_fails(self.rules, "animals", "elefant")

    def test_invalid_second_experiment_fails_the_entire_load(self):
        second = self.experiments / "second.yaml"
        for field, data in (
            ("examples", EXPERIMENT.replace("owl", "missing")),
            ("options", EXPERIMENT.replace("living", "missing")),
            ("correct_rule", EXPERIMENT.replace("correct_rule: animals", "correct_rule: missing")),
        ):
            with self.subTest(field=field):
                second.write_text(data, encoding="utf-8")
                self.assert_load_fails(second, field, "missing")

    def test_empty_experiment_directory_fails(self):
        self.first.unlink()
        self.assert_load_fails(self.experiments, ".yaml")

import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, call

from conf_bias_engine.arduino import ArduinoCommunicator
from conf_bias_engine.experiment_content import ExperimentContent, ExperimentDefinition, Item, LocalizedText, Rule
from conf_bias_engine.experiment_controller import ExperimentController
from conf_bias_engine.logging_display import LoggingDisplay
from conf_bias_engine.utils.config import ExperimentConfig


class ExperimentControllerTests(unittest.TestCase):
    def setUp(self):
        parrot = Item("parrot", Path("parrot.png"), ("00123456",))
        tree = Item("tree", Path("tree.png"), ("04C30D9F",))
        text = LocalizedText("דוגמה", "مثال", "Example")
        animals = Rule("animals", text, frozenset({"parrot"}))
        plants = Rule("plants", text, frozenset({"tree"}))
        self.first = ExperimentDefinition("first", (parrot,), animals, (plants, animals))
        self.second = replace(self.first, name="second", correct_rule=plants)
        self.content = ExperimentContent(
            items_by_name={"parrot": parrot, "tree": tree},
            rules_by_name={"animals": animals, "plants": plants},
            experiments=(self.first, self.second),
            items_by_uid={"00123456": parrot, "04C30D9F": tree},
        )
        self.arduino = Mock(spec_set=ArduinoCommunicator)
        self.display = Mock(spec_set=LoggingDisplay)
        self.clock = Mock(return_value=0.0)
        self.choose = Mock(return_value=self.first)
        config = ExperimentConfig(Path("content"), 30, 10, 5)
        self.controller = ExperimentController(
            self.arduino, self.display, self.content, config, self.clock, self.choose
        )
        self.controller.start()
        self.reset = self.arduino.set_reset_callback.call_args.args[0]
        self.detect = self.arduino.set_on_tile_detected_callback.call_args.args[0]
        self.press = self.arduino.set_on_button_pressed_callback.call_args.args[0]
        self.clear = self.arduino.set_on_all_slots_clear_callback.call_args.args[0]
        self.hold_timeout = self.arduino.set_on_hold_timeout_callback.call_args.args[0]

    def fill_slots(self):
        self.detect(2, "00123456")
        self.detect(0, "04C30D9F")
        self.detect(1, "00123456")

    def test_start_registers_once_and_cancels_release_deadline_on_confirmation(self):
        self.controller.start()
        self.reset()
        self.detect(0, "unknown")
        self.press(0)
        self.clock.return_value = 4.99
        with self.assertNoLogs("experiment", "ERROR"):
            self.controller.update()
        self.assertEqual(self.arduino.mock_calls, [
            call.set_reset_callback(self.reset),
            call.set_on_tile_detected_callback(self.detect),
            call.set_on_button_pressed_callback(self.press),
            call.set_on_all_slots_clear_callback(self.clear),
            call.set_on_hold_timeout_callback(self.hold_timeout),
            call.clear_slot_indicators(),
            call.release_all_tiles(),
        ])
        self.choose.assert_not_called()
        self.assertEqual(self.display.mock_calls, [])

        self.clear()
        self.controller.start()
        self.clock.return_value = 2000
        with self.assertNoLogs("experiment", "ERROR"):
            self.controller.update()
        self.choose.assert_called_once_with(self.content.experiments)
        self.display.show_instructions.assert_called_once_with(self.first)
        self.arduino.release_all_tiles.assert_called_once_with()

    def test_delayed_release_logs_once_per_reset_and_waits_for_late_confirmation(self):
        for count in (1, 2):
            self.reset()
            self.clock.return_value += 5
            with self.assertLogs("experiment", "ERROR") as logs:
                self.controller.update()
                self.clock.return_value += 30
                self.controller.update()
                self.detect(0, "00123456")
                self.press(0)
                self.reset()
            self.assertEqual(len(logs.records), 1)
            self.assertIn("ALL_SLOTS_CLEAR", logs.output[0])
            self.assertEqual(self.arduino.release_all_tiles.call_count, count)
            self.arduino.set_slot_indicator.assert_not_called()
            self.assertEqual(self.choose.call_count, count - 1)
            self.clear()
            self.assertEqual(self.display.show_instructions.call_count, count)

    def test_late_confirmation_between_timer_checks_still_reports_the_delay(self):
        self.clock.return_value = 4.999
        self.controller.update()
        self.clock.return_value = 5.001
        with self.assertLogs("experiment", "ERROR") as logs:
            self.clear()
            self.controller.update()
        self.assertEqual(len(logs.records), 1)
        self.assertIn("ALL_SLOTS_CLEAR", logs.output[0])
        self.display.show_instructions.assert_called_once_with(self.first)
        self.arduino.release_all_tiles.assert_called_once_with()

    def test_hold_timeout_waits_for_clear_without_sending_another_release(self):
        self.clear()
        self.detect(0, "00123456")
        self.clock.return_value = 29
        self.hold_timeout()
        self.hold_timeout()
        self.reset()
        self.clock.return_value = 30
        with self.assertNoLogs("experiment", "ERROR"):
            self.controller.update()  # Old inactivity deadline.
        self.fill_slots()
        self.display.show_choices.assert_not_called()
        self.assertEqual(self.arduino.clear_slot_indicators.call_count, 2)
        self.clock.return_value = 34
        with self.assertLogs("experiment", "ERROR"):
            self.controller.update()
        self.arduino.release_all_tiles.assert_called_once_with()  # Startup only.
        self.clear()
        self.fill_slots()
        self.display.show_choices.assert_called_once_with(self.first)

    def test_choices_follow_three_tests_and_only_first_valid_answer_counts(self):
        self.clear()
        self.press(1)
        self.fill_slots()
        self.assertEqual(self.arduino.set_slot_indicator.call_args_list, [
            call(2, True), call(0, False), call(1, True)
        ])
        self.press(-1)
        self.press(0)
        self.press(1)
        self.detect(0, "unknown")
        self.arduino.release_tile.assert_not_called()
        self.assertEqual(self.display.mock_calls, [
            call.show_instructions(self.first),
            call.show_choices(self.first),
            call.show_result(self.first, self.first.options[0], False),
        ])

    def test_manual_reset_ignores_gameplay_until_a_fresh_session_is_ready(self):
        self.clear()
        self.detect(2, "00123456")
        self.reset()
        self.reset()
        self.clock.return_value = 4
        self.fill_slots()
        self.press(0)
        self.controller.update()
        self.assertEqual(self.arduino.mock_calls[-2:], [call.clear_slot_indicators(), call.release_all_tiles()])
        self.assertEqual(self.arduino.release_all_tiles.call_count, 2)
        self.arduino.set_slot_indicator.assert_called_once_with(2, True)
        self.display.show_choices.assert_not_called()
        self.choose.return_value = self.second
        self.clear()
        self.fill_slots()
        self.press(0)
        self.assertEqual(self.choose.call_args_list, [call(self.content.experiments)] * 2)
        self.assertEqual(self.arduino.set_slot_indicator.call_args_list[-3:], [
            call(2, False), call(0, True), call(1, False)
        ])
        self.display.show_choices.assert_called_once_with(self.second)
        self.display.show_result.assert_called_once_with(self.second, self.second.correct_rule, True)

    def test_unknown_uid_releases_only_an_eligible_slot_and_never_starts_a_timer(self):
        self.clear()
        with self.assertLogs("experiment", "WARNING") as logs:
            self.detect(0, "DEADBEEF")
        self.assertIn("DEADBEEF", logs.records[0].getMessage())
        self.assertIn("slot 0", logs.records[0].getMessage())
        self.clock.return_value = 100
        self.controller.update()
        self.arduino.release_all_tiles.assert_called_once_with()
        self.detect(0, "00123456")
        with self.assertNoLogs("experiment", "WARNING"):
            self.detect(0, "unknown")
            self.detect(0, "04C30D9F")
            self.detect(-1, "unknown")
            self.detect(3, "unknown")
        self.arduino.release_tile.assert_called_once_with(0)
        self.arduino.set_slot_indicator.assert_called_once_with(0, True)

    def test_ignored_inputs_and_unexpected_clear_leave_deadline_intact(self):
        self.clear()
        self.detect(0, "00123456")
        self.clock.return_value = 29
        self.detect(0, "04C30D9F")
        self.press(1)
        with self.assertLogs("experiment", "WARNING") as logs:
            self.detect(1, "unknown")
            self.clear()
        self.assertIn("ALL_SLOTS_CLEAR", logs.records[-1].getMessage())
        self.choose.assert_called_once_with(self.content.experiments)
        self.clock.return_value = 30
        self.controller.update()
        self.assertEqual(self.arduino.release_all_tiles.call_count, 2)

    def test_second_and_third_tests_renew_inactivity_until_answer_deadline(self):
        self.clear()
        for slot, now in enumerate((0, 29, 58)):
            self.clock.return_value = now
            self.detect(slot, "00123456")
        self.display.show_choices.assert_called_once_with(self.first)
        self.clock.return_value = 87.99
        self.controller.update()
        self.arduino.release_all_tiles.assert_called_once_with()
        self.clock.return_value = 88
        self.press(1)
        self.display.show_result.assert_not_called()
        self.assertEqual(self.arduino.release_all_tiles.call_count, 2)

    def test_tile_at_deadline_loses_to_expiration_before_lookup(self):
        self.clear()
        self.detect(0, "00123456")
        self.clock.return_value = 30
        self.detect(1, "unknown")
        self.arduino.release_tile.assert_not_called()
        self.assertEqual(self.arduino.release_all_tiles.call_count, 2)

    def test_result_replaces_inactivity_then_expires_into_another_play(self):
        self.clear()
        self.fill_slots()
        self.clock.return_value = 29
        self.press(1)
        self.display.show_result.assert_called_once_with(self.first, self.first.correct_rule, True)
        self.clock.return_value = 38
        self.press(0)
        self.controller.update()
        self.arduino.release_all_tiles.assert_called_once_with()
        self.clock.return_value = 39
        self.controller.update()
        self.assertEqual(self.arduino.release_all_tiles.call_count, 2)
        self.clear()
        self.assertEqual(self.display.show_instructions.call_count, 2)
        self.detect(2, "00123456")
        self.assertEqual(self.arduino.set_slot_indicator.call_count, 4)

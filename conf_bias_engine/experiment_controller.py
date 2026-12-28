"""Coordinate exhibit startup, successive plays and visitor timeouts."""

import random
import time
from collections.abc import Callable, Sequence

from conf_bias_engine.arduino import ArduinoCommunicator
from conf_bias_engine.experiment_content import ExperimentContent, ExperimentDefinition
from conf_bias_engine.experiment_session import ExperimentSession, SessionPhase
from conf_bias_engine.utils.config import ExperimentConfig
from conf_bias_engine.utils.logging import LOGGER


class ExperimentController:
    def __init__(
        self,
        arduino: ArduinoCommunicator,
        display,  # TODO: add type hint for display
        content: ExperimentContent,
        config: ExperimentConfig,
        clock: Callable[[], float] = time.monotonic,
        choose: Callable[[Sequence[ExperimentDefinition]], ExperimentDefinition] = random.choice,
    ) -> None:
        self._arduino = arduino
        self._display = display
        self._content = content
        self._config = config
        self._clock = clock
        self._choose = choose
        self._session: ExperimentSession | None = None
        self._resetting = False
        self._deadline: float | None = None

    def start(self) -> None:
        """Register the callbacks once and request an initial full release."""
        if self._resetting or self._session is not None:
            return
        self._arduino.set_reset_callback(self._begin_reset)
        self._arduino.set_on_tile_detected_callback(self._on_tile_detected)
        self._arduino.set_on_button_pressed_callback(self._on_button_pressed)
        self._arduino.set_on_all_slots_clear_callback(self._on_all_slots_clear)
        self._arduino.set_on_hold_timeout_callback(self._on_hold_timeout)
        self._begin_reset()

    def update(self) -> None:
        """Expire a play or report a delayed release once while waiting for confirmation."""
        if self._deadline is None or self._clock() < self._deadline:
            return
        if self._resetting:
            LOGGER.error("Still waiting for ALL_SLOTS_CLEAR after %s seconds", self._config.release_timeout_seconds)
            self._deadline = None
            return
        self._begin_reset()

    def _begin_reset(self, release_already_started: bool = False) -> None:
        if self._resetting:
            return
        self._resetting = True
        self._deadline = self._clock() + self._config.release_timeout_seconds
        self._arduino.clear_slot_indicators()
        if not release_already_started:
            self._arduino.release_all_tiles()

    def _on_hold_timeout(self) -> None:
        self._begin_reset(release_already_started=True)

    def _on_all_slots_clear(self) -> None:
        if not self._resetting:
            LOGGER.warning("Ignoring unexpected ALL_SLOTS_CLEAR outside reset")
            return
        # The release deadline may have passed during the queue wait.
        self.update()
        self._deadline = None
        definition = self._choose(self._content.experiments)  # TODO: choose in a way that avoids repeating the same experiment twice in a row
        self._session = ExperimentSession(definition)
        self._resetting = False
        self._display.show_instructions(definition)

    def _on_tile_detected(self, slot_index: int, uid: str) -> None:
        self.update()
        if self._resetting or self._session is None or not self._session.can_test_slot(slot_index):
            return

        item = self._content.items_by_uid.get(uid)
        if item is None:
            LOGGER.warning("Unknown RFID UID %s in slot %d, releasing tile", uid, slot_index)
            self._arduino.release_tile(slot_index)
            return

        test = self._session.test_tile(slot_index, uid, item)
        if test is None:
            return
        self._arduino.set_slot_indicator(slot_index, test.fits)
        self._deadline = self._clock() + self._config.inactivity_timeout_seconds
        if self._session.phase is SessionPhase.CHOOSING:
            self._display.show_choices(self._session.definition)

    def _on_button_pressed(self, button_index: int) -> None:
        self.update()
        if self._resetting or self._session is None:
            return

        selected_rule = self._session.select_answer(button_index)
        if selected_rule is None:
            return
        correct = self._session.definition.is_correct_answer(selected_rule)
        self._display.show_result(self._session.definition, selected_rule, correct)
        self._deadline = self._clock() + self._config.end_of_experiment_timeout_seconds

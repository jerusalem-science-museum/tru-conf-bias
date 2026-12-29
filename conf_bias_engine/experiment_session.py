"""The state and input rules for one play of an experiment."""

from dataclasses import dataclass
from enum import Enum, auto

from conf_bias_engine.experiment_content import ExperimentDefinition, Item, Rule

_ANSWER_BUTTON_COUNT = 4


class SessionPhase(Enum):
    READY = auto()
    TESTING = auto()
    CHOOSING = auto()
    RESULT = auto()


@dataclass(frozen=True)
class TileTest:
    item: Item
    uid: str
    fits: bool


class ExperimentSession:
    """Accept one recognized tile per slot, then one answer."""

    def __init__(self, definition: ExperimentDefinition) -> None:
        self._definition = definition
        self._slots: list[TileTest | None] = [None, None, None]
        self._selected_rule: Rule | None = None
        self._test_count = 0

    @property
    def definition(self) -> ExperimentDefinition:
        return self._definition

    @property
    def phase(self) -> SessionPhase:
        if self._selected_rule is not None:
            return SessionPhase.RESULT
        if self._test_count == 0:
            return SessionPhase.READY
        if self._test_count < len(self._slots):
            return SessionPhase.TESTING
        return SessionPhase.CHOOSING

    def can_test_slot(self, slot_index: int) -> bool:
        """Check eligibility before resolving the detected UID."""
        return (
            self.phase in (SessionPhase.READY, SessionPhase.TESTING)
            and 0 <= slot_index < len(self._slots)
            and self._slots[slot_index] is None
        )

    def test_tile(self, slot_index: int, uid: str, item: Item) -> TileTest | None:
        """Record a test in an empty slot, returning None for ignored detections."""
        if not self.can_test_slot(slot_index):
            return None

        test = TileTest(item=item, uid=uid, fits=self._definition.correct_rule.accepts(item))
        self._slots[slot_index] = test
        self._test_count += 1
        return test

    def select_answer(self, button_index: int) -> Rule | None:
        """Return the first choice made in CHOOSING and ignore other presses."""
        if self.phase is not SessionPhase.CHOOSING:
            return None
        options = self._definition.options
        if not 0 <= button_index < min(_ANSWER_BUTTON_COUNT, len(options)):
            return None

        self._selected_rule = options[button_index]
        return self._selected_rule

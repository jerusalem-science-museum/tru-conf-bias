"""Log the screens requested by the controller during development."""

from conf_bias_engine.experiment_content import ExperimentDefinition, Rule
from conf_bias_engine.utils.logging import LOGGER


class LoggingDisplay:
    def show_instructions(self, definition: ExperimentDefinition) -> None:
        examples = ", ".join(item.name for item in definition.examples)
        LOGGER.info("Instructions for %s. Examples: %s", definition.name, examples)

    def show_choices(self, definition: ExperimentDefinition) -> None:
        options = ", ".join(rule.name for rule in definition.options)
        LOGGER.info("Choices for %s in button order: %s", definition.name, options)

    def show_result(self, definition: ExperimentDefinition, selected_rule: Rule, correct: bool) -> None:
        LOGGER.info(
            "Result for %s: %s. Selected %s, correct rule %s",
            definition.name,
            "correct" if correct else "incorrect",
            selected_rule.name,
            definition.correct_rule.name,
        )

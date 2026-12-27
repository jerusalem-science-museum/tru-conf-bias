"""Immutable experiment content shared across play sessions."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LocalizedText:
    he: str
    ar: str
    en: str


@dataclass(frozen=True)
class Item:
    """Artwork relative to the content directory and one UID per physical copy."""

    name: str
    image: Path
    rfid_uids: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    name: str
    text: LocalizedText
    members: frozenset[str]

    def accepts(self, item: Item) -> bool:
        return item.name in self.members


@dataclass(frozen=True)
class ExperimentDefinition:
    """Examples in window order and rules in answer button order."""

    name: str
    examples: tuple[Item, ...]
    correct_rule: Rule
    options: tuple[Rule, ...]

    def is_correct_answer(self, rule: Rule) -> bool:
        return rule.name == self.correct_rule.name


# TODO: do we really need this class? if yes maybe rename to 'ExperimentsContent'
@dataclass(frozen=True)
class ExperimentContent:
    """Shared catalogs, experiment definitions and physical tile lookup."""

    items_by_name: Mapping[str, Item]
    items_by_uid: Mapping[str, Item]
    rules_by_name: Mapping[str, Rule]
    experiments: tuple[ExperimentDefinition, ...]

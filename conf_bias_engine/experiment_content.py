"""Immutable experiment content shared across play sessions."""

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

    id: str
    image: Path
    rfid_uids: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    id: str
    name: LocalizedText
    members: frozenset[str]

    def accepts(self, item: Item) -> bool:
        return item.id in self.members


@dataclass(frozen=True)
class ExperimentDefinition:
    """Examples in window order and rules in answer button order."""

    id: str
    examples: tuple[Item, Item, Item]
    correct_rule: Rule
    options: tuple[Rule, Rule, Rule, Rule, Rule]

    def is_correct_answer(self, rule: Rule) -> bool:
        return rule.id == self.correct_rule.id

"""Load the exhibit's shared catalogs and resolve experiment references."""

import yaml
from pathlib import Path
from types import MappingProxyType
from collections.abc import Mapping

from conf_bias_engine.experiment_content import (
    ExperimentContent,
    ExperimentDefinition,
    Item,
    LocalizedText,
    Rule,
)
from conf_bias_engine.utils.logging import LOGGER


class ContentLoadError(Exception):
    """An authored file could not be read or its references could not be resolved."""


def load_content(content_dir: Path) -> ExperimentContent:
    """Load all content, logging a single error if any file fails."""
    try:
        items_path = content_dir / "items.yaml"
        items = _load_items(items_path)
        items_by_uid = _build_uid_lookup(items, items_path)
        rules = _load_rules(content_dir / "rules.yaml", items)
        experiments = _load_experiments(content_dir / "experiments", items, rules)
    except ContentLoadError as error:
        LOGGER.error("%s", error)
        raise

    return ExperimentContent(
        items_by_name=MappingProxyType(items),
        rules_by_name=MappingProxyType(rules),
        experiments=experiments,
        items_by_uid=MappingProxyType(items_by_uid),
    )


def _read_yaml(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file)
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise ContentLoadError(f"{path}: {error}") from error
    if not isinstance(data, dict) or not all(isinstance(key, str) for key in data):
        raise ContentLoadError(f"{path}: expected a YAML mapping with string keys")
    return data


def _require_fields(record: dict, source: str, *fields: str) -> None:
    if not isinstance(record, dict):
        raise ContentLoadError(f"{source}: expected a YAML mapping")
    for field in fields:
        if field not in record:
            raise ContentLoadError(f"{source}: missing required field {field!r}")


def _load_items(path: Path) -> dict[str, Item]:
    items = {}
    for name, record in _read_yaml(path).items():
        source = f"{path}: item {name!r}"
        _require_fields(record, source, "image", "rfid_uids")
        image = Path(record["image"])
        # TODO: Enable image file validation once the artwork is available.
        # if not (path.parent / image).is_file():
        #     raise ContentLoadError(f"{source}: image file not found: {image}")
        uids = record["rfid_uids"]
        if not isinstance(uids, list) or not all(isinstance(uid, str) for uid in uids):
            raise ContentLoadError(f"{source}: rfid_uids must be a list of strings. Quote every RFID UID.")
        items[name] = Item(name=name, image=image, rfid_uids=tuple(uids))
    return items


def _build_uid_lookup(items: Mapping[str, Item], path: Path) -> dict[str, Item]:
    lookup = {}
    for item in items.values():
        for uid in item.rfid_uids:
            previous = lookup.get(uid)
            if previous is not None and previous is not item:
                raise ContentLoadError(f"{path}: RFID UID {uid!r} is assigned to both {previous.name!r} and {item.name!r}")
            lookup[uid] = item
    return lookup


def _load_rules(path: Path, items: Mapping[str, Item]) -> dict[str, Rule]:
    rules = {}
    for name, record in _read_yaml(path).items():
        source = f"{path}: rule {name!r}"
        _require_fields(record, source, "text", "members")
        text = record["text"]
        _require_fields(text, f"{source} text", "he", "ar", "en")
        for language in ("he", "ar", "en"):
            if not isinstance(text[language], str):
                raise ContentLoadError(f"{source}: text.{language} must be a string")

        members = record["members"]
        if not isinstance(members, list):
            raise ContentLoadError(f"{source}: members must be a list. Use [] for no members.")
        for member in members:
            if not isinstance(member, str) or member not in items:
                raise ContentLoadError(f"{source}: unknown item {member!r} in members")
        rules[name] = Rule(
            name=name,
            text=LocalizedText(he=text["he"], ar=text["ar"], en=text["en"]),
            members=frozenset(members),
        )
    return rules


def _load_experiments(
    directory: Path, items: Mapping[str, Item], rules: Mapping[str, Rule]
) -> tuple[ExperimentDefinition, ...]:
    try:
        files = (path for path in directory.iterdir() if path.suffix == ".yaml" and path.is_file())
        paths = sorted(files, key=lambda path: path.name)
    except OSError as error:
        raise ContentLoadError(f"{directory}: {error}") from error
    if not paths:
        raise ContentLoadError(f"{directory}: no .yaml experiment files found")

    experiments = []
    for path in paths:
        record = _read_yaml(path)
        _require_fields(record, str(path), "name", "examples", "options", "correct_rule")
        if not isinstance(record["name"], str):
            raise ContentLoadError(f"{path}: experiment name must be a string")
        for field, kind, catalog in (("examples", "item", items), ("options", "rule", rules)):
            if not isinstance(record[field], list):
                raise ContentLoadError(f"{path}: expected a list of names in {field}")
            for name in record[field]:
                if not isinstance(name, str) or name not in catalog:
                    raise ContentLoadError(f"{path}: unknown {kind} {name!r} in {field}")
        correct_rule = record["correct_rule"]
        if not isinstance(correct_rule, str) or correct_rule not in rules:
            raise ContentLoadError(f"{path}: unknown rule {correct_rule!r} in correct_rule")

        experiments.append(
            ExperimentDefinition(
                name=record["name"],
                examples=tuple(items[name] for name in record["examples"]),
                correct_rule=rules[correct_rule],
                options=tuple(rules[name] for name in record["options"]),
            )
        )
    return tuple(experiments)

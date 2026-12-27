# What's the Rule? Implementation plan

**Current position — [Stage 3 implemented and verified](#stage-3-record).** The next step is Stage 4 design. Agree on the controller, visitor timers, device callbacks and reset handling before implementing them.

[DESIGN.md](DESIGN.md) describes how the exhibit should behave. This plan records how each stage will be built, what the owner has approved and what has been verified.

## Roadmap

| Stage | Scope | Evidence needed to complete the stage | Status |
| --- | --- | --- | --- |
| 1. Domain objects | Define `LocalizedText`, `Item`, `Rule` and `ExperimentDefinition`. | Construct the Animals experiment in Python and test its relationships without files or devices. | Complete, `cca3ed3` |
| 2. Content loading | Load shared catalogs and experiment YAML, resolve references and build the UID lookup. | Load the [Animals example](DESIGN.md#5-domain-model-and-content-files). Resolve both elephant UIDs to one item, require explicit membership lists and preserve authored order. | Complete, `9361c70` |
| 3. Experiment session | Implement a single play, its slot records, accepted tests, state transitions, answer selection and scoring. | Exercise correct and incorrect rounds, repeated detections and two physical copies in automated tests without hardware, a display or real-time waits. | Verified, awaiting owner commit |
| 4. Controller and lifecycle | Coordinate startup, random experiment selection, timers, device events, display requests, restart and reset. | Run consecutive simulated rounds with controlled time. Check inactivity, result expiry and restart. A new session must wait for `ALL_SLOTS_CLEAR`. | Planned |
| 5. Arduino communication and hardware protection | Settle the serial error protocol, lost tags, emergency release, missing confirmations and recovery. | Exercise normal and failing exchanges in Python and the firmware simulation. Verify the timeout cause, full release and final confirmation. | Planned |
| 6. Slot indicators | Agree on wiring, light commands, firmware behavior and Python integration. | Verify each slot independently shows a match or nonmatch and that reset clears all indicators. | Planned |
| 7. Display system | Choose the graphics library, implement display configuration, render artwork and trilingual content, and verify the mapping. | Preview every state using simulated data. Check all three example windows and all five button positions without an Arduino. | Planned |
| 8. Application integration | Connect startup, shutdown, serial dispatch, timers and graphics in the running application. | Simulate a visitor interaction from startup through reset into the next round. Check that input, timers and rendering remain responsive with both idle and busy serial input. | Planned |
| 9. Deployment and exhibit commissioning | Set up the Pi, install and verify the firmware, check wiring and RFID mapping, align the display and tune timings. | Run complete visitor rounds on the installed exhibit and record results from the [installation checks](DESIGN.md#installation-check-for-button-order-and-alignment). | Planned |

Stages 1–4 build on one another. After Stage 4, the hardware work in Stages 5–6 and the display work in Stage 7 can proceed independently. Stage 8 brings both together. Stage 9 verifies the installed system.

## How each stage is approved

1. **Define the scope.** State the outcome, dependencies and exclusions. Review the relevant code, configuration and tests.
2. **Resolve the design.** Use the grilling skill to ask the independent questions together. Record the owner's decisions and resolve any questions they expose.
3. **Present the specification.** Document the affected files, object definitions and relationships, public interfaces, configuration examples, logic, edge cases and tests. Identify anything that does not apply to the stage.
4. **Wait for explicit approval to implement this stage.** Approval of the roadmap or individual design answers does not authorize coding. Return to the owner before a material change to the agreed design or scope.
5. **Implement and verify.** Make only the agreed changes. Review the diff and record the checks run, their results, any discrepancies and what still requires hardware.
6. **Review and commit.** Present the verified changes for commit approval. Once approved, make one focused commit for the stage. Record the commit reference and carry any outstanding work into the appropriate stage.

## Stage 1 design

This section records the API committed in `cca3ed3`. See the [Stage 2 specification](#stage-2-design) for the agreed field renames and the additional content class.

**Goal.** Represent the [Animals experiment](DESIGN.md#5-domain-model-and-content-files) entirely in memory. Build the example directly in tests so the model can be exercised before a loader exists.

### Files and boundaries

The owner chose `experiment_content.py` for the authored content shared by multiple plays. [experiment.py](conf_bias_engine/experiment.py) continues to hold `ConfBiasExperiment`.

| File | Purpose |
| --- | --- |
| [experiment_content.py](conf_bias_engine/experiment_content.py) | Defines the four frozen data classes and two methods below. |
| [test_experiment_content.py](conf_bias_engine/tests/test_experiment_content.py) | Builds the Animals example in memory and exercises the classes with `unittest`. |

**Dependencies and configuration.** Use the Python standard library. The model imports no application logger or device code. Construction reads no files. No new configuration keys, YAML files, artwork, dependencies or changes to existing application modules are needed.

**Later stages.** Stage 2 resolves YAML references and builds the UID lookup. Stage 3 owns play state, input eligibility, button selection and recording the outcome. The two content methods answer questions without recording any state.

### Fields and relationships

All four classes use `@dataclass(frozen=True)`. The constructors take every field explicitly, including empty collections. The [relationship diagram](DESIGN.md#object-relationships) also shows where the session fits.

| Class | Fields in constructor order | Meaning |
| --- | --- | --- |
| `LocalizedText` | `he: str`, `ar: str`, `en: str` | Hebrew, Arabic and English versions of a rule name. |
| `Item` | `id: str`, `image: Path`, `rfid_uids: tuple[str, ...]` | The artwork path is relative to `content/`. Its lettering supplies the names. Preserve UIDs exactly, including leading zeros. Use `()` for a digital-only item. |
| `Rule` | `id: str`, `name: LocalizedText`, `members: frozenset[str]` | Membership uses item IDs. A rule with no members receives `frozenset()`. |
| `ExperimentDefinition` | `id: str`, `examples: tuple[Item, Item, Item]`, `correct_rule: Rule`, `options: tuple[Rule, Rule, Rule, Rule, Rule]` | Examples run left to right and choices run top to bottom. The correct rule is the same object as its entry in the options. |

Freezing a data class prevents ordinary field reassignment. The tuples and frozen set keep their contents from being changed in place. Callers supply values of the declared types. The annotations describe the expected counts and types without adding runtime validation or automatic conversion, consistent with [Round 2](DESIGN.md#round-2--content-and-session-state).

### Public methods

| Signature | Result |
| --- | --- |
| `Rule.accepts(self, item: Item) -> bool` | Return `item.id in self.members`. The number of physical copies has no effect on membership. |
| `ExperimentDefinition.is_correct_answer(self, rule: Rule) -> bool` | Return `rule.id == self.correct_rule.id`. Labels, members and object identity do not determine correctness. |

Both methods read fields without modifying the objects. In the Animals experiment, Birds and Animals both accept a parrot. Only Animals is the correct answer. A session can use these methods on the same definition across repeated plays.

### Verification plan

Construct the [Animals example](DESIGN.md#5-domain-model-and-content-files) directly in the tests. Run the new tests independently, then run the existing suite with the new tests included. Record the results below after implementation.

| Check | Expected result |
| --- | --- |
| Construct a digital-only example with a relative image path. | Its UID tuple is empty. The path can be stored without an image file. |
| Construct the elephant and parrot. | The elephant retains both UIDs. The parrot's UID remains the string `"00123456"`. |
| Call `animals.accepts(item)` with parrot, elephant and tree. | The results are `True`, `True` and `False` respectively. |
| Call `accepts` on a rule with no members. | The result is `False`. |
| Inspect the resolved definition. | The examples are eagle, owl and dove. The five options preserve their authored order. `correct_rule is options[1]` holds for this example. |
| Call `is_correct_answer` for each option. | Only Animals returns `True`. A separate rule instance with the same ID and different label also scores as correct, demonstrating the ID comparison. |
| Try to change the content. | Ordinary assignment to fields of each class raises `FrozenInstanceError`. The UID, example and option tuples and the frozen membership set cannot be edited in place. |

### Stage 1 record

| Checkpoint | Status |
| --- | --- |
| Design | [Round 10](DESIGN.md#round-10--stage-1-content-objects) settled the object relationships, field types, methods and verification plan. |
| Approval to implement | The owner approved the name `experiment_content.py` and the full Stage 1 specification. |
| Implementation | Complete. Added the two files listed above. Existing application code and configuration are unchanged. |
| Content tests | `python -B -m unittest -v conf_bias_engine.tests.test_experiment_content` passed all 9 tests. |
| Full suite | `python -B -m unittest discover -s conf_bias_engine/tests -v` passed all 33 tests, including the 24 existing tests. The first run could not access Zig's compiler cache. The rerun succeeded with cache access and no code changes. |
| Commit | The owner committed Stage 1 as `cca3ed3`, “Added immutable experiment content models and unit tests”. |

## Stage 2 design

**Goal.** Read the [content files](DESIGN.md#files-and-folders) once and return a complete `ExperimentContent`. Each experiment and each lookup must refer to the same shared catalog objects. The loader takes an explicit directory so it can run independently of [Main](conf_bias_engine/main.py), the logger setup and the Arduino.

### Stage 2 files

| File | Change |
| --- | --- |
| [config.yaml](config.yaml) | Add the single top-level value `content_dir: "content"`. Leave `logging` and `arduino` unchanged. |
| [conf_bias_engine/utils/config.py](conf_bias_engine/utils/config.py) | Anchor `CONFIG_FILE_PATH` to the project and add `get_content_dir()`. Preserve support for explicit configuration paths in `get_config()`. |
| [conf_bias_engine/experiment_content.py](conf_bias_engine/experiment_content.py) | Rename the Stage 1 fields and update both comparisons. Add frozen `ExperimentContent`. |
| [conf_bias_engine/content_loader.py](conf_bias_engine/content_loader.py) | Add `load_content`, the private helpers below and `ContentLoadError`. Use the existing PyYAML dependency. |
| [items.yaml](content/items.yaml), [rules.yaml](content/rules.yaml), [birds_and_animals.yaml](content/experiments/birds_and_animals.yaml) | Supply the [Animals example](DESIGN.md#5-domain-model-and-content-files) with illustrative UIDs, image paths and translations. Artwork and other experiments come later. |
| [conf_bias_engine/tests/test_experiment_content.py](conf_bias_engine/tests/test_experiment_content.py) | Update constructor arguments, field access and tests for the new names. Preserve the Stage 1 behavior. |
| [conf_bias_engine/tests/test_content_loader.py](conf_bias_engine/tests/test_content_loader.py) | Exercise loading, shared references, read-only lookups and errors using temporary directories. |
| [conf_bias_engine/tests/test_config.py](conf_bias_engine/tests/test_config.py) | Exercise the default config location, absolute paths and relative path resolution independently of the working directory. |

### Configuration and public interface

The only new application setting is a scalar at the root of `config.yaml`.

```yaml
content_dir: "content"
```

In `utils/config.py`, set `CONFIG_FILE_PATH` to `Path(__file__).resolve().parents[2] / "config.yaml"`. The default points to the repository root. `get_content_dir() -> Path` reads the top-level value. Keep an absolute path as supplied and resolve a relative path against `CONFIG_FILE_PATH.parent`. For example, moving the project to the Pi leaves `"content"` pointing at the directory beside `config.yaml`. The configured log file's path behavior is outside this change.

The public entry point is `load_content(content_dir: Path) -> ExperimentContent`. The intended startup call is `load_content(get_content_dir())`. The caller chooses when to load and retains the result across plays. Stage 2 tests the two functions independently and together without changing application startup.

### Model changes

| Field or method | Stage 2 contract |
| --- | --- |
| `Item.name`, `Rule.name`, `ExperimentDefinition.name` | Stable string keys replacing the three `id` fields. The item and rule keys come from the catalog's top level. An experiment declares its own `name` in YAML. |
| `Rule.text` | The former `Rule.name: LocalizedText`. YAML supplies `text.he`, `text.ar` and `text.en`. Item labels remain in the artwork. |
| `Rule.accepts(item)` | Test `item.name in self.members`. Members remain a `frozenset[str]`. |
| `ExperimentDefinition.is_correct_answer(rule)` | Compare `rule.name == self.correct_rule.name`. A translation change cannot affect scoring. |

The [relationship diagram](DESIGN.md#object-relationships) shows the new frozen `ExperimentContent` alongside the four existing classes.

| Field | Type | Meaning |
| --- | --- | --- |
| `items_by_name` | `Mapping[str, Item]` | All items, including digital-only examples. |
| `rules_by_name` | `Mapping[str, Rule]` | All rules, including alternatives with no members. |
| `experiments` | `tuple[ExperimentDefinition, ...]` | Definitions in filename order, each with its authored example and option order. |
| `items_by_uid` | `Mapping[str, Item]` | One entry per registered physical UID. Multiple keys may point to one item. |

Use `collections.abc.Mapping` for the lookup annotations. Build dictionaries locally, expose each through `types.MappingProxyType` and retain no other mutable references to the dictionaries. The read-only views preserve object identity. A lookup such as `content.items_by_uid.get(uid)` returns `None` for an unknown tag.

### Loading sequence

Use `_read_yaml(path: Path) -> dict` for the UTF-8 files. It calls `yaml.safe_load` and keeps the source path available for diagnostics. The public function coordinates these steps.

| Step | Private helper | Responsibility |
| --- | --- | --- |
| 1 | `_load_items(path: Path) -> dict[str, Item]` | Read `items.yaml`. Build each item once, with a relative `Path` and a tuple of exact UID strings. Reject non-string UIDs before conversion. Never open artwork. |
| 2 | `_build_uid_lookup(items: Mapping[str, Item], path: Path) -> dict[str, Item]` | Index physical copies, reporting a conflict with both item names and the source path. Items with `()` contribute no entries. |
| 3 | `_load_rules(path: Path, items: Mapping[str, Item]) -> dict[str, Rule]` | Read `rules.yaml`. Build each `LocalizedText`, require a `members` list and check every listed name before freezing the set. Use `members: []` for rules with no members. |
| 4 | `_load_experiments(directory: Path, items: Mapping[str, Item], rules: Mapping[str, Rule]) -> tuple[ExperimentDefinition, ...]` | Read only direct `.yaml` files in `experiments/`, sorted by filename. Resolve each example, option and correct rule through the shared catalogs. Preserve order within each definition. |
| 5 | `load_content` returns the result | Wrap the dictionaries and construct `ExperimentContent` only after every file succeeds. No partial result or module-level cache. |

### Failure handling

Expected read, parse and reference failures become `ContentLoadError` with source context. Preserve the original exception as the cause where applicable. Only the public loader logs the error, once at `ERROR` via `logging.getLogger("experiment")`, then raises it to the caller. Importing the loader must not initialize the application's logging handlers.

When startup is integrated later, it will catch `ContentLoadError` and exit with a nonzero status without logging the same error again. Stage 2 leaves `Main` unchanged. Configuration errors that occur before `load_content` remain distinguishable from errors inside the content directory.

| Condition | Information the operator needs |
| --- | --- |
| Missing or unreadable file, malformed YAML | The affected path and the underlying error. |
| A required field is missing | The file, record and missing key. |
| A rule has a blank, null or other non-list `members` value | The file, rule name and a reminder to use `[]` for no members. |
| A rule references an unknown item | The rules file, rule name and unknown member name. |
| An experiment references an unknown item or rule | The experiment file, field and unresolved name. |
| No experiment files found | The directory searched and the expected file extension. |
| Two items claim one UID | The UID, catalog path and both item keys. |
| A UID is parsed as a non-string | The catalog path, item key and a reminder to quote every UID. |

These failures prevent loading. An unknown physical UID during play still follows the [existing release policy](DESIGN.md#from-a-tag-to-a-result). A general content validator remains deferred.

### Stage 2 verification plan

Use `unittest` and temporary YAML directories for automated tests. Keep the repository's editable starter files out of the test fixtures.

| Check | Expected result |
| --- | --- |
| Resolve the configured path from a different working directory. Try a relative value and an absolute value. | Configuration discovery is stable. A relative value follows the config file. An absolute value keeps its location. |
| Load trilingual rules, digital examples and physical copies without image files. | All text and leading zeros survive. Image paths remain relative. Every physical UID resolves to its catalog item, an unknown UID returns `None` and digital-only items have no UID entries. |
| Load `members: []`, then try a blank value, `null`, a single item name and an omitted key. | Only the empty list yields `frozenset()`. Each invalid case raises `ContentLoadError`. |
| Load two experiments sharing items and rules. Put extra files in a nested directory and include a non-YAML file. | Only the direct YAML files load, in filename order. Shared references have identical objects, and display order and correct-rule identity are preserved. |
| Try to replace entries in each lookup or reassign a field. | Lookup writes raise `TypeError`. Assignment to the frozen result raises `FrozenInstanceError`. |
| Exercise each failure above, including a broken second experiment after a valid first file. | One descriptive error log and a `ContentLoadError` identify the cause. No partial collection escapes. |
| Run the revised Stage 1 tests, the new tests and the full regression suite. | Membership and scoring use stable names. Existing communication tests still pass. |
| Separately load the starter files using `load_content(get_content_dir())`. | Six items, five rules, one experiment and four UID entries. Both elephant UIDs point to `items_by_name["elephant"]`. The correct rule is the same object as option 1 and `rules_by_name["animals"]`. |

### Stage 2 record

| Checkpoint | Status |
| --- | --- |
| Design and approval | The owner approved the specification after [Round 11](DESIGN.md#round-11--content-loading) and [Round 12](DESIGN.md#round-12--content-names-paths-and-errors), then explicitly requested implementation. |
| Implementation | Added the configurable content directory, renamed model fields, starter files, shared catalogs, UID lookup and loader error handling. Startup integration remains deferred. |
| Automated verification | All 28 model, configuration and loader tests passed. The full suite passed all 52 tests, including 24 serial and firmware tests. |
| Starter content | Ran `load_content(get_content_dir())` from the repository's parent directory. It loaded six items, five rules, one experiment and four UID entries. Both elephant tags resolved to the same item. The correct rule was the shared `animals` object at `options[1]`. The check required no artwork, serial connection or application logging setup. |
| Commit | `9361c70` — Load experiment content and RFID lookups from YAML |

## Stage 3 design

**Scope.** One `ExperimentSession` represents one play of an existing `ExperimentDefinition`. [experiment_session.py](conf_bias_engine/experiment_session.py) contains the session, `SessionPhase` and `TileTest`. The [session tests](conf_bias_engine/tests/test_experiment_session.py) use in-memory definitions. The session needs no configuration changes, device access, timer or display. Stage 4 will coordinate those responsibilities.

### ExperimentSession interface

Each play starts with three empty slots, a zero count and no selected rule. The session keeps four private fields.

```python
_definition: ExperimentDefinition
_slots: list[TileTest | None]
_selected_rule: Rule | None
_test_count: int
```

The public interface includes two read-only properties, a constructor and two input methods.

```python
@property
def definition(self) -> ExperimentDefinition: ...

@property
def phase(self) -> SessionPhase: ...

def __init__(self, definition: ExperimentDefinition) -> None: ...
def test_tile(self, slot_index: int, uid: str, item: Item) -> TileTest | None: ...
def select_answer(self, button_index: int) -> Rule | None: ...
```

The session computes `phase` on access. The controller receives the accepted objects directly from the input methods. The slots, selected rule and count stay private.

### Agreed session behavior

| Component | Agreed behavior |
| --- | --- |
| `ExperimentSession(definition)` | A regular mutable class with private state and read-only public properties. Each instance starts with its own three empty slots. |
| `TileTest` | A frozen data class with `item: Item`, `uid: str` and `fits: bool`. The slot position supplies its index. |
| `_slots` | Each position is empty at the start of play. Only the session writes records. Reset requires no access to these records. |
| `_test_count` | Increment once after storing a new `TileTest`, including when `fits` is false. Ignored events leave the count unchanged. |
| `phase` | Compute this read-only `SessionPhase` property from `_test_count` and `_selected_rule` using the [state rules](DESIGN.md#state-and-timing-rules). The controller handles `RESETTING` in Stage 4. |
| `_selected_rule` | Start with `None`. In `CHOOSING`, the first valid button press stores the shared `definition.options[button_index]` object. Subsequent presses leave it unchanged. |
| Scoring | Use `definition.is_correct_answer(rule)` for the accepted rule. This method returns a boolean. The session needs no separate correctness property or answered flag. |
| `test_tile(slot_index, uid, item)` | The controller resolves the UID first. In `READY` or `TESTING`, an empty slot accepts a tile. Compute `fits` with `definition.correct_rule.accepts(item)`, store the new `TileTest` and return that same object. Return `None` for ignored detections. |
| `select_answer(button_index)` | In `CHOOSING`, store and return the rule at the given button index. Return `None` for an ignored press. An incorrect choice also advances the session to `RESULT`. |
| Repeated detections | Accept a known UID in any eligible empty slot, including a UID already in another slot. Ignore further detections in an occupied slot, even if the UID changes. |
| Index bounds | Ignore slot indices outside 0–2 and answer button indices outside 0–4 before indexing. Leave the session unchanged. |

### Stage 3 record

| Checkpoint | Status |
| --- | --- |
| Design and approval | [Rounds 13–16](DESIGN.md#round-13--experiment-session) defined the session. The owner approved private slots, the private counter, the verification plan and implementation in [Round 16](DESIGN.md#round-16--private-slots-and-test-count). |
| Session tests | All 12 tests passed. They cover six slot orders, matches and nonmatches, occupied slots, repeated UIDs in separate slots, two physical copies, invalid indices, early and repeated answers, all five buttons in two orders and independent sessions. |
| Starter content | Loaded the YAML from outside the repository and played twice with parrot, elephant and tree in slots 2, 0 and 1. Birds scored incorrect and Animals scored correct. Each returned test matched its stored object. Repeated detections left the counter equal to the number of occupied slots. A second button press preserved the first choice. |
| Additional check | Exercised all 30 combinations of slot order and answer button with the starter definition. A different tag in an occupied slot preserved the original record and count in every case. |
| Regression suite | All 64 tests passed, including the 52 existing content, configuration, communication and firmware tests. The session check ran without initializing the Arduino or application logger. |
| Remaining integration | Controller callbacks, timers and reset handling belong to Stage 4. The running application and firmware are unchanged. |
| Commit | Awaiting owner commit. |

## Dependencies to revisit

- **Stage 4.** [Main](conf_bias_engine/main.py) currently opens a real serial port and calls the blocking `ArduinoCommunicator.read_loop()`. Settle ownership of session and timer logic before connecting the live event loop.
- **Stage 4.** Follow the [reset sequence](DESIGN.md#reset-sequence). Only `ALL_SLOTS_CLEAR` completes a reset. The communicator logs `TILE_RELEASED` independently. The controller needs no per-tile callback, expected-release list or warning for missing individual reports.
- **Stage 5.** The [protocol file](serial_protocol.json) and [firmware](arduino_controller/serial_handler.cpp) disagree on error events. The [slot timer](arduino_controller/tile_slot.cpp) currently releases one slot after 15 seconds. Resolve the permissible hardware hold time, the coordinated emergency release and `TAG_LOST` handling before the physical demo.
- **Stage 5.** Have [ArduinoCommunicator](conf_bias_engine/arduino.py) validate incoming slot and answer button indices. Log a warning and skip the callback when a serial event contains an out-of-range index.
- **Stage 6.** The [schematic](electronics_design/easyEDA_files/conf-bias.json) assigns D4 to LED1. The [firmware](arduino_controller/arduino_controller.h) uses D4 for RFID reset. Confirm the installed wiring and resolve the discrepancy before driving the indicators.
- **Stage 7.** Use the [agreed display geometry](DESIGN.md#4-software-architecture). The detailed main window questions from Round 8 remain deferred.
- **Stage 8.** Preserve the ordered callbacks, partial-line handling and shutdown behavior covered by the [communicator tests](conf_bias_engine/tests/test_arduino.py). Reuse the [verification scenarios](DESIGN.md#8-verification-plan) across stages.

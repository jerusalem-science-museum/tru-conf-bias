# What's the Rule? Implementation plan

**Current position — [Stage 5 implemented](#stage-5-record).** The [wiring update](#wiring-update-after-stage-5) aligns the firmware and Python with four answer buttons. The owner will handle the commit. The next design stage covers slot indicators.

[DESIGN.md](DESIGN.md) describes how the exhibit should behave. This plan records how each stage will be built, what the owner has approved and what has been verified.

## Roadmap

| Stage | Scope | Evidence needed to complete the stage | Status |
| --- | --- | --- | --- |
| 1. Domain objects | Define `LocalizedText`, `Item`, `Rule` and `ExperimentDefinition`. | Construct the Animals experiment in Python and test its relationships without files or devices. | Complete, `cca3ed3` |
| 2. Content loading | Load shared catalogs and experiment YAML, resolve references and build the UID lookup. | Load the [Animals example](DESIGN.md#5-domain-model-and-content-files). Resolve both elephant UIDs to one item, require explicit membership lists and preserve authored order. | Complete, `9361c70` |
| 3. Experiment session | Implement a single play, its slot records, accepted tests, state transitions, answer selection and scoring. | Exercise correct and incorrect rounds, repeated detections and two physical copies in automated tests without hardware, a display or real-time waits. | Complete, `34ff087` |
| 4. Controller and lifecycle | Implement the main event loop, startup, random selection, timers, device events, display requests, restart and reset. | Run consecutive simulated rounds with controlled time. Check idle and busy input, expiry and shutdown. A new session must wait for `ALL_SLOTS_CLEAR`. | Complete, `905e340` |
| 5. Arduino communication and hardware protection | Handle serial errors, lost tags, emergency release, missing confirmations and communication failures. | Exercise normal and failing exchanges in Python and the firmware simulation. Verify the timeout cause, full release and final confirmation. | Implemented and tested in simulation |
| 6. Slot indicators | Choose the LED model and slot mapping. Implement light commands, firmware control on D4 and Python integration. | Verify each slot independently shows a match or nonmatch and that reset clears all indicators. | Planned |
| 7. Display system | Choose the graphics library, implement display configuration, render artwork and trilingual content, and verify the mapping. | Preview every state using simulated data. Check all three example windows and all four button positions without an Arduino. | Planned |
| 8. Application integration | Connect the completed graphics, indicators and device recovery to the running application. | Simulate a visitor interaction from startup through reset into the next round. Check that input, timers and rendering remain responsive with both idle and busy serial input. | Planned |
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

This section records the API committed in `cca3ed3` for the original five-button layout. The [wiring update](#wiring-update-after-stage-5) reduced the number of options to four. See the [Stage 2 specification](#stage-2-design) for the agreed field renames and the additional content class.

**Goal.** Represent the [Animals experiment](DESIGN.md#5-domain-model-and-content-files) entirely in memory. Build the example directly in tests so the model can be exercised before a loader exists.

### Files and boundaries

The owner chose `experiment_content.py` for the authored content shared by multiple plays. At Stage 1, `experiment.py` still held `ConfBiasExperiment`. Stage 4 replaced it with the [controller](conf_bias_engine/experiment_controller.py).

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
| [config.yaml](config.yaml) | Configure the content directory. Stage 4 moved this setting to `experiment.content_dir`. |
| [conf_bias_engine/utils/config.py](conf_bias_engine/utils/config.py) | Anchor `CONFIG_FILE_PATH` to the project and resolve the content directory relative to it. Preserve support for explicit configuration paths in `get_config()`. |
| [conf_bias_engine/experiment_content.py](conf_bias_engine/experiment_content.py) | Rename the Stage 1 fields and update both comparisons. Add frozen `ExperimentContent`. |
| [conf_bias_engine/content_loader.py](conf_bias_engine/content_loader.py) | Add `load_content`, the private helpers below and `ContentLoadError`. Use the existing PyYAML dependency. |
| [items.yaml](content/items.yaml), [rules.yaml](content/rules.yaml), [birds_and_animals.yaml](content/experiments/birds_and_animals.yaml) | Supply the [Animals example](DESIGN.md#5-domain-model-and-content-files) with illustrative UIDs, image paths and translations. Artwork and other experiments come later. |
| [conf_bias_engine/tests/test_experiment_content.py](conf_bias_engine/tests/test_experiment_content.py) | Update constructor arguments, field access and tests for the new names. Preserve the Stage 1 behavior. |
| [conf_bias_engine/tests/test_content_loader.py](conf_bias_engine/tests/test_content_loader.py) | Exercise loading, shared references, read-only lookups and errors using temporary directories. |
| [conf_bias_engine/tests/test_config.py](conf_bias_engine/tests/test_config.py) | Exercise the default config location, absolute paths and relative path resolution independently of the working directory. |

### Configuration and public interface

Stage 2 introduced the content directory setting. The [current experiment configuration](#stage-4-timing-configuration) groups it with the visitor timers. In `utils/config.py`, `CONFIG_FILE_PATH` points to the repository's `config.yaml`. The loader preserves absolute paths and resolves relative paths against `CONFIG_FILE_PATH.parent`. Moving the project to the Pi leaves `"content"` pointing at the directory beside `config.yaml`.

The public entry point is `load_content(content_dir: Path) -> ExperimentContent`. Stage 4 startup calls `load_content(experiment_config.content_dir)` once and retains the result across plays.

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
| Separately load the starter files using `load_content(get_experiment_config().content_dir)`. | Six items, five rules, one experiment and four UID entries. Both elephant UIDs point to `items_by_name["elephant"]`. The correct rule is the same object as option 1 and `rules_by_name["animals"]`. |

### Stage 2 record

| Checkpoint | Status |
| --- | --- |
| Design and approval | The owner approved the specification after [Round 11](DESIGN.md#round-11--content-loading) and [Round 12](DESIGN.md#round-12--content-names-paths-and-errors), then explicitly requested implementation. |
| Implementation | Added the configurable content directory, renamed model fields, starter files, shared catalogs, UID lookup and loader error handling. Startup integration remains deferred. |
| Automated verification | All 28 model, configuration and loader tests passed. The full suite passed all 52 tests, including 24 serial and firmware tests. |
| Starter content | Loaded the configured content from the repository's parent directory. It included six items, five rules, one experiment and four UID entries. Both elephant tags resolved to the same item. The correct rule was the shared `animals` object at `options[1]`. The check required no artwork, serial connection or application logging setup. |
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
| Index bounds | Ignore slot indices outside 0–2 and answer button indices outside 0–3 before indexing. Leave the session unchanged. |

### Stage 3 record

These results describe the original five-button layout. See the [wiring update](#wiring-update-after-stage-5) for the four-button checks.

| Checkpoint | Status |
| --- | --- |
| Design and approval | [Rounds 13–16](DESIGN.md#round-13--experiment-session) defined the session. The owner approved private slots, the private counter, the verification plan and implementation in [Round 16](DESIGN.md#round-16--private-slots-and-test-count). |
| Session tests | All 12 tests passed. They cover six slot orders, matches and nonmatches, occupied slots, repeated UIDs in separate slots, two physical copies, invalid indices, early and repeated answers, all five buttons in two orders and independent sessions. |
| Starter content | Loaded the YAML from outside the repository and played twice with parrot, elephant and tree in slots 2, 0 and 1. Birds scored incorrect and Animals scored correct. Each returned test matched its stored object. Repeated detections left the counter equal to the number of occupied slots. A second button press preserved the first choice. |
| Additional check | Exercised all 30 combinations of slot order and answer button with the starter definition. A different tag in an occupied slot preserved the original record and count in every case. |
| Regression suite | All 64 tests passed, including the 52 existing content, configuration, communication and firmware tests. The session check ran without initializing the Arduino or application logger. |
| Remaining integration | Controller callbacks, timers and reset handling belong to Stage 4. The running application and firmware are unchanged. |
| Commit | `34ff087` — Implemented experiment session logic |

## Stage 4 design

**Goal.** Coordinate successive plays using the loaded `ExperimentContent`, the existing `ExperimentSession` and the [lifecycle rules](DESIGN.md#6-experiment-lifecycle). Exercise the controller and main loop with simulated serial input before hardware and graphics integration.

### Confirmed controller decisions

| Component | Agreed behavior |
| --- | --- |
| Controller | [ExperimentController](conf_bias_engine/experiment_controller.py) replaces `ConfBiasExperiment` from `experiment.py`. [Main](conf_bias_engine/main.py) creates the controller. The session stays private. |
| Startup | `start()` registers the reset, tile detection, answer button and all-clear callbacks before requesting the initial full release. It returns while waiting for clearance. |
| Event loop | In Stage 4, `Main` drives the loop. A background thread reads serial lines. The main thread dispatches queued events in order and checks timers. The same thread will service graphics when available. |
| Reset | Keep `_resetting: bool` on the controller. Follow the [reset sequence](DESIGN.md#reset-sequence) at startup and on restart or expiry. Wait for `ALL_SLOTS_CLEAR`. If it arrives outside reset, log a warning and ignore it. The communicator already logs individual releases. |
| Timing | Use one `_deadline: float \| None`. No deadline runs during reset or in `READY`. Each accepted test renews inactivity. An accepted answer replaces that deadline with the result deadline. |
| Expiration | Check the deadline in `update()` and before processing each tile or answer. When `now >= _deadline` for an active deadline, begin reset and ignore that input. Use processing time now. [Receipt timestamps](DESIGN.md#future-option--timestamp-serial-events) are a documented future option. |
| Time and selection | Accept a clock function defaulting to `time.monotonic` and a selection function defaulting to `random.choice`. Choose from the entire definition pool after reset. Tests can supply a controllable clock and a predetermined sequence of choices. |
| Slot eligibility | Extract the phase, index and empty-slot checks in [experiment_session.py](conf_bias_engine/experiment_session.py) into `can_test_slot(slot_index: int) -> bool`. Reuse this method inside `test_tile()` and in the controller before lookup. The method leaves the session unchanged. |
| Tile input | Ignore ineligible detections, including unknown tags in occupied slots. For an eligible empty slot, look up the UID, warn and request a single release if unknown, or pass the recognized item and UID to the session. |
| Display and indicators | Use `LoggingDisplay` in the application. Verify the [agreed requests](DESIGN.md#round-19--controller-dependencies-and-outputs) with `spec_set` mocks in controller tests. Declare the two indicator methods in [arduino.py](conf_bias_engine/arduino.py) for IDE support. Hardware commands belong to Stage 6 and graphics to Stage 7. |

### ExperimentController interface

The constructor stores six dependencies. Only `start()` and `update()` are public operations. There are no public properties.

```python
def __init__(
    self,
    arduino: ArduinoCommunicator,
    display,
    content: ExperimentContent,
    config: ExperimentConfig,
    clock: Callable[[], float] = time.monotonic,
    choose: Callable[[Sequence[ExperimentDefinition]], ExperimentDefinition] = random.choice,
) -> None: ...

def start(self) -> None: ...
def update(self) -> None: ...
```

The controller imports `ArduinoCommunicator` directly. Its tile and answer callbacks use `self._session` after checking for reset and session availability. The controller uses only the three agreed display methods.

**Logging.** Define `LOGGER = logging.getLogger("experiment")` in [utils/logging.py](conf_bias_engine/utils/logging.py). Move configuration and handler setup into `setup_logger() -> None`, which configures that same object. Call it once in the entry point of [main.py](conf_bias_engine/main.py) before constructing `Main`. Use the shared `LOGGER` import throughout, including in the [content loader](conf_bias_engine/content_loader.py), controller and development display. Remove the logging configuration patch around the import in [test_arduino.py](conf_bias_engine/tests/test_arduino.py).

| Private fields | Purpose |
| --- | --- |
| `_arduino`, `_display` | Register callbacks, issue release and indicator requests, and present each screen. |
| `_content`, `_config` | Reuse the catalogs, experiment pool and configured durations across plays. |
| `_clock`, `_choose` | Read monotonic time and select a definition from the full pool. |
| `_session` | Initially `None`. Keep the outgoing session through reset and replace it on a valid all-clear. |
| `_resetting` | Initially `False`. Set before requesting release and clear when the new session is ready. |
| `_deadline` | Initially `None`. Hold one absolute expiration time for inactivity or the result. |

### Event handling

`start()` registers the four callbacks below before invoking `_begin_reset()`. Repeated starts during reset or play do nothing. `update()` checks the current deadline and calls `_begin_reset()` on expiry. The two gameplay callbacks call `update()` first, then ignore input during reset or without a session.

| Private method | Trigger and behavior |
| --- | --- |
| `_begin_reset()` | Shared by startup, the `RESET` callback and expiration. Ignore a repeated reset. Set the reset flag, cancel the deadline, call `clear_slot_indicators()` and request `release_all_tiles()`. |
| `_on_all_slots_clear()` | Warn and return unless resetting. Choose a definition, create a fresh session, leave reset and call `show_instructions(definition)`. Keep `READY` untimed. |
| `_on_tile_detected(slot_index: int, uid: str)` | Check eligibility, resolve the UID and route unknown tags to warning and single-slot release. For each accepted test call `set_slot_indicator(slot_index, test.fits)` and renew inactivity. On test three call `show_choices(definition)`. |
| `_on_button_pressed(button_index: int)` | Ignore a rejected press. For the first accepted rule, compute `correct` using the definition, call `show_result(definition, selected_rule, correct)` and replace inactivity with the result deadline. |

The Arduino stubs `set_slot_indicator(self, slot_index: int, fits: bool) -> None` and `clear_slot_indicators(self) -> None` send no serial traffic. Stage 6 will implement the commands. Controller tests use mocks restricted to `ArduinoCommunicator` and `LoggingDisplay` to check arguments and call order.

### Stage 4 timing configuration

The [configuration file](config.yaml) groups the content directory and visitor intervals together.

```yaml
experiment:
  content_dir: "content"
  inactivity_timeout_seconds: 30
  end_of_experiment_timeout_seconds: 10
```

[utils/config.py](conf_bias_engine/utils/config.py) exposes the following interface.

```python
@dataclass
class ExperimentConfig:
    content_dir: Path
    inactivity_timeout_seconds: float
    end_of_experiment_timeout_seconds: float


def get_experiment_config() -> ExperimentConfig: ...
```

All three settings are required. `get_experiment_config()` resolves the content path when loading the experiment settings. The dataclass validates both intervals as finite positive numbers in `__post_init__()`. Startup reports invalid settings before opening the serial port.

These provisional values supported Stage 4 simulation. The first tile can remain held across three inactivity intervals and the result interval. [Stage 5](#stage-5-design) replaced the original 15-second cutoff and updated these intervals.

The `arduino` section has two independent, required timeouts. `get_arduino_config()` loads both into `ArduinoConfig`, using the same finite positive seconds check as `ExperimentConfig`. `Main` stores the full configuration in `self._ard_config` and passes `serial_read_timeout_seconds` to `serial.Serial` when opening the port. The communicator preserves the supplied port's timeout.

### Stage 4 main loop

The reader is the only worker thread. The main thread runs the controller and handles events.

| File | Responsibility |
| --- | --- |
| [main.py](conf_bias_engine/main.py) | Read the experiment and Arduino settings and call `load_content(experiment_config.content_dir)` before opening serial. The loader already logs `ContentLoadError`. Exit with a nonzero status on failure. Construct the communicator, display and controller once. |
| [arduino.py](conf_bias_engine/arduino.py) | Separate the reader lifecycle from event dispatch. Keep the existing serial framing, partial-line buffer, ordered queue, callbacks and end marker. |
| `experiment_controller.py` | Register callbacks and request the initial release in `start()`. Keep the expiry check in both `update()` and the gameplay callbacks. |
| [logging_display.py](conf_bias_engine/logging_display.py) | `Main` constructs the temporary `LoggingDisplay` and passes it to the controller. It logs `show_instructions(definition)`, `show_choices(definition)` and `show_result(definition, selected_rule, correct)`. |

#### Communicator methods

- `start_reader() -> None` starts the existing serial reader and retains its thread handle.
- `process_next_event(timeout_seconds: float = 0.0) -> bool` dispatches at most one event on the caller's thread. It returns `True` after dispatch or an idle wait, and `False` on the end marker after earlier events have been consumed. A zero timeout gives a nonblocking poll.
- `stop_reader() -> None` signals shutdown and joins the reader. Preserve the reader's existing responsibility for closing the port once. Cover failure before the worker starts separately.

Remove `read_loop()` and `_process_events()`. Update `Main.run()` and the communicator tests to use these three methods.

```python
def run(self) -> None:
    try:
        self.arduino.start_reader()
        self.controller.start()
        while self.arduino.process_next_event(
            timeout_seconds=self._ard_config.event_queue_timeout_seconds
        ):
            self.controller.update()
    finally:
        self.arduino.stop_reader()
```

The configured queue wait (currently 10 ms) applies only to an empty queue. An event wakes the loop immediately. Every dispatched event gives timers a turn even when the queue stays busy. The background reader uses the separate serial read timeout (currently 250 ms).

**Shutdown.** Preserve existing behavior. The reader logs read failures, queues the end marker and closes the port. The main thread dispatches earlier events in order while callbacks succeed. Write exceptions continue to propagate. The loop always requests shutdown and joins the reader in `finally`.

### Stage 4 record

| Checkpoint | Result |
| --- | --- |
| Approval | The owner approved the Stage 4 scope following [Round 21](DESIGN.md#round-21--logging-and-the-main-loop). Serial failure handling remains in Stage 5. |
| Controller | [Eight tests](conf_bias_engine/tests/test_experiment_controller.py) exercised registered callbacks with a controlled clock and chooser. They cover startup, restarts, both answers, unknown and repeated tags, ignored inputs, display and indicator calls, deadline precedence, unexpected all-clear warnings and consecutive plays. |
| Configuration and logging | Temporary YAML files covered whole and fractional durations, missing settings and invalid values. A fresh Python process imported the application without reading configuration or opening a log file. Startup configured the shared logger once. |
| Main loop and serial | [Application tests](conf_bias_engine/tests/test_main.py) and [communicator tests](conf_bias_engine/tests/test_arduino.py) covered idle and busy queues, partial lines, ordered main-thread callbacks, indicator stubs, startup and dispatch failures, Ctrl+C, disconnection and a single port close. |
| Starter content | Ran the application with a simulated port, a controlled clock and the project YAML. Birds scored incorrect and Animals scored correct. A manual restart, an idle result timeout and an inactivity timeout during sustained input each led to another all-clear and fresh instructions. Only the unknown tag in an eligible slot triggered a single release. |
| Regression suite | All 86 tests passed before the Arduino timeout configuration change using `python -B -m unittest discover -s conf_bias_engine/tests`, including the host C++ simulations. |
| Arduino timeout configuration | Updated tests for required settings, validation, serial port setup and the main loop's queue wait. The owner will run the updated suite. |
| Content directory | Moved `content_dir` under `experiment` and removed the separate configuration read. Updated the path, controller and startup tests. The owner will run the updated suite. |
| Remaining work | The firmware is unchanged. Verify the hardware cutoff and serial failure policy in Stage 5 before physical testing. Slot lights and graphics remain in Stages 6 and 7. |
| Commit | `905e340` — Implemented experiment controller, event loop, and configurable timeouts |

## Stage 5 design

**Scope.** Keep physical protection on the Arduino and gameplay decisions in Python. The [protocol reference](serial_protocol.json) now documents the existing `ERROR` format. Add new messages to that reference as their implementations are agreed and introduced. No runtime parser depends on this file.

### Timing settings

| Setting | Stage 4 | Stage 5 |
| --- | --- | --- |
| `experiment.inactivity_timeout_seconds` | 30 | 120 |
| `experiment.end_of_experiment_timeout_seconds` | 10 | 60 |
| `experiment.release_timeout_seconds` | — | 5 |
| `arduino.serial_write_timeout_seconds` | No timeout | 1 |
| `MAX_HOLD_MS` in [tile_slot.cpp](arduino_controller/tile_slot.cpp) | 15,000 | 900,000 |

The first accepted tile can remain held for nearly 420 seconds across three inactivity intervals and the result interval, plus communication and processing delays. The target of 900 seconds is a software decision. The [bench notes](demo_code/rfid_tile_holders/README.md) leave the magnet's repeated-use rating unverified. Confirm the permissible on-time and duty cycle for the actual assembly before deploying a longer hold.

### Changes by file

| Files | Responsibility |
| --- | --- |
| `config.yaml`, `conf_bias_engine/utils/config.py` | Update the two visitor timeouts. Load and validate `release_timeout_seconds` in `ExperimentConfig` and `serial_write_timeout_seconds` in `ArduinoConfig`. |
| `arduino_controller/tile_slot.h`, `tile_slot.cpp`, `arduino_controller.h` | Add `LOST`. Route an expired hold through the same full release logic as `RELEASE_ALL`. |
| `arduino_controller/serial_handler.h`, `serial_handler.cpp`, `serial_protocol.json` | Add the `HOLD_TIMEOUT` slot error and document the wire format. |
| `conf_bias_engine/arduino.py` | Add `ArduinoCommunicationError`, track reader state, check writes and notify the controller of a hold timeout via a dedicated callback. The communicator logs the slot and UID. |
| `conf_bias_engine/experiment_controller.py` | Register the hold timeout callback. Reuse the reset logic to clear indicators, cancel visitor timers and wait for confirmation. Keep accepted tests and indications on tag loss. |
| `conf_bias_engine/main.py` | Configure the write timeout and handle critical communication errors during startup or operation. |

### Agreed behavior

- On hold expiry the Arduino initiates a coordinated release and reports `ERROR HOLD_TIMEOUT <slot_index> <uid>`. Python waits for `ALL_SLOTS_CLEAR` without sending a second release command.
- A blocked single-slot release leaves other slots playable. A blocked full release keeps the exhibit in `RESETTING`.
- Use the controller's existing deadline to report a delayed full release once. Remain in `RESETTING` and accept a late confirmation. Exercise both timely and late confirmations, repeated updates and subsequent resets.
- Add `LOST` to the [slot state machine](arduino_controller/tile_slot.cpp). On tag loss during a hold, keep the magnet off and ignore both returning and replacement UIDs. Both release commands use the existing `releaseTile()` path to start the quiet period. Cover a delayed rejection of an unknown UID as well as a full reset.
- Load the new write timeout through `ArduinoConfig` and pass it to `serial.Serial` in `Main`. Treat serial open, read and write failures, including write timeouts, and rejected commands as critical. Report them to the main thread using `ArduinoCommunicationError`, run cleanup, log once and exit with a nonzero status.
- Use `Queue[str]` for serial lines and remove the `None` marker. The main thread requests shutdown through `_stop_requested`. The reader stores any read exception in `_read_error` before setting `_reader_stopped` on exit.
- In `process_next_event()`, check `_reader_stopped` once after the queue wait and before dispatch. If set, call `_raise_if_read_failed()` and return `False` on a clean stop. Verify that a failure takes priority over a queued line and is also reported on a queue timeout. An idle timeout with a running reader still returns `True`.
- Call `_raise_if_read_failed()` first in `_send_command()`. A write to a closing port could mask the original read error.
- Compare the return value of `write()` with the size of the encoded command including its terminator. Report a short write through the same critical failure path. The [firmware tests](conf_bias_engine/tests/test_serial_events.py) document that a partial command without a newline receives no reply.

### Stage 5 record

| Checkpoint | Result |
| --- | --- |
| Approval | The owner approved Stage 5 after [Round 28](DESIGN.md#round-28--emergency-release). The Arduino controls emergency release even when the Pi is unavailable. |
| Startup error handling | The separate configuration exception was reverted. [main.py](conf_bias_engine/main.py) retains the nested `try` blocks so configuration errors are handled only during construction and communication failures are handled throughout the run. |
| Firmware | The [host simulations](conf_bias_engine/tests/test_serial_events.py) verified the 900,000 ms boundary, simultaneous release of held magnets without a Pi command, blocked release, final confirmation and recovery from tag loss via either release command. |
| Python | [Controller tests](conf_bias_engine/tests/test_experiment_controller.py) and [application tests](conf_bias_engine/tests/test_main.py) verified emergency reset without a duplicate command, preserved progress after tag loss, timely and late all-clear, one diagnostic per delayed release and a fresh session after confirmation. |
| Serial and configuration | [Communicator tests](conf_bias_engine/tests/test_arduino.py) and application tests covered clean shutdown, read failure priority, skipped writes, rejected commands, open and write errors, timeouts, short writes, logging, cleanup and exit status. [Configuration tests](conf_bias_engine/tests/test_config.py) covered valid, missing and invalid durations. |
| Regression suite | All 106 tests passed with `python -B -m unittest discover -s conf_bias_engine/tests` in the project virtual environment, including 16 firmware tests. Coverage includes a late confirmation received between timer checks and a single blocked release while another slot accepts a tile. |
| Nano build | `arduino-cli compile --fqbn arduino:avr:nano arduino_controller` succeeded with the AVR core and MFRC522 library. The sketch uses 8,344 bytes of flash and 438 bytes of global RAM. |
| Hardware pending | No firmware upload or physical tests. Verify the magnet rating, duty cycle, release behavior and serial disconnect handling on the installed system before deployment. |

## Wiring update after Stage 5

[Round 29](DESIGN.md#round-29--four-answer-buttons-and-nano-wiring) sets the current pin assignments. The [firmware](arduino_controller/arduino_controller.h), [serial protocol](serial_protocol.json) and [session](conf_bias_engine/experiment_session.py) use answer indices 0–3. The [Animals experiment](content/experiments/birds_and_animals.yaml) offers four choices. The shared catalog still contains all five rules.

| Check | Result |
| --- | --- |
| Regression suite | All 109 tests passed with `python -B -m unittest discover -s conf_bias_engine/tests`. The simulated sketch checked the shared RFID reset on D3. Pressing A0 through A5 in sequence produced four answer events and one reset. A4 produced no event. |
| Starter content | Checked all 24 combinations of slot order and answer button using the project YAML and a simulated serial port. Each round ignored index 4, accepted the first valid choice, scored only Animals as correct and restarted successfully. |
| Nano build | `arduino-cli compile --fqbn arduino:avr:nano arduino_controller` succeeded with 8,342 bytes of flash and 430 bytes of global RAM. No upload or physical testing. |
| Pending | Verify the installed wiring. D4 is reserved for the addressable LED data line. LED control remains in Stage 6. |

## Dependencies to revisit

- **Deferred in Round 22.** Revisit general incoming event validation, including warnings and rejection of out-of-range serial indices, after Stage 5.
- **Deferred in Round 23.** Reconsider a heartbeat later. Discuss startup and recovery restrictions only if a heartbeat is adopted.
- **Stage 6.** Confirm the LED model, pixel count and physical order for the three slots. Define the serial commands for setting and clearing the indicators.
- **Stage 7.** Use the [agreed display geometry](DESIGN.md#4-software-architecture). The detailed main window questions from Round 8 remain deferred.
- **Stage 8.** Connect graphics and the completed hardware interfaces to the Stage 4 loop. Verify responsiveness under idle and sustained serial traffic and preserve the behavior covered by the [communicator tests](conf_bias_engine/tests/test_arduino.py). Reuse the [verification scenarios](DESIGN.md#8-verification-plan) across stages.

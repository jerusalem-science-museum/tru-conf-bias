# What's the Rule? Implementation plan

**Current position — Stage 1 verified.** The [content classes and tests](#stage-1-design) are implemented. All 33 tests passed. [Commit approval](#stage-1-record) is pending. Stage 2 has not started.

[DESIGN.md](DESIGN.md) describes how the exhibit should behave. This plan records how each stage will be built, what the owner has approved and what has been verified.

## Roadmap

| Stage | Scope | Evidence needed to complete the stage | Status |
| --- | --- | --- | --- |
| 1. Domain objects | Define `LocalizedText`, `Item`, `Rule` and `ExperimentDefinition`. | Construct the Animals experiment in Python and test its relationships without files or devices. | Verified, awaiting commit approval |
| 2. Content loading | Load shared catalogs and experiment YAML, resolve references and build the UID lookup. | Load the [Animals example](DESIGN.md#5-domain-model-and-content-files). Resolve both elephant UIDs to one item, handle blank rule membership and preserve authored order. | Planned |
| 3. Experiment session | Implement a single play, its slot records, accepted tests, state transitions, answer selection and scoring. | Exercise correct and incorrect rounds, repeated detections and two physical copies in automated tests without hardware, a display or real-time waits. | Planned |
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

All four classes use `@dataclass(frozen=True)`. The constructors take every field explicitly, including empty collections. The [relationship diagram](DESIGN.md#object-relationships) also shows where the future session fits.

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
| Approval to commit | Pending |
| Commit | None |

## Dependencies to revisit

- **Stage 4.** [Main](conf_bias_engine/main.py) currently opens a real serial port and calls the blocking `ArduinoCommunicator.read_loop()`. Settle ownership of session and timer logic before connecting the live event loop.
- **Stage 5.** The [protocol file](serial_protocol.json) and [firmware](arduino_controller/serial_handler.cpp) disagree on error events. The [slot timer](arduino_controller/tile_slot.cpp) currently releases one slot after 15 seconds. Resolve the permissible hardware hold time, the coordinated emergency release and `TAG_LOST` handling before the physical demo.
- **Stage 6.** The [schematic](electronics_design/easyEDA_files/conf-bias.json) assigns D4 to LED1. The [firmware](arduino_controller/arduino_controller.h) uses D4 for RFID reset. Confirm the installed wiring and resolve the discrepancy before driving the indicators.
- **Stage 7.** Use the [agreed display geometry](DESIGN.md#4-software-architecture). The detailed main window questions from Round 8 remain deferred.
- **Stage 8.** Preserve the ordered callbacks, partial-line handling and shutdown behavior covered by the [communicator tests](conf_bias_engine/tests/test_arduino.py). Reuse the [verification scenarios](DESIGN.md#8-verification-plan) across stages.

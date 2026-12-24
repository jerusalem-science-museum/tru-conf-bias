# What's the Rule? Exhibit design

## Where to resume

**Next session — Round 6, display design.** Rounds 1–5 and the reset follow-up are complete. Continue the design interview using the grilling skill. Ask the next set of independent questions together, recommend an answer for each and wait for the owner's decisions. Record agreed decisions here. The serial change was the only implementation approved so far.

The display is one physical screen behind four openings. Three show example images. The fourth changes from instructions to five choices aligned with physical buttons, then to the result. Hebrew, Arabic and English appear together. Start with the physical layout and calibration, then cover rendering, right-to-left text and how to keep the display responsive while Arduino events arrive. The graphics library and event loop are still open. [Main](conf_bias_engine/main.py) currently calls a blocking `ArduinoCommunicator.read_loop()` that dispatches callbacks on its calling thread.

| Checkpoint | Where things stand |
| --- | --- |
| Agreed design | Sections 5–6 describe the shared item and rule catalogs, immutable experiment definitions, per-play sessions and five states. The YAML examples, display, session logic and visitor timers are still design work. Section 4's controller arrangement is a proposal. |
| Implemented | Commit `d1b985b` adds the full-release exchange in section 7. Python receives individual releases and the authoritative `ALL_SLOTS_CLEAR` signal. New magnet activations pause during a full release. |
| Verified | All 24 tests passed, including simulated empty, partial and blocked releases. The Arduino Nano sketch compiled. The firmware has yet to be uploaded and tested on the physical exhibit. |
| Still open | Section 9 tracks deferred work. The slot lights need a command, `TAG_LOST` handling is undecided and the current 15-second per-slot firmware cutoff still needs the planned emergency release behavior. |

The [walkthrough](Whats-the-rule-exhibit-walkthrough-v2.pptx) is in this repository. The original HTML demo, `מה הכלל_ (גרסת ניסיון) (2).html`, sits one directory above it in the local workspace. Section 3 records which prototype behaviors were adopted or deferred.

## 1. Project objectives

Visitors see three examples, test three physical tiles against a hidden rule, then choose the rule they think explains the group. Python runs the experiment on the Raspberry Pi. The Arduino handles the physical controls.

The [walkthrough](Whats-the-rule-exhibit-walkthrough-v2.pptx) illustrates the visitor experience. The HTML prototype explores a single Animals experiment. The decisions below establish which parts of each belong in the exhibit. Later rounds will record any revisions and why they were made.

## 2. Exhibit behavior

1. On startup, run the hardware release sequence in `RESETTING`. Once it completes, enter `READY` with three examples in separate windows on one display. A fourth region shows the instructions. Present text in Hebrew, Arabic and English together. Wait indefinitely for the first accepted tile.
2. Accept three distinct physical tiles in any slot order. Two copies of the same item with different tag IDs count as two tests. The Arduino holds each detected tile with its electromagnet. If a UID is unknown, Python logs a warning and requests release of that slot. The unrecognized tile consumes no test.
3. For each accepted tile, Python records the tile and its result in the corresponding slot. It tells the Arduino to light that slot green for a match or red for a nonmatch. Both outcomes count as tests. Each slot contributes at most one test per session.
4. After the third test, replace the instructions with five possible rules in the authored order. Each physical button selects the corresponding row.
5. Accept one answer and reveal the correct rule. Keep all tiles held and their indicators lit through the result.
6. Restart on request, on inactivity during testing or choosing, or when the result display times out. Release the tiles, confirm clearance and start a fresh session with a random experiment. Pressing restart in `READY` refreshes the examples. The random draw can repeat the same definition.

**Example from slides 2–6.** Eagle, owl and dove appear in the windows. The hidden rule is Animals. Parrot and elephant turn their respective slots green. Tree turns its slot red. Selecting Birds is incorrect. Selecting Animals is correct.

## 3. Design decisions

### Round 1 — Foundations

**Revised in Round 3.** Q1 and Q5 originally placed a matching UID list in each experiment. Items now own the UIDs and rules own the member item IDs. The green and red indications are unchanged.

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. What defines an experiment? | Generate combinations or author them in advance. | Author three examples, a hidden rule, five answer options and the list of matching RFID tag IDs for each experiment. | Authors control the relationship between the examples, choices and physical tiles. No field for an intended misleading hypothesis is required. |
| Q2. Where do item details live? | Repeat them in each experiment or share a catalog. | Use one shared item catalog. | An item can appear in several experiments. Its representation and the relationship between items and tags need further design. |
| Q3. Does the tray change? | Swap tiles between experiments or keep one inventory. | Use the same physical inventory across experiments. | A new experiment can begin without staff changing the tray. A tile can match one experiment and fail another. |
| Q4. What makes an answer correct? | Accept every rule consistent with the observations or score against the hidden rule. | Exactly one of the five choices is correct. | Three tests may leave several plausible answers. The experiments still have a single scoring criterion. |
| Q5. What does a tile test measure? | Evaluate competing hypotheses or check the current experiment's matching tag list. | Check membership by RFID tag ID and update the slot result and light. | Testing requires only the current experiment's membership data. Analysis of the visitor's reasoning is outside the current scope. |
| Q6. How does the visitor advance? | Ask for a separate confirmation as in the HTML demo or advance automatically. | Show the choices after three distinct tests. Allow one answer, with no undo or retry. | The walkthrough uses five answer buttons and a separate restart button. No additional ready action is needed. |
| Q7. How long are tiles held? | Let individual slots expire during play or hold all accepted tiles until restart. | Hold tiles through the result. Keep a longer emergency timeout in firmware that releases all tiles and reports the cause to the Pi. | The physical evidence stays visible. Python must handle an exceptional release even if the visitor never pressed restart. |
| Q8. How are languages presented? | Switch languages or display them together. | Show Hebrew, Arabic and English simultaneously. | The layout must accommodate right-to-left and left-to-right text together, including all five answer rows. |
| Q9. What visitor data is collected? | Include the demo's personalized feedback and statistics or defer them. | Defer personalized feedback, experiment data collection and visitor statistics. | Only the current round's working state is needed for gameplay. Completing a round does not require saving a visitor record. |
| Q10. Who controls the experience? | Distribute experiment decisions across both devices or put them in Python. | Python controls the experiment. The Arduino handles physical I/O and hardware protection. | The Arduino needs no experiment content. Python must receive fault information and be able to request the right indication for each slot. |

### Round 2 — Content and session state

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1–2. How are physical copies represented? | Maintain a separate tile inventory or list the UIDs on each item. | Give each item zero or more UIDs. A digital-only item has an empty list. Confirmed in Round 3. | A replacement tag requires one edit. Multiple physical copies can share the same image, names and memberships. |
| Q3. Who defines membership? | Write matching UIDs into each experiment or associate items with a shared rule. | A rule lists the IDs of the items it accepts. Only the correct rule is evaluated. Confirmed in Round 3. | The same rule can be reused across experiments. Changing a shared rule changes every experiment that uses it as the answer. |
| Q4. How is content authored? | Embed definitions in Python or read YAML files. | Use YAML. Round 3 settles the layout. | The project already reads YAML for application configuration. Content can change independently of the Python code. |
| Q5. How are answers ordered? | Shuffle choices or preserve author order. | Keep the five options in the order supplied by the author. | Rendering and button handling must use the same ordered choices. |
| Q6. What happens to unknown tags? | Treat every unfamiliar UID as a negative result or reject it. | Log a warning, request release of that slot and leave the test count unchanged. | An unknown UID says nothing about whether the item fits. A recognized nonmember still counts and lights red. |
| Q7. What survives restart? | Reset individual fields or replace the session. | Load immutable experiment definitions once. Create a new session for each play. | Even if the same experiment is picked twice, previous placements and the previous answer cannot carry over. |
| Q8. What belongs in the session? | Let the session drive devices or keep it independent of I/O. | Keep the session independent of the Arduino and display. The simplest way to coordinate them is still open. | Tests can run a round without hardware. Coordination should fit the existing program without unnecessary layers. |
| Q9. When is content checked? | Run a validator at startup or consider a separate authoring tool. | No runtime verification of experiment definitions. Revisit an optional standalone checker once the YAML format is settled. | The application loads authored content. Recognizing unknown tags during play is a separate responsibility. |
| Q10. How is the next experiment chosen? | Exclude the previous experiment or draw from the whole pool. | Choose randomly from the full pool, allowing repeats. | This works with one experiment. Revisit repetition once several definitions exist. |

### Round 3 — Domain model and content files

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Which objects own the data? | Store matching UIDs per experiment or resolve a UID to an item and test it against a rule. | Adopt the shared item and rule model from Round 2. A session refers to one experiment definition. | Replacing a tag changes one item. Editing a rule affects every experiment that uses it. |
| Q2. How should an unused membership list appear? | Omit the key or keep it with an empty value. | Every rule includes `members`. A display-only rule can leave the value blank. Its Python object gets an empty list. | All rule records have the same fields. Only the designated correct rule needs membership data to score tiles. |
| Q3. Do two copies of an item count? | Count distinct item IDs or distinct physical tiles. | Two different UIDs for the same item count as two tests. | A visitor may choose either or both copies. A repeated reading of one UID is a different event. |
| Q4. How are the files organized? | Combine all content or use shared catalogs and individual experiments. | Store `items.yaml`, `rules.yaml`, `experiments/` and `images/` under `content/`. | Adding a new experiment can reuse existing items, images and rules. |
| Q5. How is trilingual text represented? | Repeat language fields across classes or share a value type. | Use a frozen `LocalizedText` data class with `he`, `ar` and `en` strings. | Item names, rules, instructions and result messages can use the same rendering interface. |
| Q6. When is content loaded? | Load per session or once at startup. | Load the catalogs and definitions once and keep them in memory. | Restarting a round reuses the content. Restarting the application picks up file edits. |
| Q7. What does an occupied slot retain? | Keep only the UID or also store its item and test result. | Retain the item, the exact UID and the boolean `fits` result. | A release or error event identifies the physical copy by slot and UID. The item and result remain available for display and testing. |

### Round 4 — States, timers and reset

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. When does a round become active? | Begin timing at startup or wait for the first accepted tile. | Each round starts in `READY` with no timer. The first accepted tile enters `TESTING`. | Visitors can study the examples for as long as they need. Round 5 adds a hardware reset before the first round. |
| Q2. When can a visitor restart? | Limit restart to active play or also allow it before the first test. | Accept restart in `READY`, `TESTING`, `CHOOSING` and `RESULT`. Ignore further requests during `RESETTING`. | Visitors can refresh the examples or abandon a partial round. |
| Q3. When do answer buttons work? | Process presses at any time or only while choices are visible. | Accept one answer in `CHOOSING`. Ignore answer buttons in every other state. | Early and repeated presses cannot select or change an answer. |
| Q4. How are duplicate reads handled? | Track detection history or use the existing slot records. | Accept one test per slot per session. A repeated detection in a filled slot leaves the test unchanged. | The session can derive progress from its three slots. An unknown UID never fills a slot. |
| Q5. What renews the inactivity timer? | Count all input or only meaningful progress. | The first accepted tile starts `inactivity_timeout_seconds`. Each subsequent accepted tile renews it, including the third. | An ignored event cannot keep a session alive. A possible warning and extension action are deferred. |
| Q6. How long is the result visible? | Keep the inactivity timer or use a separate duration. | Selecting an answer ends the inactivity timer and starts `end_of_experiment_timeout_seconds`. | Reading time can be adjusted independently of testing time. |
| Q7. When can the next session start? | Start after issuing the release command or wait for physical release events. | Enter `RESETTING` and wait for confirmation. Round 4 originally required every expected `TILE_RELEASED` event. Round 5 makes `ALL_SLOTS_CLEAR` authoritative. | Switching off a magnet does not guarantee that the tile has cleared. |
| Q8. What happens on `TAG_LOST`? | Remove the test, retain the test or restart the round. | **Open by request.** | The diagram leaves this event unresolved. |
| Q9. What happens on emergency magnet timeout? | Continue the current session or reset the entire exhibit. | The Arduino initiates release of all tiles and reports the error. Python logs it and enters the reset sequence. | The release is already underway. The next session still needs confirmation that the tiles have cleared. |
| Q10. Where are durations configured? | Embed values in Python or use the application configuration. | Keep exhibit durations in `config.yaml`. The independent maximum hold time stays in firmware. | Tune visitor timing separately from hardware protection. Exact durations are open. |

### Round 5 — Hardware synchronization

| Question | Alternatives considered | Decision or proposal | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How does Python know release is complete? | Infer completion from individual events or add a final Arduino event. | Use `ALL_SLOTS_CLEAR` once all three firmware slots are `EMPTY`. Keep individual `TILE_RELEASED` messages. | The existing slot phases support a small check. This also covers an empty board and tiles still being identified when reset began. |
| Q2. Can new tiles activate during release? | Keep accepting tags or temporarily block new activations. | Use `releaseAllTileInProgress` to prevent empty slots from starting a new detection during a full release. | Continue reading the old tags so a blocked release is still detected. See section 7. |
| Q3. Should visitors see a reset message? | Show a progress message or measure the delay first. | Defer until the first exhibit demo has been tested. | A brief reset may need no extra screen content. |
| Q4. What should happen on a blocked release? | Start another round or wait for the obstruction to clear. | Stay in `RESETTING`. In a later phase, prompt the visitor to clear the affected slot and continue automatically when it clears. | The existing firmware reports a blocked release. A dedicated visitor prompt can wait. |
| Q5. How should the application start? | Go straight to `READY` or run the normal release sequence first. | Start in `RESETTING` and request `RELEASE_ALL`. | Python may have restarted while the Arduino was holding tiles from a previous session. |
| Q6. What units do timers use? | Implicit units or explicit names. | Use seconds and the suffix `_seconds` for Python timeout settings. Defer `release_timeout_seconds` until communication failure handling is designed. | The firmware retains its millisecond constants. A delay alone cannot establish that release succeeded. |

## 4. Software architecture

| Component | Agreed responsibility |
| --- | --- |
| Python on the Pi | Select and run an experiment, identify tiles, evaluate membership and answers, update the display, request light changes and manage restarts. |
| Arduino | Read RFID tags, debounce buttons, hold and release tiles, drive slot indicators as commanded, enforce the hardware timeout and report faults. |
| [ArduinoCommunicator](conf_bias_engine/arduino.py) | Carry events and commands between Python and the Arduino. Section 7 identifies missing capabilities. |

The session owns the logic of one play. It has no serial connection or display dependency. The existing [ConfBiasExperiment](conf_bias_engine/experiment.py) currently holds an Arduino reference and a logger. [Main](conf_bias_engine/main.py) constructs it and runs the communicator.

**Proposal for discussion.** Keep orchestration in one place. For example, use `ConfBiasExperiment` to handle the communicator callbacks, pass recognized items to the session and apply the resulting light and screen changes. `Main` can keep its startup role. This would avoid adding another controller alongside `ConfBiasExperiment`.

## 5. Domain model and content files

### Object relationships

```mermaid
classDiagram
    class Item {
        id
        name
        image
        rfid_uids
    }

    class Rule {
        id
        name
        members
    }

    class ExperimentDefinition {
        id
        examples
        correct_rule
        options
    }

    class ExperimentSession {
        phase
        slots
        selected_rule
    }

    Rule "*" --> "*" Item : members
    ExperimentDefinition --> "3" Item : examples
    ExperimentDefinition --> "5" Rule : options
    ExperimentDefinition --> "1" Rule : correct rule
    ExperimentSession --> "1" ExperimentDefinition
```

The correct rule is one of the five options. The two arrows to `Rule` show the order presented to the visitor and which choice scores as correct. A rule can include many items, and an item can belong to many rules.

| Term | Meaning |
| --- | --- |
| `LocalizedText` | Frozen Python data class holding Hebrew (`he`), Arabic (`ar`) and English (`en`) strings. Both `name` fields in the diagram use this type. |
| `Item` | One catalog entry with a stable ID, localized name, image and zero or more RFID UIDs. Each physical copy has its own UID. A digital-only item has no UIDs. |
| `Rule` | A stable ID, localized name and a list of member item IDs. Membership can include digital examples and physical items. |
| `ExperimentDefinition` | Reusable, immutable content for three examples, five ordered choices and one designated correct rule. |
| `ExperimentSession` | One play of a definition. It holds the phase, three slot positions and the selected rule, if any. Each occupied slot retains the item, UID and `fits` result. |

### Files and folders

The planned `content/` directory sits at the repository root. The tree shows the relevant existing files alongside the planned content. The second experiment filename illustrates how the collection can grow.

```text
tru-conf-bias/
├── DESIGN.md
├── config.yaml
├── serial_protocol.json
├── arduino_controller/
├── conf_bias_engine/
└── content/
    ├── items.yaml
    ├── rules.yaml
    ├── experiments/
    │   ├── birds_and_animals.yaml
    │   └── sea_creatures.yaml
    └── images/
        ├── eagle.png
        ├── owl.png
        ├── dove.png
        ├── parrot.png
        ├── elephant.png
        └── tree.png
```

The existing [config.yaml](config.yaml) keeps its `logging` and `arduino` sections for application settings. The three content examples below form one small, consistent Animals experiment. Their UIDs, image filenames and translations are illustrative.

### Item catalog — `content/items.yaml`

Each top-level key is the item ID. Each record contains `name`, `image` and `rfid_uids`. Image paths are relative to `content/`. Quote every UID to keep leading zeros and preserve it as text. Each UID belongs to one item.

```yaml
eagle:
  name: {he: "עיט", ar: "عقاب", en: "Eagle"}
  image: images/eagle.png
  rfid_uids: []

owl:
  name: {he: "ינשוף", ar: "بومة", en: "Owl"}
  image: images/owl.png
  rfid_uids: []

dove:
  name: {he: "יונה", ar: "حمامة", en: "Dove"}
  image: images/dove.png
  rfid_uids: []

parrot:
  name: {he: "תוכי", ar: "ببغاء", en: "Parrot"}
  image: images/parrot.png
  rfid_uids: ["00123456"]

elephant:
  name: {he: "פיל", ar: "فيل", en: "Elephant"}
  image: images/elephant.png
  rfid_uids: ["04A10B7F", "04B20C8E"]

tree:
  name: {he: "עץ", ar: "شجرة", en: "Tree"}
  image: images/tree.png
  rfid_uids: ["04C30D9F"]
```

The three starting examples are digital-only. The elephant has two physical copies. To replace the tag on either copy, change just its UID here.

### Rule catalog — `content/rules.yaml`

Each top-level key is a rule ID. Every rule has a localized `name` and a `members` key. List item IDs under `members`. A rule used only as a displayed alternative may leave the key blank, as `things_in_nature` does here.

```yaml
birds:
  name: {he: "ציפורים", ar: "الطيور", en: "Birds"}
  members: [eagle, owl, dove, parrot]

animals:
  name: {he: "בעלי חיים", ar: "الحيوانات", en: "Animals"}
  members:
    - eagle
    - owl
    - dove
    - parrot
    - elephant

living_things:
  name: {he: "יצורים חיים", ar: "الكائنات الحية", en: "Living things"}
  members: [eagle, owl, dove, parrot, elephant, tree]

flying_things:
  name: {he: "דברים שעפים", ar: "أشياء تطير", en: "Things that fly"}
  members: [eagle, owl, dove, parrot]

things_in_nature:
  name: {he: "דברים בטבע", ar: "أشياء في الطبيعة", en: "Things in nature"}
  members:
```

**Loading a blank membership list.** PyYAML's `safe_load` reads a bare `members:` as `None`. When constructing a `Rule`, convert that value to an empty list (`[]`). An explicit `members: []` already loads as an empty list. Both forms produce the same Python object state. Omitting the key is outside the agreed format.

### Experiment definition — `content/experiments/birds_and_animals.yaml`

Each file defines one experiment. Its `id` identifies the definition. The three `examples` refer to item IDs in display order. The five `options` refer to rule IDs in button order. The `correct_rule` ID appears exactly once in `options`.

```yaml
id: birds_and_animals

examples:
  - eagle
  - owl
  - dove

correct_rule: animals

options:
  - birds
  - animals
  - living_things
  - flying_things
  - things_in_nature
```

In this example the second button (index 1) selects `animals`. The definition contains no UIDs, copies of translated labels or mutable session data.

### From a tag to a result

At application startup, load all definitions and build a UID-to-item lookup from the shared catalog. During play, find the item for the detected UID and check whether its ID appears in the correct rule's members. A new session reuses the loaded content. Changes to YAML files take effect on the next application start.

| Example event | Lookup | Test against Animals | Effect |
| --- | --- | --- | --- |
| Either copy of an elephant is detected | `elephant` | Member | Green, count the test |
| A tree is detected | `tree` | Nonmember | Red, count the test |
| An unregistered tag is detected | Unknown | Skip | Release this slot, warn and keep the count |

The session can compare the rule ID at the selected button position with the correct rule ID. It never needs to evaluate the four other rules or compare translated text.

## 6. Experiment lifecycle

### State diagram

The first accepted tile is also the first test. A green or red result counts equally. The emergency transitions refer to the planned firmware event for a magnet timeout. The response to `TAG_LOST` remains undecided.

```mermaid
stateDiagram-v2
    [*] --> RESETTING
    READY --> TESTING : First accepted tile
    TESTING --> TESTING : Second accepted tile
    TESTING --> CHOOSING : Third accepted tile
    CHOOSING --> RESULT : Answer selected

    READY --> RESETTING : Restart
    TESTING --> RESETTING : Restart, inactivity or emergency
    CHOOSING --> RESETTING : Restart, inactivity or emergency
    RESULT --> RESETTING : Restart, result timeout or emergency
    RESETTING --> READY : ALL_SLOTS_CLEAR and fresh session loaded
```

### State and timing rules

| State | Accepted tests | Display and input | Timer |
| --- | --- | --- | --- |
| `READY` | 0 | Show examples and instructions. Accept the first valid tile or a restart. | None. Wait indefinitely. |
| `TESTING` | 1 or 2 | Keep the examples and instructions visible. Accept a tile in an unused slot or a restart. | Start `inactivity_timeout_seconds` on the first accepted tile. Renew it on the second. |
| `CHOOSING` | 3 | Show five choices. Accept the first answer button press or a restart. | Renew `inactivity_timeout_seconds` on the third accepted tile so the visitor has time to choose. |
| `RESULT` | 3 | Reveal the answer. Keep the tiles and lights in place. Accept a restart. | Cancel inactivity timing. Start `end_of_experiment_timeout_seconds` when the result appears. |
| `RESETTING` | No session at startup, otherwise 0–3 tests | Stop accepting tests, answers and further restart requests. Process hardware events and wait for `ALL_SLOTS_CLEAR`. | Neither visitor timer runs. |

Configure the two visitor timers under `experiment` in `config.yaml`. Choose the durations during testing. The independent maximum magnet hold time stays in firmware.

**Deferred diagnostic.** Revisit `release_timeout_seconds` when designing communication failure handling. It would tell Python when to warn about a missing or delayed `ALL_SLOTS_CLEAR` reply. The Arduino already reports a still-readable original tag via `ERROR RELEASE_BLOCKED`. Expiry would never force the exhibit into `READY`.

### One accepted test per slot

Use the session's three slot records as the source of progress. Only an empty slot in `READY` or `TESTING` can accept a test. Once filled, the slot retains its item, UID and result for that session. A duplicate detection cannot replace the record, advance the phase or renew the timer. No separate history of detection events is needed.

For example, accepting a tile in slot 2, reading it again and accepting another in slot 0 leaves two recorded tests. Slot 1 is the only remaining test position. An unknown tag is released without consuming a position or starting a timer.

### Reset sequence

1. Enter `RESETTING`, cancel visitor timers and stop accepting gameplay input. At startup there is no outgoing session. Otherwise keep its slot records for matching release events.
2. Clear the slot indicators. On startup or ordinary restart, send `RELEASE_ALL`. On emergency timeout, log the error and monitor the full release already initiated by the Arduino.
3. Match each `TILE_RELEASED` to its slot and UID where known. A normal full round produces three distinct confirmations, in any order. A pending tile may report a release before Python has ever seen its UID.
4. Wait for the Arduino's final `ALL_SLOTS_CLEAR` event. This completes the release even if Python missed an individual `TILE_RELEASED`. Log a warning for any expected confirmation that was missed, then proceed. Individual releases alone cannot complete a reset.
5. Discard any old session. Draw a definition from the loaded pool, create a fresh session, refresh the examples and instructions, and enter `READY` with no timer.

| Firmware state at the start of release | Expected messages in order |
| --- | --- |
| All three slots already empty | One `ALL_SLOTS_CLEAR` without a per-tile wait |
| One or two tiles held, remaining slots empty | A `TILE_RELEASED` for each held tile, then `ALL_SLOTS_CLEAR` |
| All three tiles held | Three `TILE_RELEASED` events, then `ALL_SLOTS_CLEAR` |
| A release is blocked | `ERROR RELEASE_BLOCKED` while the tag remains readable. The final event waits for completion. |

## 7. Hardware and software interfaces

### What exists today

- The [firmware](arduino_controller/arduino_controller.h) uses slots 0–2, answer buttons 0–4 and a separate restart button. Pressing restart emits `RESET`. Python can send `RELEASE_ALL` or `RELEASE_TILE` for a single slot.
- The [serial sender](arduino_controller/serial_handler.cpp) represents a UID as uppercase hexadecimal text, preserving leading zeros. The [protocol file](serial_protocol.json) specifies 4, 7 or 10 bytes per UID.
- The communicator exposes callbacks for `RESET`, `TILE_DETECTED`, `BUTTON_PRESSED`, `TILE_RELEASED` and `ALL_SLOTS_CLEAR`. Its blocking `read_loop()` dispatches callbacks on the calling thread, in arrival order.
- **Full release.** Python's `release_all_tiles()` sends `RELEASE_ALL` and returns immediately after writing the command. Register `set_on_tile_released_callback(callback)` for individual `(slot_index, uid)` reports and `set_on_all_slots_clear_callback(callback)` for the final zero-argument notification. The Arduino sends that notification once per completed full release, even for an empty board. A standalone `RELEASE_TILE` does not trigger it.
- The firmware and [serial tests](conf_bias_engine/tests/test_serial_events.py) use `ERROR` with an error type. The protocol file instead lists `SLOT_ERROR` and `COMMAND_ERROR`. This discrepancy remains open for the error-handling work.

### Agreed work for a later implementation

- **Slot lights.** Add a way for Python to command the Arduino to set a slot's indicator. The current serial commands cover release only. The command format and how to clear the indicators are open.
- **Emergency release.** The [current slot timer](arduino_controller/tile_slot.cpp) starts independently for each magnet and releases just that slot after 15 seconds without reporting why. The agreed behavior requires a substantially longer hardware limit, release of all tiles when it is reached, and an explicit timeout error to the Pi. The final limit needs to account for the hardware's permissible hold time.
- **Recovery.** Connect the release callbacks to the exhibit session and use its recorded slots to warn about missed individual releases. The communicator currently logs errors. It will need to forward them to the exhibit logic. A blocked release can generate `ERROR RELEASE_BLOCKED`. A lost tag can generate `ERROR TAG_LOST` without a later release event.

### What the all-clear event confirms

The [slot state machine](arduino_controller/tile_slot.cpp) already moves both pending and held tiles into `RELEASING` on a release request. It keeps the original UID under observation. Once that UID has gone unread for 1.5 seconds, the slot enters `EMPTY` and reports its release. The final event confirms that all three state machines have reached `EMPTY`. A different tag could still be present, or a reader could have missed a tag. This signal cannot prove that the physical recesses are vacant.

### Preventing new activations during a full release

The [sketch](arduino_controller/arduino_controller.ino) includes [arduino_controller.h](arduino_controller/arduino_controller.h). The controller functions already share the `tileSlots` array. They can share one `releaseAllTileInProgress` flag in the same way. Its value persists across calls to `loop()`, which can keep its existing three calls.

1. Start with `releaseAllTileInProgress` set to `false`. When `handleCommands()` accepts `RELEASE_ALL`, set it to `true` and begin releasing the slots. The planned emergency release should use the same mechanism.
2. On each subsequent pass, `handleTileDetection()` services the timers and passes the flag's current value to `pollIfDue()`. During full release, process reads only for slots still in `RELEASING`. Check the phase after the last timer check because it can change during an RFID read. Always finish reader cleanup.
3. After servicing the slots, `handleTileDetection()` checks whether a full release is in progress and all three slots are `EMPTY`. If so, send `ALL_SLOTS_CLEAR` once and set `releaseAllTileInProgress` to `false`.

This prevents an empty slot from entering `WAITING` and activating its magnet during the release. A new tile held in place through reset can become the first test of the next round once normal detection resumes.

## 8. Verification plan

The [Python communicator tests](conf_bias_engine/tests/test_arduino.py) cover callback dispatch. The [host simulation](conf_bias_engine/tests/serial_events/release_all.cpp) exercises the sketch and real slot logic with simulated readers, pins and timing. The following scenarios also cover future session logic and checks on installed hardware.

| Scenario | Expected observation |
| --- | --- |
| Start Python with all slots empty, then repeat with a tile still held. | Both runs start in `RESETTING` and send `RELEASE_ALL`. The empty board sends one final confirmation. The occupied board reports the tile release first. |
| Restart while a reader is confirming a tag that Python has never seen. | The pending tag is released. Python waits for the final confirmation even if it has no recorded tests. |
| Keep the original tag readable during reset. | The Arduino reports the blockage. No final confirmation is sent until release finishes. |
| Present a new tile in an empty slot while another slot is releasing. | The new magnet stays off until the Arduino sends `ALL_SLOTS_CLEAR`. Normal detection then resumes. |
| Omit one expected `TILE_RELEASED`, then deliver `ALL_SLOTS_CLEAR`. | Python logs the missing individual confirmation and starts the next session. |
| Release one unknown tile using `RELEASE_TILE` during play. | Its release does not emit a full-board confirmation or start a new round. |
| Wait in `READY` past both configured visitor timeouts. Press an answer button, then restart. | Only restart refreshes the session. The new session also waits indefinitely. |
| Accept a first tile, then repeat its detection and press an answer button. | One test is stored. Only the first detection starts the timer. Ignored input leaves the deadline unchanged. |
| Accept a second and third tile near the inactivity deadline. | Each acceptance renews the deadline. The visitor receives the full inactivity interval to choose. |
| Let the inactivity timer expire in `TESTING` or `CHOOSING`. | Enter `RESETTING` and release the tiles. No answer is recorded. |
| Answer just before the inactivity deadline. | The old deadline cannot dismiss the result. The separate result timer or a restart ends the round. |
| After three tests, report releases for slots 2, 0, 0 and then 1 with the matching UIDs. | The duplicate for slot 0 cannot replace slot 1. Remain in `RESETTING` until the final `ALL_SLOTS_CLEAR` event. |
| Place parrot, elephant and tree in different slot orders in the Animals example. | Green, green and red follow the respective tiles. All three count. Choices appear only after the third accepted test. |
| Present an unknown UID, then a known nonmember. | The unknown tag is released and logged without consuming a test. The nonmember counts and lights red. |
| Place both elephant copies in separate slots. | Both count. The slots refer to the same item and keep different UIDs. |
| Load a display-only rule with a blank `members:` key. | The rule has an empty Python list and can appear in the ordered choices. |
| Test three birds, then choose Birds in the Animals experiment. | Only Animals scores as correct, even when every tested tile matched. |
| Put the correct rule at different positions in the authored list. | The physical button associated with the displayed rule always selects that rule. |
| Press another answer button after scoring. | The recorded choice stays unchanged. |
| Restart with only one experiment available. | The old tiles are released. The same definition starts a new session without any previous tests or answer. |
| Reach the emergency hold limit. | All magnets switch off. Python logs the distinct error, clears indicators and enters `RESETTING` while the tiles are released. |
| Inspect the installed display. | The three example images fit the physical windows. All five trilingual answer rows align with their buttons. |

## 9. Open questions and future work

### Remaining design branches

- **Lifecycle** — keep `TAG_LOST` open for later discussion. Address a missing final `ALL_SLOTS_CLEAR` event alongside communication failures.
- **Display and I/O** — screen geometry, rendering library, light commands and fault handling.
- **Application structure** — Python interfaces, event processing, simulation and deployment.

### Deferred features

Test the first demo before deciding whether ordinary resets need a progress message. In a later phase, a blocked release should prompt the visitor to clear the affected slot. Continue automatically when it clears.

Consider a visible warning shortly before inactivity resets the exhibit. One idea is to let any of the five answer buttons extend the session. During `CHOOSING`, those same buttons select a rule, so the warning would need an explicit input policy. The current design gives answer buttons no extension behavior.

Consider a standalone script for checking new definitions separately from the exhibit application. After more experiments exist, consider avoiding immediate repetition when selecting the next one.

Revisit personalized explanations, analysis of testing strategies, experiment data collection and visitor statistics only in a later phase. The HTML prototype's treatment of non-birds as refuting tests is an example to review then. No such classification is needed in the current membership check.

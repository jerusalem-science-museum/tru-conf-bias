# What's the Rule? Exhibit design

## Where to resume

**Current — Stage 5 implemented.** [Round 29](#round-29--four-answer-buttons-and-nano-wiring) updated the button layout and Nano pin assignments. The [wiring update](IMPLEMENTATION_PLAN.md#wiring-update-after-stage-5) records the checks. Stage 6 will implement the slot indicators.

| Checkpoint | Where things stand |
| --- | --- |
| Agreed design | Sections 5–6 describe shared catalogs, immutable experiment definitions and one session per play. The session has four phases. The [controller](conf_bias_engine/experiment_controller.py) handles the fifth exhibit state, `RESETTING`, along with visitor timers. |
| Implemented | [Main](conf_bias_engine/main.py) loads the content and settings before opening serial. It runs the event loop and connects the controller to the communicator and [logging display](conf_bias_engine/logging_display.py). Each new session waits for `ALL_SLOTS_CLEAR`. |
| Verified | All 109 tests passed, including the firmware simulations. The sketch compiled for the Arduino Nano. |
| Still open | Verify the 15-minute hold limit and repeated use on the actual assembly before deployment. Section 9 tracks deferred work. |

The [walkthrough](Whats-the-rule-exhibit-walkthrough-v2.pptx) is in this repository. The original HTML demo, `מה הכלל_ (גרסת ניסיון) (2).html`, sits one directory above it in the local workspace. Section 3 records which prototype behaviors were adopted or deferred.

## 1. Project objectives

Visitors see three examples, test three physical tiles against a hidden rule, then choose the rule they think explains the group. Python runs the experiment on the Raspberry Pi. The Arduino handles the physical controls.

The [walkthrough](Whats-the-rule-exhibit-walkthrough-v2.pptx) illustrates the visitor experience. The HTML prototype explores a single Animals experiment. The decisions below establish which parts of each belong in the exhibit. Later rounds will record any revisions and why they were made.

## 2. Exhibit behavior

1. On startup, run the hardware release sequence in `RESETTING`. Once it completes, enter `READY` with three examples in separate windows on one display. A fourth region shows the instructions. Present text in Hebrew, Arabic and English together. Wait indefinitely for the first accepted tile.
2. Accept one recognized tile in each of the three slots, in any order. Two slots count as two tests even if they report the same UID. The Arduino holds each detected tile with its electromagnet. In an eligible empty slot, an unknown UID triggers a warning and a request to release that slot. It consumes no test. Ignore all further detections in an occupied slot.
3. For each accepted tile, Python records the tile and its result in the corresponding slot. It tells the Arduino to light that slot green for a match or red for a nonmatch. Both outcomes count as tests. Each slot contributes at most one test per session.
4. After the third test, replace the instructions with four possible rules in the authored order. Each physical button selects the corresponding row.
5. Accept one answer and reveal the correct rule. Keep all tiles held and their indicators lit through the result.
6. Restart on request, on inactivity during testing or choosing, or when the result display times out. Release the tiles, confirm clearance and start a fresh session with a random experiment. Pressing restart in `READY` refreshes the examples. The random draw can repeat the same definition.

**Example from slides 2–6.** Eagle, owl and dove appear in the windows. The hidden rule is Animals. Parrot and elephant turn their respective slots green. Tree turns its slot red. Selecting Birds is incorrect. Selecting Animals is correct.

## 3. Design decisions

[Round 29](#round-29--four-answer-buttons-and-nano-wiring) reduced the answer count from five to four. The layout, content and input decisions below reflect the current hardware.

### Round 1 — Foundations

**Revised in Round 3.** Q1 and Q5 originally placed a matching UID list in each experiment. Items now own the UIDs and rules own the member item IDs. The green and red indications are unchanged.

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. What defines an experiment? | Generate combinations or author them in advance. | Author three examples, a hidden rule, four answer options and the list of matching RFID tag IDs for each experiment. | Authors control the relationship between the examples, choices and physical tiles. No field for an intended misleading hypothesis is required. |
| Q2. Where do item details live? | Repeat them in each experiment or share a catalog. | Use one shared item catalog. | An item can appear in several experiments. Its representation and the relationship between items and tags need further design. |
| Q3. Does the tray change? | Swap tiles between experiments or keep one inventory. | Use the same physical inventory across experiments. | A new experiment can begin without staff changing the tray. A tile can match one experiment and fail another. |
| Q4. What makes an answer correct? | Accept every rule consistent with the observations or score against the hidden rule. | Exactly one of the four choices is correct. | Three tests may leave several plausible answers. The experiments still have a single scoring criterion. |
| Q5. What does a tile test measure? | Evaluate competing hypotheses or check the current experiment's matching tag list. | Check membership by RFID tag ID and update the slot result and light. | Testing requires only the current experiment's membership data. Analysis of the visitor's reasoning is outside the current scope. |
| Q6. How does the visitor advance? | Ask for a separate confirmation as in the HTML demo or advance automatically. | Show the choices after three distinct tests. Allow one answer, with no undo or retry. | The exhibit keeps the walkthrough’s separate restart button. No additional ready action is needed. |
| Q7. How long are tiles held? | Let individual slots expire during play or hold all accepted tiles until restart. | Hold tiles through the result. Keep a longer emergency timeout in firmware that releases all tiles and reports the cause to the Pi. | The physical evidence stays visible. Python must handle an exceptional release even if the visitor never pressed restart. |
| Q8. How are languages presented? | Switch languages or display them together. | Show Hebrew, Arabic and English simultaneously. | The layout must accommodate right-to-left and left-to-right text together, including all four answer rows. |
| Q9. What visitor data is collected? | Include the demo's personalized feedback and statistics or defer them. | Defer personalized feedback, experiment data collection and visitor statistics. | Only the current round's working state is needed for gameplay. Completing a round does not require saving a visitor record. |
| Q10. Who controls the experience? | Distribute experiment decisions across both devices or put them in Python. | Python controls the experiment. The Arduino handles physical I/O and hardware protection. | The Arduino needs no experiment content. Python must receive fault information and be able to request the right indication for each slot. |

### Round 2 — Content and session state

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1–2. How are physical copies represented? | Maintain a separate tile inventory or list the UIDs on each item. | Give each item zero or more UIDs. A digital-only item has `rfid_uids: []` in YAML and an empty tuple in Python (Round 10). | A replacement tag requires one edit. Multiple physical copies can share the same image, names and memberships. |
| Q3. Who defines membership? | Write matching UIDs into each experiment or associate items with a shared rule. | A rule lists the IDs of the items it accepts. Only the correct rule is evaluated. Confirmed in Round 3. | The same rule can be reused across experiments. Changing a shared rule changes every experiment that uses it as the answer. |
| Q4. How is content authored? | Embed definitions in Python or read YAML files. | Use YAML. Round 3 settles the layout. | The project already reads YAML for application configuration. Content can change independently of the Python code. |
| Q5. How are answers ordered? | Shuffle choices or preserve author order. | Keep the four options in the order supplied by the author. | Rendering and button handling must use the same ordered choices. |
| Q6. What happens to unknown tags? | Treat every unfamiliar UID as a negative result or reject it. | Log a warning, request release of that slot and leave the test count unchanged. | An unknown UID says nothing about whether the item fits. A recognized nonmember still counts and lights red. |
| Q7. What survives restart? | Reset individual fields or replace the session. | Load immutable experiment definitions once. Create a new session for each play. | Even if the same experiment is picked twice, previous placements and the previous answer cannot carry over. |
| Q8. What belongs in the session? | Let the session drive devices or keep it independent of I/O. | Keep the session independent of the Arduino and display. The simplest way to coordinate them is still open. | Tests can run a round without hardware. Coordination should fit the existing program without unnecessary layers. |
| Q9. When is content checked? | Run a validator at startup or consider a separate authoring tool. | Defer a general validator. Revisit an optional standalone checker once the YAML format is settled. | Round 11 adds specific fatal loading errors and UID checks. Recognizing an unknown tag during play remains a separate responsibility. |
| Q10. How is the next experiment chosen? | Exclude the previous experiment or draw from the whole pool. | Choose randomly from the full pool, allowing repeats. | This works with one experiment. Revisit repetition once several definitions exist. |

### Round 3 — Domain model and content files

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Which objects own the data? | Store matching UIDs per experiment or resolve a UID to an item and test it against a rule. | Adopt the shared item and rule model from Round 2. A session refers to one experiment definition. | Replacing a tag changes one item. Editing a rule affects every experiment that uses it. |
| Q2. How should an unused membership list appear? | Omit the key or keep it with an empty value. | Every rule includes `members`. Round 3 originally allowed a blank value. | Round 10 chose `frozenset()` for Python. The Stage 2 review tightened the YAML format to require `members: []` for rules with no members. |
| Q3. Do two copies of an item count? | Count distinct item IDs or distinct physical tiles. | Two different UIDs for the same item count as two tests. | A visitor may choose either or both copies. A repeated reading of one UID is a different event. |
| Q4. How are the files organized? | Combine all content or use shared catalogs and individual experiments. | Store `items.yaml`, `rules.yaml`, `experiments/` and `images/` under `content/`. | Adding a new experiment can reuse existing items, images and rules. |
| Q5. How is trilingual text represented? | Repeat language fields across classes or share a value type. | Use a frozen `LocalizedText` data class with `he`, `ar` and `en` strings. | Rule names use this type. Round 8 removes the separate item name. |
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
| Q8. What happens on `TAG_LOST`? | Remove the test, retain the test or restart the round. | Deferred until Round 24, which retained the test. | The experiment phase stays unchanged. |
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

### Round 6 — Physical display layout and calibration

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How are the openings arranged? | Follow the walkthrough or change the arrangement. | One screen behind three portrait example windows in a horizontal row and a wider window below. | The lower window shows instructions, choices and the result in turn. Final dimensions depend on the cabinet. |
| Q2. How are windows positioned? | Pixels, percentages or millimeters. | Use absolute pixels from the top-left of the screen in its installed orientation. | Each window must align with a fixed opening. |
| Q3. Where does the layout live? | Put dimensions in Python or in application settings. | Give each of the four windows an adjustable rectangle under `display` in `config.yaml`. | Installation adjustments apply to every experiment. Round 7 defines the fields. |
| Q4. How are answer rows positioned? | Divide the space evenly or set each center separately. | Configure four independent vertical centers in pixels from the top of the lower window. | Each row can be aligned to its button after fabrication. Moving the window moves all four rows together. |
| Q5. How are positions numbered? | Fixed physical order or order based on reading direction. | Examples run left to right from 0 to 2. Answer rows and buttons run top to bottom from 0 to 3 in all languages. | Round 7 defines how to represent the order and verify it at installation. |
| Q6. Do we need a calibration mode? | Add a dedicated alignment screen now or revisit it later. | **Deferred.** | Installation checks can be designed separately. |
| Q7. Do windows need extra margin settings? | Configure an inset for each window or adjust the visible area directly. | Omit extra margin settings for now. | Adjust the cutouts or the configured rectangles if the panel obscures content. |
| Q8. Should examples include names? | Show illustrations alone or incorporate names. | Include names in each item's visual design. | Round 7 places the lettering in the artwork. |

### Round 7 — Display settings, mapping and item artwork

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Which settings describe the layout? | Configure the physical areas and row positions or add more display settings now. | Use `example_windows`, `main_window` and `answer_row_centers` under `display`. | Section 4 gives the units and an example. |
| Q2. Who sets resolution and orientation? | Python or the operating system. | Configure both in the Pi's operating system. Run the application full screen. | Recheck alignment after changing either setting. |
| Q3. How does Python read the layout? | Pass raw YAML dictionaries around or follow the existing configuration pattern. | Use `ScreenArea` and `DisplayConfig` data classes and a `get_display_config()` loader. | The data classes are independent of the graphics library. |
| Q4. How does a position identify its content? | Maintain a mapping table or use list indices directly. | Use the same index for each example and its window. Use the same index for each option, row center and button. | Moving a row leaves its rule assignment unchanged. |
| Q5. When do we check the wiring? | At every startup or during installation. | Use the existing debug log at setup and after hardware changes. Correct any wiring errors, then align the rows visually. | Section 8 describes the procedure. No automatic startup check is needed. |
| Q6. How do we verify the software mapping? | Rely on the installation check alone or add automated tests. | Plan development tests for all three example positions and all four answer indices. | These tests can check placement and selection without the cabinet. |
| Q7. Where are item names drawn? | Draw labels in Python or include them in the image. | Prepare each item's artwork with its Hebrew, Arabic and English names. | The display shows the complete image. Round 8 removes the duplicate catalog field. |
| Q8. How should artwork fit? | Adapt each image during play or prepare files to fit. | Create artwork at the intended aspect ratio and resolution. Adjust the files once if needed. | The current physical tiles are 70 × 130 mm (7:13). The actual screen areas determine the pixel dimensions for display. |

### Round 8 — Item names and scope

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Does an item still need a localized name? | Keep a second copy of the names in YAML or rely on the finished artwork. | Remove `Item.name` and the `name` field from `items.yaml`. Keep `Rule.name` and `LocalizedText`. | Item IDs identify items for lookups and logs. The artwork supplies the three visible names. |
| Q2–11. How should the main window present each state? | Deferred by the owner. | No new display decisions. | Continue with implementation planning. The behavior and mapping agreed in earlier rounds still apply. |

### Round 9 — Implementation planning

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How should the work be divided? | Design all implementation details up front or work through separately approved stages. | Adopt the [nine stages](IMPLEMENTATION_PLAN.md#roadmap). Review the complete design of each stage before approving its implementation. | The first four stages can be exercised without the cabinet. The hardware and display work meet in Stage 8. |
| Q2. Where should progress be tracked? | Extend the design history or maintain a separate plan. | Keep stage specifications, progress, approvals and verification in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md). | Link to shared decisions here so each has one authoritative description. |
| Q3. How should work be committed? | Combine several stages or commit each verified stage separately. | Make one focused Git commit per verified stage after the owner approves the commit. | Each stage can be reviewed independently. |

### Round 10 — Stage 1 content objects

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Where do the four classes live? | Group them in `domain.py` or `experiment_content.py`, or split them across modules. | Keep all four in [experiment_content.py](conf_bias_engine/experiment_content.py) with a matching test module. | The name identifies the authored content shared across plays. |
| Q2. What does a loaded definition hold? | IDs or resolved objects. | Store the three `Item` objects and four `Rule` objects. The correct rule is the same object as its entry in the options. | Stage 2 resolves the IDs from YAML once. |
| Q3–4. How is shared content kept immutable? | Freeze only the definition or also freeze its contents. | Use frozen data classes for all four types. Use tuples for UIDs, examples and options. | Ordered data stays in the authored order across sessions. |
| Q5. How does a rule retain membership? | A list or an immutable set of item IDs. | Use `frozenset[str]`. | Membership ignores order and duplicates. This revises Round 3's in-memory representation. |
| Q6. How is artwork identified? | A string or a path object. | Use a `Path` relative to `content/`. | Constructing an item requires no image or file access. |
| Q7. Who checks an item? | The session or the rule. | `Rule.accepts(item)` checks the item's ID against the member IDs. | The rule needs no RFID or slot information. |
| Q8. Who checks an answer? | The session or the definition. | `ExperimentDefinition.is_correct_answer(rule)` compares the supplied rule's ID with the correct rule's ID. | The session decides when to accept an answer and records the selection. The definition stays unchanged. |

### Round 11 — Content loading

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How is content loaded? | A loader class or functions. | Use a public `load_content` function and focused helpers in `content_loader.py`. | Loading runs once at startup. The loaded data outlives the loader. |
| Q2. What does the loader return? | Only experiments and the UID lookup, or all four collections. | Return one frozen `ExperimentContent` data class holding the item catalog, rule catalog, experiment tuple and UID lookup. | Lookups and definitions share the same item and rule objects. |
| Q3. How is the content directory found? | A default in Python or a setting in `config.yaml`. | Round 12 chose a configurable path. Stage 4 grouped it under `experiment`. | Both machines can use the same relative path. |
| Q4. Which experiments are loaded? | An explicit list or directory discovery. | Load all `.yaml` files directly in `experiments/`, sorted by filename. Use the key declared inside each experiment file for its identity. | The order is reproducible. Random selection remains a later responsibility. |
| Q5. Which content ships in Stage 2? | Test data only or starter files in the repository. | Include the Animals example, both catalogs and the illustrative UIDs. The owner will add more files and artwork later. | The loader stores paths without opening images. |
| Q6. What happens on a load failure? | Skip broken content or stop startup. | Log a descriptive error and stop the program if loading fails. Never return a partial collection. | A missing file, malformed YAML, unresolved experiment reference or empty experiment pool must be visible to the operator. |
| Q7–8. What if a UID is ambiguous or loses its original spelling? | Overwrite or convert values, or report the source error. | Treat a UID assigned to different items and a non-string UID as fatal loading errors. | Name both items in a conflict. Tell authors to quote UIDs so YAML preserves leading zeros. |
| Q9. When is the loader connected to the application? | Wire it into startup now or defer integration. | Stage 2 keeps loading independent of `Main` and the Arduino. | Test the loader without opening a serial port or initializing the exhibit logger. |

### Round 12 — Content names, paths and errors

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How do we distinguish authored names, translated text and RFID tags? | Keep Stage 1's `id` fields or rename them consistently. | Use `name` for the stable key of each item, rule and experiment. Use `Rule.text` for translations. Apply the change to Python, YAML, lookups and tests. | A name identifies content. A UID identifies a physical copy. The artwork still contains the visible item labels. |
| Q2. Where does the content path belong? | Nested settings or a single top-level value. | Originally a top-level setting, the path now lives at `experiment.content_dir` alongside the visitor timers. | One setting works on Windows and the Pi. |
| Q3–4. Who locates the files? | Rely on the working directory or anchor configuration in the project. | Locate `config.yaml` from `utils/config.py`. Pass the resolved path explicitly to `load_content(content_dir)`. | Tests can choose a directory without modifying application settings. |
| Q5–6. Where do the catalogs live? | Expose mutable dictionaries or publish read-only lookups. | Define frozen `ExperimentContent` in `experiment_content.py`. Use `Mapping` annotations and `MappingProxyType` views of the three dictionaries. Keep experiments in a tuple. | Callers can look up shared objects without replacing entries. |
| Q7. Who reports a failed load? | Exit from the loader or leave process control to startup. | The loader logs one descriptive error using the `experiment` logger and raises `ContentLoadError`. When integrated, startup catches it and exits with a nonzero status. | Stage 2 can test failure behavior independently of `Main`, the serial port and logging setup. |
| Q8. What if a rule names an unknown item? | Accept all member strings or resolve each against the item catalog. | Treat an unknown member as a fatal loading error. | A typo must not silently change which tiles fit. |
| Q9. What content do tests use? | Depend on the installed catalog or create temporary directories. | Use temporary YAML files for automated tests and check the starter content separately. | Authors can change exhibit content without breaking the automated tests. |

### Round 13 — Experiment session

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Where does the session live? | Extend the existing controller or give the session its own module. | Use `experiment_session.py` and `tests/test_experiment_session.py` under `conf_bias_engine/`. | The session can run without logging setup, serial I/O or a display. |
| Q2 and Q5. How should code represent the phases? | A computed `SessionPhase` enum, stored phase or direct checks on progress. | Resolved in Round 14. | Section 6 defines the exhibit behavior. |
| Q3 and Q9. Who can change a slot? | Expose a mutable list or let the session manage its own records. | A mutable `ExperimentSession` keeps three private positions. An empty position holds `None`. An occupied position holds a frozen `TileTest(item, uid, fits)`. | The position supplies the slot index. Round 16 removed the originally planned read-only tuple property. |
| Q4. Who resolves the UID? | The controller or the session. | The controller looks up the UID and passes the recognized item and exact UID to the session. | The controller handles unknown tags and requests their release. |
| Q6. What if two slots report the same UID? | Count tests by unique UID or by occupied slot. | Accept each previously empty slot, even for the same UID. | A further detection in an occupied slot cannot replace its record. The catalog still forbids assigning one UID to different items. |
| Q7. What happens to invalid indices? | Raise an exception or ignore the input. | The session ignores indices outside slots 0–2 and answer buttons 0–3. Round 22 deferred additional validation in the communicator. | Negative indices must never select the last slot or option. |
| Q8. What must the session remember after an answer? | Retain the selected rule or only enough state to prevent a second answer. | Resolved in Round 14. | The existing `ExperimentDefinition.is_correct_answer(rule)` already scores a supplied rule and returns a boolean. |

### Round 14 — Session phases and scoring

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How does the session expose its phase? | Maintain a phase field, compute the phase or have callers inspect the slots. | Derive `phase` from the occupied slots and the selected rule. Return one of four `SessionPhase` values. The controller owns `RESETTING`. | The controller and display can share one definition of each phase. The exhibit can reset at startup before any session exists. |
| Q2. What survives the first accepted answer? | A flag or the chosen rule. | Store the selected `Rule` from the definition's options. | Its presence prevents another answer and preserves the visitor's choice without a separate flag. |
| Q3. Who scores an answer? | Add a nullable session property or reuse the definition's method. | Call `definition.is_correct_answer(rule)` only for an accepted answer. It returns a boolean. | An ignored button press never produces a score. |
| Q4. What should `test_tile` return? | Return the slot record or a boolean indicating acceptance. | Return the newly stored `TileTest` for an accepted detection and `None` for an ignored detection. | The controller can read `fits` directly. A test with `fits=False` still counts. |
| Q5. What should `select_answer` return? | Return the selected rule or report acceptance separately. | Return the same `Rule` stored in `_selected_rule` for an accepted press and `None` for an ignored press. | The controller can pass the returned rule to `definition.is_correct_answer(rule)`. A wrong answer still ends play. |

### Round 15 — Session properties and reset

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Should callers read the selected rule and test count? | Expose both properties or keep them internal. | Omit public `selected_rule` and `test_count` properties. | The controller receives the rule from `select_answer()` and reads progress through `phase`. |
| Q2. Should the session store its phase? | Update a field on every transition or compute the phase on access. | Keep `phase` as a computed property. | The selected rule and number of accepted tests determine the phase. Round 16 settled how to maintain the count. |
| Q3. Does the session still need the UID? | Pass only an item or pass the exact UID and its item. | Keep the UID argument to `test_tile()` and the UID in `TileTest`. | One item can represent multiple physical copies. The test records which tag was read. |
| How should the controller use release events? | Match each release against session records or use individual events for logging only. | Only `ALL_SLOTS_CLEAR` completes a reset. The communicator logs `TILE_RELEASED` events. | The controller needs no list of expected releases and issues no warnings about missing individual events. This removes the reset use case for a public `slots` property. |

### Round 16 — Private slots and test count

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Should callers see the slots? | Expose a read-only tuple or keep the records entirely private. | Keep `_slots` private. Only `definition` and `phase` are public properties. | The controller receives each accepted `TileTest` directly. Reset depends only on `ALL_SLOTS_CLEAR`. |
| Q2. How should the session count tests? | Count occupied positions on every phase query or maintain a private counter. | Start `_test_count` at zero and increment it once after storing a test in an empty slot. | Both matches and nonmatches count. Ignored inputs leave the counter unchanged. |
| Q3. How should a session be verified? | Use the installed exhibit or exercise one play in memory. | Use in-memory definitions to test input handling, phase transitions, scoring and independent plays. | The owner approved the verification plan and implementation. See the [Stage 3 results](IMPLEMENTATION_PLAN.md#stage-3-record). |

### Round 17 — Controller architecture

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Which class coordinates play? | Extend the existing class or introduce a separate controller. | Rename `ConfBiasExperiment` to `ExperimentController` and `experiment.py` to `experiment_controller.py` during Stage 4. | One controller coordinates successive sessions. Update the import and construction in `Main` with the rename. |
| Q2. How should startup and event handling work? | A dispatch thread, constructor callbacks, periodic checks in the existing loop or a main loop that processes queued events. | Round 18 chose the main loop. | Idle periods still need timer checks. The existing reader thread queues serial lines and the calling thread dispatches them in order. |
| Q3. How does the controller represent reset? | Extend the session enum or keep reset in the controller. | Use a private `_resetting: bool` field in the controller. | Startup can reset without a session. Ignore gameplay and repeated restarts during reset. Only `ALL_SLOTS_CLEAR` completes it. |
| Q4 and Q9. How should time and selection work? | Timer threads or a deadline checked on the event thread. Fixed or replaceable time and selection functions. | Use one optional monotonic deadline. Accept clock and chooser functions defaulting to `time.monotonic` and `random.choice`. | The visitor timers are mutually exclusive. Tests can advance time and select definitions deterministically. |
| Q5. Which takes precedence at expiry? | Expire first, process gameplay first or use the event's receipt time. | Round 18 chose expiration first. | The current serial queue contains text without receipt timestamps. |
| Q6. What timing settings belong in configuration? | Tune the inactivity and result intervals separately. | Add `ExperimentConfig` and the [two provisional intervals](IMPLEMENTATION_PLAN.md#stage-4-timing-configuration) under `experiment`. | Use 30 seconds for inactivity and 10 seconds for the result in simulation. Hardware timing still requires Stage 5 review. |
| Q7. What display and indicator code belongs in Stage 4? | Agree on the requests now or defer their interfaces to the hardware and display stages. | Round 18 chose to test controller requests with mocks. | The controller must be testable without an installed screen or lights. |
| Q8. What if an occupied slot reports a different UID? | Release an unrecognized tile immediately or check slot eligibility first. | Ignore all detections for an occupied slot, including unknown UIDs. Round 18 agreed on the eligibility check. | An ignored event must never release an accepted tile or renew the deadline. |

### Round 18 — Event loop and controller inputs

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. Who drives the live event loop? | Dispatch on another thread, rely on callbacks alone, add periodic checks to the communicator or let `Main` drive the loop. | Choose option D. Keep the background serial reader. `Main` will process queued events and check timers on the main thread. | The controller handles inputs in order and can check deadlines even when the Arduino is silent. The owner subsequently moved this loop from Stage 8 to Stage 4. |
| Q2. What starts the controller? | Register callbacks during construction or explicitly start the exhibit. | `start()` registers callbacks and initiates the startup reset. `update()` checks for expiration. | Stage 4 tests can exercise both operations with a controlled clock. |
| Q3. When is gameplay too late? | Prioritize expiration or accept the next input first. | Compare the processing time with the active deadline before each gameplay input. At or beyond the deadline, reset and ignore the input. | This keeps the cutoff consistent even when several events are waiting. [Receipt timestamps](#future-option--timestamp-serial-events) remain a future alternative. |
| Q4. What should Stage 4 test for lights and graphics? | Wait for the devices or verify the requests independently. | Implement the controller's calls and verify them using mocks. | Stage 6 supplies the actual indicator commands and Stage 7 supplies graphics. |
| Q5. How can the controller check a slot before looking up a tag? | Expose slot records, duplicate the state or ask the session. | Add `ExperimentSession.can_test_slot(slot_index) -> bool`. Reuse it in `test_tile()`. | Unknown tags have no `Item` to pass to `test_tile()`. Checking eligibility first protects occupied slots without exposing their contents. |

### Round 19 — Controller dependencies and outputs

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1 and Q4. How should we represent unfinished outputs? | Use mocks, placeholder implementations or protocols. | Use mocks with `spec_set` in tests. Add two typed indicator stubs to `ArduinoCommunicator` for IDE support. No display stub or protocol is needed. | The controller can refer to known Arduino methods. Actual indicator commands belong to Stage 6. |
| Q2. Who supplies the dependencies? | Construct dependencies inside the controller or pass them in. | The constructor receives the communicator, display, loaded content and experiment settings, with optional clock and chooser functions. | Tests can provide controlled time and selection. The controller has no file or device setup responsibilities. |
| Q3. What does the display receive? | Give it access to the session or pass the relevant content directly. | Use `show_instructions(definition)`, `show_choices(definition)` and `show_result(definition, selected_rule, correct)`. | The definition already contains the example images, authored choices and correct rule. |
| Q4. What does the Arduino receive? | Send light colors or the test result. | Use `set_slot_indicator(slot_index, fits)` and `clear_slot_indicators()`. | The controller passes the boolean result. The hardware implementation will map it to a color. |
| Q5. What if the Arduino reports all clear outside reset? | Start another play or ignore the event. | Log a warning and ignore it. | A delayed or duplicate event must preserve the current session and deadline. |
| Q6. Should callers be able to retrieve the active session? | Expose a property or keep it private. | Keep `_session` private. | Test observable behavior through callbacks, display requests, indicator calls and release commands. |

### Round 20 — Timing and development display

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. How will we configure the two timers? | Hard-code durations or load them at startup. | Use [ExperimentConfig](IMPLEMENTATION_PLAN.md#stage-4-timing-configuration) with required, finite, positive durations in seconds. Start with 30 seconds for inactivity and 10 seconds for the result. | The owner can tune the durations in YAML. These initial values are for simulation until Stage 5 addresses the firmware cutoff. |
| Q3. How will the application present screens before Stage 7? | Use mocks in tests only or also provide a development display for the running application. | Use a temporary `LoggingDisplay` for the Stage 4 application and keep mocks in controller tests. | Moving the main loop into Stage 4 gives the application a reason to handle all three screen requests before graphics exist. This updates the earlier scope in Round 19. |

### Round 21 — Logging and the main loop

| Question | Alternatives considered | Decision | Rationale and implications |
| --- | --- | --- | --- |
| Q1. When should logging be configured? | Configure on import, inject a logger or configure a shared logger at startup. | Create `LOGGER` in `utils/logging.py`. Call `setup_logger()` once from the entry point in `main.py`. All modules that log import the shared object. | Importing a module for tests leaves the logging configuration and log file untouched. |
| Q2. How will the main thread dispatch events? | Keep `read_loop()` as a wrapper or replace it and `_process_events()`. | Replace both with `start_reader()`, `process_next_event()` and `stop_reader()`. [Main.run()](IMPLEMENTATION_PLAN.md#stage-4-main-loop) requests a 10 ms queue wait and checks timers after each event or idle wait. | Only the reader runs in the background. Timer checks continue during silence and sustained input. |
| Q3. Where does the temporary display live? | Keep it with startup code or in a separate module. | Put `LoggingDisplay` in `conf_bias_engine/logging_display.py`. | The controller can use the same three screen requests when graphics arrive. |
| Q4. When should serial failure handling change? | Change it with the loop or defer it to the communication stage. | Preserve current read and write failure behavior in Stage 4. Review propagation, reporting and recovery in Stage 5. | The event loop refactor can be tested independently of the failure policy. |

### Round 22 — Arduino communication and hardware protection

| Question | Decision and implications |
| --- | --- |
| Q1. Which error format? | Keep `ERROR <error_type> <details>`. [serial_protocol.json](serial_protocol.json) documents the existing messages. Neither device loads it at runtime. |
| Q2. Validate every incoming event? | Defer additional event validation, including communicator index checks. Preserve existing checks. |
| Q3. What timing values should Stage 5 use? | The owner selected 120 seconds of inactivity, 60 seconds for the result and a 15-minute firmware limit. These are design targets. The permissible hold duration and duty cycle of the installed hardware remain unverified. |
| Q4. How should the Arduino report hold expiry? | Initiate a full release and report `ERROR HOLD_TIMEOUT <slot_index> <uid>`. Python clears indicators, cancels visitor timers and waits for `ALL_SLOTS_CLEAR` without issuing another release. |
| Q5. What happens on `TAG_LOST`? | The owner proposed keeping the accepted test and indication while preventing the magnet from reactivating until reset. Round 24 confirmed this behavior. |
| Q6. What if release of a single unknown tile is blocked? | Keep playing with the other slots. The communicator already logs each `RELEASE_BLOCKED`. Only a full release requires `ALL_SLOTS_CLEAR`. |
| Q7. What if the final confirmation never arrives? | Only the Arduino's confirmation can finish reset. Round 23 added a diagnostic for a long wait. |
| Q8–9. What if communication fails? | Treat rejected commands as critical communication failures. Round 23 chose a controlled exit with an error. |
| Q10. Should Arduino detect an unresponsive Pi? | Initially proposed a heartbeat. Round 23 deferred the feature and the related startup behavior. |

### Round 23 — Release diagnostics and communication failures

| Question | Decision and implications |
| --- | --- |
| Q1. What would change after tag loss? | Both release commands already call `TileSlot::releaseTile()`. Today a lost tag leaves the slot `EMPTY`. Round 24 approved the new `LOST` phase. |
| Q2. How should Python report a missing all-clear? | Add `experiment.release_timeout_seconds` with an initial value of 5. Reuse the controller deadline, log one error on expiry and keep waiting for a valid `ALL_SLOTS_CLEAR`. No automatic retry. |
| Q3. How should Python handle a critical communication failure? | Use `ArduinoCommunicationError` to report failures to the main thread. Log once, clean up and return a nonzero exit status. Automatic reconnection is outside Stage 5. |
| Q4–7. When should we design heartbeat and startup restrictions? | Defer the heartbeat. Revisit startup and recovery restrictions only if the feature is adopted later. The existing startup full release remains in place. |

### Round 24 — Lost slots and serial writes

| Question | Decision and implications |
| --- | --- |
| Q1. How does a lost slot recover? | After tag loss during a hold, switch off the magnet, report `TAG_LOST` once and enter `LOST`. Ignore further detections there. Both `RELEASE_ALL` and a targeted `RELEASE_TILE` move the slot into the existing `RELEASING` phase. This also handles a delayed rejection of an unknown UID. |
| Q2. How long may a serial write wait? | Add `arduino.serial_write_timeout_seconds` with an initial value of 1. Pass it as `write_timeout` when opening the port. Handle a write timeout as a communication failure. |
| Q3–4. How should the reader report a failure? | Keep Python exceptions out of the incoming data queue. Round 25 settled the replacement for the stop marker. |
| Should Python check the byte count after writing? | Round 25 confirmed this check. A partial write can omit the newline, leaving the Arduino waiting for the rest of the line. |

### Round 25 — Reader state and incomplete writes

| Question | Decision and implications |
| --- | --- |
| Q1. What belongs in the event queue? | Only complete serial lines. Replace the `None` marker with a separate event. Store the read exception in `_read_error` before signaling completion. Keep `_stop_requested` for the main thread to request shutdown. |
| Q2. Which takes priority after a read failure? | Once the main thread observes a failure, skip pending gameplay events and raise `ArduinoCommunicationError`. |
| Q3. How do we detect an incomplete write? | Compare the count returned by `write()` with the number of encoded bytes including the line ending. Treat a short write as a communication failure. |

### Round 26 — Reader shutdown and event dispatch

| Question | Decision and implications |
| --- | --- |
| Q1. When should `process_next_event()` check the reader? | Name the event `_reader_stopped`. Check it once after the queue wait, whether a line arrived or the wait timed out, before dispatching anything. If the reader stopped, raise the recorded failure or return `False` for a clean stop. Otherwise dispatch any available line and return `True`. |
| Q2. Could a write still succeed after a read failure? | Yes, until the reader closes the shared port. Even if the write succeeds, the reader can no longer receive a response such as `ALL_SLOTS_CLEAR`. Round 27 settled how to handle this case. |

### Round 27 — Sending commands after a read failure

| Question | Decision and implications |
| --- | --- |
| Q1. Should a recorded read failure prevent a write? | Yes. Call `_raise_if_read_failed()` at the start of `_send_command()`. Add a short comment explaining that the reader can no longer receive replies and that a write to the closed port could obscure the original error. Keep independent write checks because a failure can occur after this check. |

### Round 28 — Emergency release

| Question | Decision and implications |
| --- | --- |
| Who initiates emergency release? | The Arduino calls the same `releaseAllTiles()` function used by `RELEASE_ALL` and then reports `ERROR HOLD_TIMEOUT <slot_index> <uid>`. A failed Pi or serial connection must not prevent the magnets from switching off. |
| What does the Pi do? | The communicator logs the cause and calls the controller's `_on_hold_timeout()`. It calls `_begin_reset(release_already_started=True)` so Python resets the exhibit without sending another command. Both reset paths wait for `ALL_SLOTS_CLEAR`. |

### Round 29 — Four answer buttons and Nano wiring

| Question | Decision and implications |
| --- | --- |
| Which rules can visitors select? | Each experiment has four options in button order. The Animals experiment keeps Birds, Animals, Living things and Things that fly. `things_in_nature` remains in the shared catalog for other experiments. |
| Which pins changed? | A0–A3 select answers 0–3. A4 is unused and A5 still restarts the game. All three RFID readers share D3 for reset. D4 is reserved for the addressable LED data line. |
| What remains for Stage 6? | Choose the LED model and how the LEDs map to the three slots. Implement the indicator commands and light control. |

## 4. Software architecture

| Component | Agreed responsibility |
| --- | --- |
| Python on the Pi | Select and run an experiment, identify tiles, evaluate membership and answers, update the display, request light changes and manage restarts. |
| Arduino | Read RFID tags, debounce buttons, hold and release tiles, drive slot indicators as commanded, enforce the hardware timeout and report faults. |
| [ArduinoCommunicator](conf_bias_engine/arduino.py) | Carry events and commands between Python and the Arduino. Section 7 identifies missing capabilities. |

The [session](conf_bias_engine/experiment_session.py) owns the logic of one play. It has no serial connection or display dependency. The [controller](conf_bias_engine/experiment_controller.py) resolves each eligible UID through `items_by_uid` and passes recognized items to the session.

**Main loop.** [Main](conf_bias_engine/main.py) runs callback dispatch and timer checks on the main thread. A background reader queues complete serial lines. Stage 8 will integrate the finished graphics and hardware interfaces.

**Error handling.** In `main()`, the inner `try` handles `ContentLoadError` and treats `KeyError` and `ValueError` as configuration errors only while constructing `Main`. This keeps errors raised by `application.run()` from being misreported as configuration failures. The outer `try` handles `ArduinoCommunicationError` during both startup and operation.

**Arduino timeouts.** [config.yaml](config.yaml) requires three settings under `arduino`. The reader waits up to 0.25 seconds per read (`serial_read_timeout_seconds`). A write has a one-second limit (`serial_write_timeout_seconds`). The main thread waits up to 0.01 seconds on an empty queue (`event_queue_timeout_seconds`) so it can check deadlines during serial silence.

**Development display.** `Main` passes a temporary [LoggingDisplay](conf_bias_engine/logging_display.py) to the controller. It logs the example names, choices in button order, selected answer and correct rule.

### Display layout — planned `config.yaml` section

The operating system sets the display resolution and orientation. The application uses the full screen. All values below are illustrative pixels. Measure the installed openings and button positions before setting the final values.

```yaml
display:
  example_windows:
    - {x: 100, y: 200, width: 210, height: 390}
    - {x: 350, y: 200, width: 210, height: 390}
    - {x: 600, y: 200, width: 210, height: 390}
  main_window: {x: 100, y: 600, width: 710, height: 500}
  answer_row_centers: [100, 180, 260, 340]
```

Following the pattern in [config.py](conf_bias_engine/utils/config.py), `get_display_config()` will return a `DisplayConfig` data class. Each `ScreenArea` has four integer fields. Its top-left corner is (`x`, `y`) measured from the screen's top-left corner, with `width` and `height` in pixels.

| `DisplayConfig` field | Type | Interpretation |
| --- | --- | --- |
| `example_windows` | `list[ScreenArea]` | Three areas from left to right. Draw `examples[i]` in `example_windows[i]`. |
| `main_window` | `ScreenArea` | The lower area shared by instructions, choices and results. |
| `answer_row_centers` | `list[int]` | Four offsets measured down from the top of `main_window`. Center `options[i]` at screen coordinate `main_window.y + answer_row_centers[i]`. |

In the Animals example, the second row displays Animals at screen y = 600 + 180 = 780. In `CHOOSING`, `BUTTON_PRESSED 1` selects `options[1]` regardless of that coordinate. Only the display needs the layout settings.

## 5. Domain model and content files

**Stage 2 terminology.** A stable `name` such as `elephant` identifies a catalog entry. Two tiles can share that name while having distinct RFID UIDs. `Item.name` replaces the Stage 1 string key `Item.id`. The trilingual item label removed in Round 8 remains part of the artwork. Each rule's translated wording moves from `Rule.name` to `Rule.text`.

### Object relationships

```mermaid
classDiagram
    class LocalizedText {
        he
        ar
        en
    }

    class Item {
        name
        image
        rfid_uids
    }

    class Rule {
        name
        text
        members
        accepts(item) bool
    }

    class ExperimentDefinition {
        name
        examples
        correct_rule
        options
        is_correct_answer(rule) bool
    }

    class ExperimentContent {
        items_by_name
        rules_by_name
        experiments
        items_by_uid
    }

    class ExperimentSession {
        definition
        _slots
        _test_count
        _selected_rule
        phase
        can_test_slot(slot_index) bool
        test_tile(slot_index, uid, item)
        select_answer(button_index)
    }

    class TileTest {
        item
        uid
        fits
    }

    ExperimentContent --> "*" Item : by name or UID
    ExperimentContent --> "*" Rule : by name
    ExperimentContent --> "1..*" ExperimentDefinition : experiments
    Rule --> "1" LocalizedText : text
    Rule "*" ..> "*" Item : member names
    ExperimentDefinition --> "3" Item : examples
    ExperimentDefinition --> "4" Rule : options
    ExperimentDefinition --> "1" Rule : correct rule
    ExperimentSession --> "1" ExperimentDefinition
    ExperimentSession --> "0..3" TileTest : occupied slots
    ExperimentSession --> "0..1" Rule : selected rule
    TileTest --> "1" Item
```

The solid arrows show object references. The correct rule is the same object as one of the four options. The dashed arrow represents membership by item name. An item can belong to several rules. The five content classes are frozen. The session holds the changing state of one play and belongs to Stage 3.

| Term | Meaning |
| --- | --- |
| `LocalizedText` | Hebrew (`he`), Arabic (`ar`) and English (`en`) strings for a rule's `text`. |
| `Item` | A stable name, a relative artwork path and a tuple of RFID UID strings. Each physical copy has its own UID. A digital-only item has an empty tuple. |
| `Rule` | A stable name, translated text and a frozen set of member item names. Membership can include digital examples and physical items. |
| `ExperimentDefinition` | A named experiment with three examples, four ordered choices and one designated correct rule. |
| `ExperimentContent` | All loaded definitions, items and rules. Both UID and name lookups return references to the same catalog items. |
| `ExperimentSession` | One play of a definition. It manages three private slots and computes its phase from the accepted test count and selected rule. |
| `SessionPhase` | The four phases of a play, `READY`, `TESTING`, `CHOOSING` and `RESULT`. |
| `TileTest` | A frozen record of the shared item, exact UID and boolean `fits` result for one occupied slot. |

### Files and folders

[config.yaml](config.yaml) defines the content directory in the `experiment` section.

```yaml
experiment:
  content_dir: "content"
  inactivity_timeout_seconds: 120
  end_of_experiment_timeout_seconds: 60
  release_timeout_seconds: 5
```

`get_experiment_config()` resolves relative paths from the directory containing `config.yaml`, regardless of where Python starts. It preserves absolute paths. `Main` passes `experiment_config.content_dir` to the content loader. All catalog filenames and image paths are relative to that content directory.

Stage 2 supplies the [item catalog](content/items.yaml), [rule catalog](content/rules.yaml) and [Animals experiment](content/experiments/birds_and_animals.yaml). The tree shows the default location. The second experiment and image files illustrate future additions.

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

The three content examples below form one small, consistent Animals experiment. Their UIDs, image filenames and translations are illustrative.

Use square brackets for all lists in the content files. Put each entry on its own line with a trailing comma, including the last entry. Write empty lists as `[]`.

### Item catalog — `content/items.yaml`

Each top-level key supplies `Item.name`. The `image` path points to artwork that includes all three visible labels. Python does not overlay a second label. Quote every UID in `rfid_uids` to keep leading zeros and preserve it as text. Each UID belongs to one item.

```yaml
eagle:
  image: images/eagle.png
  rfid_uids: []

owl:
  image: images/owl.png
  rfid_uids: []

dove:
  image: images/dove.png
  rfid_uids: []

parrot:
  image: images/parrot.png
  rfid_uids: [
    "00123456",
  ]

elephant:
  image: images/elephant.png
  rfid_uids: [
    "04A10B7F",
    "04B20C8E",
  ]

tree:
  image: images/tree.png
  rfid_uids: [
    "04C30D9F",
  ]
```

The three starting examples are digital-only. The elephant has two physical copies. To replace the tag on either copy, change just its UID here.

### Rule catalog — `content/rules.yaml`

Each top-level key supplies `Rule.name`. Every rule has localized `text` and a `members` key. List item names under `members`. For a display-only rule with no members, use `members: []` as in `things_in_nature`.

```yaml
birds:
  text: {he: "ציפורים", ar: "الطيور", en: "Birds"}
  members: [
    eagle,
    owl,
    dove,
    parrot,
  ]

animals:
  text: {he: "בעלי חיים", ar: "الحيوانات", en: "Animals"}
  members: [
    eagle,
    owl,
    dove,
    parrot,
    elephant,
  ]

living_things:
  text: {he: "יצורים חיים", ar: "الكائنات الحية", en: "Living things"}
  members: [
    eagle,
    owl,
    dove,
    parrot,
    elephant,
    tree,
  ]

flying_things:
  text: {he: "דברים שעפים", ar: "أشياء تطير", en: "Things that fly"}
  members: [
    eagle,
    owl,
    dove,
    parrot,
  ]

things_in_nature:
  text: {he: "דברים בטבע", ar: "أشياء في الطبيعة", en: "Things in nature"}
  members: []
```

**Loading membership in Stage 2.** Every rule must supply a list. The loader converts `members: []` to `frozenset()` and checks each name in a populated list against the item catalog before freezing the set. A missing key, a blank value, `null` or any other non-list value raises `ContentLoadError`.

### Experiment definition — `content/experiments/birds_and_animals.yaml`

Each file defines one experiment. Its `name` identifies the definition. The three `examples` list item names from left to right. The four `options` list rule names from the top button to the bottom button. The `correct_rule` name appears exactly once in `options`.

```yaml
name: birds_and_animals

examples: [
  eagle,
  owl,
  dove,
]

correct_rule: animals

options: [
  birds,
  animals,
  living_things,
  flying_things,
]
```

In this example the second button (index 1) selects `animals`. The YAML file refers to catalog entries by name. Once loaded, `definition.correct_rule`, `definition.options[1]` and `content.rules_by_name["animals"]` refer to the same `Rule` object. The definition holds no mutable session data.

### From a tag to a result

At application startup, load all definitions and build a UID-to-item lookup from the shared catalog. If loading fails, log the cause and stop startup. During play, find the item for the detected UID and call `definition.correct_rule.accepts(item)`. A new session reuses the loaded content. Changes to YAML files take effect on the next application start.

| Example event | Lookup | Test against Animals | Effect |
| --- | --- | --- | --- |
| Either copy of an elephant is detected | `elephant` | Member | Green, count the test |
| A tree is detected | `tree` | Nonmember | Red, count the test |
| An unregistered tag is detected in an eligible empty slot | Unknown | Skip | Release this slot, warn and keep the count |
| Any tag is reported for an occupied slot | Unneeded | Skip | Keep the accepted test, light and deadline unchanged. Send no release command. |

An accepted button press selects `definition.options[button_index]`. Passing that rule to `definition.is_correct_answer(rule)` yields a boolean. Only the two stable rule names determine the result. Two rules can accept the same tested items and still be different answers.

## 6. Experiment lifecycle

### State diagram

The first accepted tile is also the first test. A green or red result counts equally. The emergency transitions refer to `HOLD_TIMEOUT`. A `TAG_LOST` warning preserves the accepted test, slot indication, experiment phase and current deadline. The affected magnet stays off until the slot completes release.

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

The session returns `RESULT` once it has a selected rule. Until then, zero occupied slots mean `READY`, one or two mean `TESTING` and three mean `CHOOSING`. During `RESETTING` the controller stops forwarding gameplay input and waits for `ALL_SLOTS_CLEAR`.

| State | Accepted tests | Display and input | Timer |
| --- | --- | --- | --- |
| `READY` | 0 | Show examples and instructions. Accept the first valid tile or a restart. | None. Wait indefinitely. |
| `TESTING` | 1 or 2 | Keep the examples and instructions visible. Accept a tile in an unused slot or a restart. | Start `inactivity_timeout_seconds` on the first accepted tile. Renew it on the second. |
| `CHOOSING` | 3 | Show four choices. Accept the first answer button press or a restart. | Renew `inactivity_timeout_seconds` on the third accepted tile so the visitor has time to choose. |
| `RESULT` | 3 | Reveal the answer. Keep the tiles and lights in place. Accept a restart. | Cancel inactivity timing. Start `end_of_experiment_timeout_seconds` when the result appears. |
| `RESETTING` | No session at startup, otherwise 0–3 tests | Stop accepting tests, answers and further restart requests. Process hardware events and wait for `ALL_SLOTS_CLEAR`. | Neither visitor timer runs. |

The controller maintains a single `_deadline` using a monotonic clock. The two visitor intervals and the release diagnostic interval live under `experiment` in `config.yaml`. The independent maximum magnet hold time stays in firmware.

**Deadline precedence.** Check for expiry in `update()` and before handling every tile detection or answer press. If a deadline is active and `now >= _deadline`, enter `RESETTING` and ignore that gameplay event. A button message received at 29.99 seconds and processed at 30.01 seconds misses a 30-second deadline under this rule.

**Stage 5 release diagnostic.** While waiting for a full release, reuse `_deadline` for `experiment.release_timeout_seconds`. After five seconds, log an error once, clear the deadline and stay in `RESETTING`. Accept a late `ALL_SLOTS_CLEAR` normally. Clear the deadline on timely confirmation too. A single-slot release does not start this timer.

### One accepted test per slot

Only an empty slot in `READY` or `TESTING` can accept a test. The controller calls `can_test_slot()` before UID lookup. The session calls it again in `test_tile()` to enforce the same rule. The session stores the frozen record, increments `_test_count` and returns that same record. A further detection in that slot returns `None` and leaves the record and count unchanged. The controller renews the timer only on acceptance. A recognized UID in another empty slot counts even if the same UID already appears in a filled slot.

For example, accepting a tile in slot 2, reading it again and accepting another in slot 0 leaves two recorded tests. Slot 1 is the only remaining test position. An unknown tag is released without consuming a position or starting a timer.

### Reset sequence

1. Enter `RESETTING`, cancel visitor timers and stop accepting gameplay input. The sequence works even at startup, when there is no outgoing session.
2. Clear the slot indicators. On startup or ordinary restart, send `RELEASE_ALL`. On emergency timeout, log the error and monitor the full release already initiated by the Arduino.
3. Wait for `ALL_SLOTS_CLEAR`. The communicator logs each `TILE_RELEASED` with its slot and UID. The controller neither counts these events nor matches them against session records. Missing, repeated or out-of-order individual reports have no effect on reset.
4. On `ALL_SLOTS_CLEAR`, discard any old session. Draw a definition from the loaded pool, create a fresh session, refresh the examples and instructions, and enter `READY` with no timer.

| Firmware state at the start of release | Expected messages in order |
| --- | --- |
| All three slots already empty | One `ALL_SLOTS_CLEAR` without a per-tile wait |
| One or two tiles held, remaining slots empty | A `TILE_RELEASED` for each held tile, then `ALL_SLOTS_CLEAR` |
| All three tiles held | Three `TILE_RELEASED` events, then `ALL_SLOTS_CLEAR` |
| A release is blocked | `ERROR RELEASE_BLOCKED` while the tag remains readable. The final event waits for completion. |

## 7. Hardware and software interfaces

### What exists today

- The [firmware](arduino_controller/arduino_controller.h) reports `BUTTON_PRESSED` with indices 0–3 for A0–A3. A4 is unused. Pressing the separate restart button on A5 emits `RESET`.
- The three readers share D3 for RFID reset. D4 is reserved for addressable LED data. The [indicator methods](conf_bias_engine/arduino.py) send no commands until Stage 6.
- Slots are numbered 0–2. Python can send `RELEASE_ALL` or `RELEASE_TILE` for a single slot.
- The [serial sender](arduino_controller/serial_handler.cpp) represents a UID as uppercase hexadecimal text, preserving leading zeros. The [protocol file](serial_protocol.json) specifies 4, 7 or 10 bytes per UID.
- The communicator exposes callbacks for `RESET`, `TILE_DETECTED`, `BUTTON_PRESSED`, `TILE_RELEASED`, `ALL_SLOTS_CLEAR` and `ERROR HOLD_TIMEOUT`. Each call to `process_next_event()` dispatches at most one event in arrival order on the calling thread.
- **Full release.** Python's `release_all_tiles()` sends `RELEASE_ALL` and returns immediately after writing the command. The communicator logs individual `(slot_index, uid)` reports even without a registered release callback. The controller uses `set_on_all_slots_clear_callback(callback)` for the final zero-argument notification. The Arduino sends that notification once per completed full release, even for an empty board. A standalone `RELEASE_TILE` does not trigger it.
- The firmware and [serial tests](conf_bias_engine/tests/test_serial_events.py) use `ERROR` followed by an error type. The protocol documentation lists the remaining fields for each type. Slot errors carry a slot index and UID. Command errors carry a quoted command or the captured prefix of an oversized command.

### Fault handling

- **Emergency release.** Each magnet has an independent [15-minute limit](arduino_controller/tile_slot.cpp). When any hold expires, the Arduino switches off all the magnets and reports `HOLD_TIMEOUT` with the triggering slot and UID. The controller enters `RESETTING` and waits for the all-clear.
- **Lost tag.** After two seconds without the expected UID during a hold, the Arduino switches off that magnet, reports `TAG_LOST` once and enters `LOST`. The slot ignores all tags until a targeted or full release starts the quiet period.
- **Blocked release.** The communicator logs each `RELEASE_BLOCKED`. Other slots remain playable during a single-slot release. A blocked full release keeps the controller in `RESETTING`.
- **Communication failure.** The reader stores read errors separately from incoming lines. A known failure takes priority over queued gameplay and subsequent writes. Serial open, read and write failures, including timeouts on writes, incomplete writes and command rejections, raise `ArduinoCommunicationError`. The application cleans up, logs the cause once and exits with status 1.

### What the all-clear event confirms

The [slot state machine](arduino_controller/tile_slot.cpp) moves pending, held and lost tiles into `RELEASING` on a release request. It keeps the original UID under observation. Once that UID has gone unread for 1.5 seconds, the slot enters `EMPTY` and reports its release. The final event confirms that all three state machines have reached `EMPTY`. A different tag could still be present, or a reader could have missed a tag. This signal cannot prove that the physical recesses are vacant.

### Preventing new activations during a full release

The [sketch](arduino_controller/arduino_controller.ino) includes [arduino_controller.h](arduino_controller/arduino_controller.h). The controller functions share the `tileSlots` array and the `releaseAllTileInProgress` flag across calls to `loop()`.

1. Start with `releaseAllTileInProgress` set to `false`. Both an accepted `RELEASE_ALL` command and a hold timeout call `releaseAllTiles(now)`, which sets the flag and begins releasing the slots.
2. On each subsequent pass, `handleTileDetection()` services the timers and passes the flag's current value to `pollIfDue()`. During full release, process reads only for slots still in `RELEASING`. Check the phase after the last timer check because it can change during an RFID read. Always finish reader cleanup.
3. After servicing the slots, `handleTileDetection()` checks whether a full release is in progress and all three slots are `EMPTY`. If so, send `ALL_SLOTS_CLEAR` once and set `releaseAllTileInProgress` to `false`.

This prevents an empty slot from entering `WAITING` and activating its magnet during the release. A new tile held in place through reset can become the first test of the next round once normal detection resumes.

## 8. Verification plan

The [session tests](conf_bias_engine/tests/test_experiment_session.py) exercise complete plays in memory. The [controller tests](conf_bias_engine/tests/test_experiment_controller.py) use a controlled clock. The [main loop tests](conf_bias_engine/tests/test_main.py) and [communicator tests](conf_bias_engine/tests/test_arduino.py) exercise startup, dispatch and shutdown. The [host simulation](conf_bias_engine/tests/serial_events/release_all.cpp) exercises the sketch and real slot logic with simulated readers, pins and timing. The scenarios below also cover checks on installed hardware.

| Scenario | Expected observation |
| --- | --- |
| Start Python with all slots empty, then repeat with a tile still held. | Both runs start in `RESETTING` and send `RELEASE_ALL`. The empty board sends one final confirmation. The occupied board reports the tile release first. |
| Restart while a reader is confirming a tag that Python has never seen. | The pending tag is released. Python waits for the final confirmation even if it has no recorded tests. |
| Keep the original tag readable during reset. | The Arduino reports the blockage. No final confirmation is sent until release finishes. |
| Present a new tile in an empty slot while another slot is releasing. | The new magnet stays off until the Arduino sends `ALL_SLOTS_CLEAR`. Normal detection then resumes. |
| Reset after a full round. Deliver `ALL_SLOTS_CLEAR` with no preceding `TILE_RELEASED` reports. | The controller starts a fresh session without a missing-release warning. |
| Deliver a duplicate `ALL_SLOTS_CLEAR` during active play. | Log a warning. Keep the same session, display and deadline. Do not draw another definition. |
| Release one unknown tile using `RELEASE_TILE` during play. | Other slots remain playable even if the release is blocked. Its release does not emit a full-board confirmation or start a new round. |
| Wait in `READY` past both configured visitor timeouts. Press an answer button, then restart. | Only restart refreshes the session. The new session also waits indefinitely. |
| Accept a first tile, then repeat its detection and press an answer button. | One test is stored. Only the first detection starts the timer. Ignored input leaves the deadline unchanged. |
| Accept a second and third tile near the inactivity deadline. | Each acceptance renews the deadline. The visitor receives the full inactivity interval to choose. |
| Let the inactivity timer expire in `TESTING` or `CHOOSING`. | Enter `RESETTING` and release the tiles. No answer is recorded. |
| Process an answer just before the inactivity deadline. | The old deadline cannot dismiss the result. The separate result timer or a restart ends the round. |
| Process a tile or answer exactly at the deadline or just after it, before the next periodic check. | Expiration wins. Reset once and ignore the input. It cannot renew the timer or produce a score. |
| After three tests, report releases for slots 2, 0, 0 and then 1. Withhold `ALL_SLOTS_CLEAR`. | The communicator logs the releases. Even with reports for every slot, the controller remains in `RESETTING` until `ALL_SLOTS_CLEAR` arrives. |
| Place parrot, elephant and tree in different slot orders in the Animals example. | Green, green and red follow the respective tiles. All three count. Choices appear only after the third accepted test. |
| Present an unknown UID, then a known nonmember. | The unknown tag is released and logged without consuming a test. The nonmember counts and lights red. |
| Report an unknown UID for a slot that already holds an accepted tile. | The controller issues no `RELEASE_TILE`, leaves the indicator unchanged and preserves the inactivity deadline. |
| Place both elephant copies in separate slots. | Both count. The slots refer to the same item and keep different UIDs. |
| Simulate the same elephant UID in slots 0 and 1, then report a different UID in slot 0. | Both initial detections count. Slot 0 retains its original record and the test count stays at two. |
| Pass slot indices −1 and 3 or button indices −1 and 4 when valid input would be accepted. | The session ignores the invalid indices and leaves the round unchanged. |
| Load a display-only rule with `members: []`, then try a blank value, `null` and an omitted key. | The empty list produces `frozenset()`. The rule accepts no items and can appear in the ordered choices. Each invalid case produces one logged error and raises `ContentLoadError`. |
| Test three birds, then choose Birds in the Animals experiment. | Only Animals scores as correct, even when every tested tile matched. |
| Automated test. Supply three distinct examples and check all three draw positions. | Window 0 shows the first example, window 1 the second and window 2 the third. Reordering the examples changes the artwork accordingly. |
| Automated test. Use uneven row spacing and a nonzero main window origin. Exercise indices 0–3 in separate sessions, varying the position of the correct rule. | Each row appears at its configured center. Each button selects the rule displayed beside it and scores correctly. |
| Press another answer button after scoring. | The first result stays unchanged. |
| Restart with only one experiment available. | The old tiles are released. The same definition starts a new session without any previous tests or answer. |
| Reach the emergency hold limit without a command from the Pi. | All magnets switch off before the Arduino reports `HOLD_TIMEOUT`. A connected Pi logs the cause, clears indicators and waits for `ALL_SLOTS_CLEAR` without sending another release. |
| Lose a held tag and present it again or try a replacement. | The slot stays off, the accepted test remains and the other slots can still be used. Either release command starts the quiet period. |
| Delay the all-clear past the configured five seconds. | Python logs one error and continues waiting. A late confirmation starts a fresh play. |
| Disconnect during a callback with events waiting in the queue. | Python skips queued events, reports the read failure once and exits with status 1. |
| Inspect the installed display with the Animals example. | Eagle, owl and dove appear from left to right. Each illustration and its names fit the opening. The four trilingual rows line up with buttons 0–3 from top to bottom. |
| Adjust one row's vertical center after fabrication. | Only that row moves. Its rule and button assignment stay the same. |

### Installation check for button order and alignment

Perform this check at setup and after hardware changes. It is separate from the automated tests.

1. With Python connected to the Arduino and `DEBUG` logging enabled, press and release each answer button individually from top to bottom.
2. Check the [communicator](conf_bias_engine/arduino.py) log for `Arduino selection button N pressed` with indices 0, 1, 2 and 3 in order on A0 through A3. Press the restart button on A5 and check for `Arduino reset button pressed`.
3. Correct any wiring mismatch and repeat the check. Once the order is correct, run a known experiment through to `CHOOSING`.
4. Check each row against its physical button. Adjust `answer_row_centers` as needed and recheck the alignment.

## 9. Open questions and future work

### Remaining design branches

- **Lifecycle** — revisit heartbeat and related startup restrictions in a later stage if needed.
- **Display** — main window details from Round 8 are deferred. Trilingual text rendering, the graphics library and integration with the event loop remain open.
- **Hardware I/O** — implement the slot indicator stubs in Stage 6. Verify the permissible magnet hold time and duty cycle on the installed assembly. Further event validation and a heartbeat remain deferred.
- **Application structure** — Stage 4 covers the main event loop and simulation. Final graphics integration and deployment remain for later stages.

### Future option — Timestamp serial events

If queue delays cause visitors to lose timely answers, consider having the serial reader attach a monotonic timestamp to each complete incoming message. This measures receipt by Python, which can be later than the physical button press. Preserve queue order and process pending events received before the deadline before expiring the session. Keep equality on the expiration side unless that policy is separately revised.

For example, with a 30-second deadline the timestamp policy would accept an eligible answer received at 29.99 seconds even if dispatched at 30.01 seconds. Tests would need to cover delayed dispatch, the precise boundary, events on both sides of the deadline and an idle queue. Stage 4 uses processing time.

### Deferred features

Revisit a dedicated display calibration mode in a later phase.

Test the first demo before deciding whether ordinary resets need a progress message. In a later phase, a blocked release should prompt the visitor to clear the affected slot. Continue automatically when it clears.

Consider a visible warning shortly before inactivity resets the exhibit. One idea is to let any of the four answer buttons extend the session. During `CHOOSING`, those same buttons select a rule, so the warning would need an explicit input policy. The current design gives answer buttons no extension behavior.

Consider a standalone script for checking new definitions separately from the exhibit application. After more experiments exist, consider avoiding immediate repetition when selecting the next one.

Revisit personalized explanations, analysis of testing strategies, experiment data collection and visitor statistics only in a later phase. The HTML prototype's treatment of non-birds as refuting tests is an example to review then. No such classification is needed in the current membership check.

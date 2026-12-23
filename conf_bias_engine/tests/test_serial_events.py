"""Check both directions of serial_protocol.json against the Arduino C++ code.

Run with pytest or unittest. The host needs g++, clang++, or the ziglang Python package.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SKETCH = ROOT / "arduino_controller"
FIXTURES = Path(__file__).with_name("serial_events")
PROTOCOL = json.loads((ROOT / "serial_protocol.json").read_text(encoding="utf-8"))
WIRE = PROTOCOL["wire_format"]
FIELDS = PROTOCOL["fields"]
EVENTS = PROTOCOL["events"]
ERRORS = EVENTS["error"]["error_types"]
RELEASE = PROTOCOL["commands"]["release"]
EOL = WIRE["line_ending"]


def wire_bytes(lines):
    return "".join(line + EOL for line in lines).encode(WIRE["encoding"])


class SerialEventsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Compile once, then start each exchange with an empty Arduino receive buffer.
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        cls.executable = Path(build.name) / "emit_events.exe"
        compiler = shutil.which("g++") or shutil.which("clang++")
        command = [compiler] if compiler else [sys.executable, "-m", "ziglang", "c++"]
        subprocess.run(
            [
                *command, "-std=c++11",
                "-I", FIXTURES,
                "-I", SKETCH,
                SKETCH / "serial_handler.cpp",
                FIXTURES / "emit_events.cpp",
                "-o", cls.executable,
            ],
            cwd=build.name,
            check=True,
            timeout=180,
        )

    def message(self, definition, **values):
        """Use the protocol's field order, including the subtype fields for ERROR."""
        names = definition["fields"]
        if "error_type" in values:
            names = names + ERRORS[values["error_type"]]["fields"]
        self.assertCountEqual(names, values.keys())
        tokens = [definition["wire_name"]]
        for name in names:
            value = values[name]
            if FIELDS[name].get("encoding") == "JSON string":
                value = json.dumps(value)
            tokens.append(str(value))
        return WIRE["separator"].join(tokens)

    def assert_exchange(self, *chunks, replies=(), releases=()):
        result = subprocess.run(
            [self.executable, *chunks], capture_output=True, check=True, timeout=5
        )
        self.assertEqual(result.stdout, wire_bytes(replies))
        # The test double records calls to releaseTile() on a separate channel.
        self.assertEqual(result.stderr.splitlines(), [str(i).encode("ascii") for i in releases])

    def test_protocol_coverage(self):
        # Adding a command, event, or error requires a matching C++ exercise below.
        self.assertEqual(set(PROTOCOL["commands"]), {"release"})
        self.assertEqual(set(EVENTS), {"tile_detected", "tile_released", "button_pressed", "reset", "error"})
        self.assertEqual(set(ERRORS), {
            "TAG_LOST", "RELEASE_BLOCKED", "UNKNOWN_COMMAND", "INVALID_ARGUMENT", "COMMAND_TOO_LONG"
        })
        self.assertEqual(WIRE["encoding"], "ASCII")
        self.assertEqual(FIELDS["uid"]["encoding"], "uppercase hexadecimal")
        self.assertCountEqual(FIELDS["uid"]["byte_lengths"], [4, 7, 10])
        for name in ("uid", "error_type", "command_line"):
            self.assertEqual(FIELDS[name]["type"], "string")
        for name in ("slot_index", "button_index"):
            self.assertEqual(FIELDS[name]["type"], "integer")
            self.assertEqual(FIELDS[name]["encoding"], "decimal")

    def test_sender_matches_protocol(self):
        tile = {"slot_index": 1, "uid": "04A10B7F"}
        examples = [
            self.message(EVENTS["tile_detected"], **tile),
            self.message(EVENTS["tile_released"], **tile),
            self.message(EVENTS["button_pressed"], button_index=2),
            self.message(EVENTS["reset"]),
            self.message(EVENTS["error"], error_type="TAG_LOST", **tile),
            self.message(EVENTS["error"], error_type="RELEASE_BLOCKED", **tile),
        ]
        self.assertEqual(examples, [
            EVENTS["tile_detected"]["example"],
            EVENTS["tile_released"]["example"],
            EVENTS["button_pressed"]["example"],
            EVENTS["reset"]["example"],
            ERRORS["TAG_LOST"]["example"],
            ERRORS["RELEASE_BLOCKED"]["example"],
        ])
        slots = FIELDS["slot_index"]
        buttons = FIELDS["button_index"]
        boundaries = [
            self.message(EVENTS["tile_detected"], slot_index=slots["minimum"], uid="00010F10A0FEFF"),
            self.message(EVENTS["tile_detected"], slot_index=slots["maximum"], uid="00010203040506070809"),
            self.message(EVENTS["button_pressed"], button_index=buttons["minimum"]),
            self.message(EVENTS["button_pressed"], button_index=buttons["maximum"]),
        ]
        self.assert_exchange(replies=examples + boundaries)

    def test_release_targets_each_declared_slot(self):
        self.assertEqual(self.message(RELEASE, slot_index=1), RELEASE["example"])
        slots = FIELDS["slot_index"]
        for index in range(slots["minimum"], slots["maximum"] + 1):
            with self.subTest(slot=index):
                self.assert_exchange(self.message(RELEASE, slot_index=index) + EOL, releases=[index])

    def test_command_error_examples(self):
        cases = [
            ("UNKNOWN_COMMAND", "EJECT 1"),
            ("INVALID_ARGUMENT", "RELEASE 5"),
            ("COMMAND_TOO_LONG", "X" * (WIRE["max_command_bytes"] + 1)),
        ]
        for code, command in cases:
            with self.subTest(error=code):
                reply = self.message(EVENTS["error"], error_type=code, command_line=command)
                self.assertEqual(reply, ERRORS[code]["example"])
                self.assert_exchange(command + EOL, replies=[reply])

    def test_invalid_arguments_never_release_a_slot(self):
        invalid = ["", " ", "  1", " -1", " +1", " 1x", " 1 ", " 1 2", ' "1"', " 4294967296"]
        invalid.append(" " + str(FIELDS["slot_index"]["maximum"] + 1))
        for suffix in invalid:
            command = RELEASE["wire_name"] + suffix
            with self.subTest(command=command):
                reply = self.message(EVENTS["error"], error_type="INVALID_ARGUMENT", command_line=command)
                self.assert_exchange(command + EOL, replies=[reply])

    def test_unknown_commands_echo_the_entire_quoted_line(self):
        for command in ("RELEASED 1", "release 1", 'EJECT  "a\\b"  ', "EJECT a\x01b"):
            with self.subTest(command=command):
                reply = self.message(EVENTS["error"], error_type="UNKNOWN_COMMAND", command_line=command)
                self.assert_exchange(command + EOL, replies=[reply])

    def test_partial_commands_wait_for_newline(self):
        command = RELEASE["example"]
        self.assert_exchange(command, "\r")
        # Deliver one byte per call, including the two parts of CRLF.
        self.assert_exchange(*(command + EOL), releases=[1])

    def test_blank_and_queued_lines(self):
        first = self.message(RELEASE, slot_index=2)
        last = self.message(RELEASE, slot_index=0)
        self.assert_exchange(EOL + first + EOL + "\n" + last + "\n", releases=[2, 0])

    def test_command_length_limit_and_recovery(self):
        limit = WIRE["max_command_bytes"]
        prefix = RELEASE["wire_name"] + WIRE["separator"]
        exact = prefix + "1".zfill(limit - len(prefix))
        one_over = exact + "0"
        reply = self.message(EVENTS["error"], error_type="COMMAND_TOO_LONG", command_line=one_over)
        for ending in (EOL, "\n"):
            with self.subTest(ending=ending):
                self.assert_exchange(exact + ending, releases=[1])
                self.assert_exchange(one_over + ending, replies=[reply])

        # Discard the whole oversized line, including a suffix that looks like a valid command.
        escaped_tail = ' "a\\b"\x01'
        echoed = "X" * (limit + 1 - len(escaped_tail)) + escaped_tail
        oversized = echoed + "Y" * 10
        self.assert_exchange(oversized)
        reply = self.message(EVENTS["error"], error_type="COMMAND_TOO_LONG", command_line=echoed)
        next_command = self.message(RELEASE, slot_index=2)
        self.assert_exchange(
            oversized[:limit], oversized[limit:], RELEASE["example"] + EOL + next_command + EOL,
            replies=[reply], releases=[2],
        )

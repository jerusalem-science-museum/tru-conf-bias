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
FIELDS = PROTOCOL["fields"]
EVENTS = PROTOCOL["events"]
COMMANDS = PROTOCOL["commands"]
EOL = PROTOCOL["line_ending"]


def wire_bytes(lines):
    return "".join(line + EOL for line in lines).encode(PROTOCOL["encoding"])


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

    def message(self, name, **values):
        """Build the expected wire text from the declared field order."""
        field_names = EVENTS[name] if name in EVENTS else COMMANDS[name]
        tokens = [name]
        self.assertCountEqual(field_names, values.keys())
        for field in field_names:
            value = values[field]
            if FIELDS[field]["type"] == "json_string":
                value = json.dumps(value)
            tokens.append(str(value))
        return PROTOCOL["separator"].join(tokens)

    def assert_exchange(self, *chunks, replies=(), releases=()):
        result = subprocess.run(
            [self.executable, *chunks], capture_output=True, check=True, timeout=5
        )
        self.assertEqual(result.stdout, wire_bytes(replies))
        # The test double records calls to releaseTile() on a separate channel.
        self.assertEqual(result.stderr.splitlines(), [str(i).encode("ascii") for i in releases])

    def test_protocol_coverage(self):
        # Adding a command, event, or error requires a matching C++ exercise below.
        self.assertEqual(set(COMMANDS), {"RELEASE"})
        self.assertEqual(set(EVENTS), {
            "TILE_DETECTED", "TILE_RELEASED", "BUTTON_PRESSED", "RESET", "SLOT_ERROR", "COMMAND_ERROR"
        })
        self.assertEqual(FIELDS["error_type"]["type"], "string")
        self.assertCountEqual(FIELDS["error_type"]["values"], {
            "TAG_LOST", "RELEASE_BLOCKED", "UNKNOWN_COMMAND", "INVALID_ARGUMENT", "COMMAND_TOO_LONG"
        })
        self.assertEqual(PROTOCOL["encoding"], "ASCII")
        self.assertEqual(FIELDS["uid"]["type"], "uppercase_hex")
        self.assertCountEqual(FIELDS["uid"]["byte_lengths"], [4, 7, 10])
        self.assertEqual(FIELDS["command_line"]["type"], "json_string")
        for name in ("slot_index", "button_index"):
            self.assertEqual(FIELDS[name]["type"], "integer")

    def test_sender_matches_protocol(self):
        tile = {"slot_index": 1, "uid": "04A10B7F"}
        examples = [
            self.message("TILE_DETECTED", **tile),
            self.message("TILE_RELEASED", **tile),
            self.message("BUTTON_PRESSED", button_index=2),
            self.message("RESET"),
            self.message("SLOT_ERROR", error_type="TAG_LOST", **tile),
            self.message("SLOT_ERROR", error_type="RELEASE_BLOCKED", **tile),
        ]
        slots = FIELDS["slot_index"]
        buttons = FIELDS["button_index"]
        boundaries = [
            self.message("TILE_DETECTED", slot_index=slots["min"], uid="00010F10A0FEFF"),
            self.message("TILE_DETECTED", slot_index=slots["max"], uid="00010203040506070809"),
            self.message("BUTTON_PRESSED", button_index=buttons["min"]),
            self.message("BUTTON_PRESSED", button_index=buttons["max"]),
        ]
        self.assert_exchange(replies=examples + boundaries)

    def test_release_targets_each_declared_slot(self):
        self.assertEqual(self.message("RELEASE", slot_index=1), "RELEASE 1")
        slots = FIELDS["slot_index"]
        for index in range(slots["min"], slots["max"] + 1):
            with self.subTest(slot=index):
                self.assert_exchange(self.message("RELEASE", slot_index=index) + EOL, releases=[index])

    def test_command_error_examples(self):
        cases = [
            ("UNKNOWN_COMMAND", "EJECT 1"),
            ("INVALID_ARGUMENT", "RELEASE 5"),
            ("COMMAND_TOO_LONG", "X" * (PROTOCOL["max_command_bytes"] + 1)),
        ]
        for code, command in cases:
            with self.subTest(error=code):
                reply = self.message("COMMAND_ERROR", error_type=code, command_line=command)
                self.assert_exchange(command + EOL, replies=[reply])

    def test_invalid_arguments_never_release_a_slot(self):
        invalid = ["", " ", "  1", " -1", " +1", " 1x", " 1 ", " 1 2", ' "1"', " 4294967296"]
        invalid.append(" " + str(FIELDS["slot_index"]["max"] + 1))
        for suffix in invalid:
            command = "RELEASE" + suffix
            with self.subTest(command=command):
                reply = self.message("COMMAND_ERROR", error_type="INVALID_ARGUMENT", command_line=command)
                self.assert_exchange(command + EOL, replies=[reply])

    def test_unknown_commands_echo_the_entire_quoted_line(self):
        for command in ("RELEASED 1", "release 1", 'EJECT  "a\\b"  ', "EJECT a\x01b"):
            with self.subTest(command=command):
                reply = self.message("COMMAND_ERROR", error_type="UNKNOWN_COMMAND", command_line=command)
                self.assert_exchange(command + EOL, replies=[reply])

    def test_partial_commands_wait_for_newline(self):
        command = "RELEASE 1"
        self.assert_exchange(command, "\r")
        # Deliver one byte per call, including the two parts of CRLF.
        self.assert_exchange(*(command + EOL), releases=[1])

    def test_blank_and_queued_lines(self):
        first = self.message("RELEASE", slot_index=2)
        last = self.message("RELEASE", slot_index=0)
        self.assert_exchange(EOL + first + EOL + "\n" + last + "\n", releases=[2, 0])

    def test_command_length_limit_and_recovery(self):
        limit = PROTOCOL["max_command_bytes"]
        prefix = "RELEASE" + PROTOCOL["separator"]
        exact = prefix + "1".zfill(limit - len(prefix))
        one_over = exact + "0"
        reply = self.message("COMMAND_ERROR", error_type="COMMAND_TOO_LONG", command_line=one_over)
        for ending in (EOL, "\n"):
            with self.subTest(ending=ending):
                self.assert_exchange(exact + ending, releases=[1])
                self.assert_exchange(one_over + ending, replies=[reply])

        # Discard the whole oversized line, including a suffix that looks like a valid command.
        escaped_tail = ' "a\\b"\x01'
        echoed = "X" * (limit + 1 - len(escaped_tail)) + escaped_tail
        oversized = echoed + "Y" * 10
        self.assert_exchange(oversized)
        reply = self.message("COMMAND_ERROR", error_type="COMMAND_TOO_LONG", command_line=echoed)
        next_command = self.message("RELEASE", slot_index=2)
        self.assert_exchange(
            oversized[:limit], oversized[limit:], "RELEASE 1" + EOL + next_command + EOL,
            replies=[reply], releases=[2],
        )

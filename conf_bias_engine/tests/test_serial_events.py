"""Exercise the Arduino C++ serial sender and command reader on the host.

Run with pytest or unittest. The host needs g++, clang++, or the ziglang Python package.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SKETCH = ROOT / "arduino_controller"
FIXTURES = Path(__file__).with_name("serial_events")
EOL = "\r\n"
MAX_COMMAND_BYTES = 31


class SerialEventsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use a command spy for parser tests and the real slot implementation for releases.
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        cls.executable = Path(build.name) / "emit_events.exe"
        cls.sketch = Path(build.name) / "release_all.exe"
        compiler = shutil.which("g++") or shutil.which("clang++")
        command = [compiler] if compiler else [sys.executable, "-m", "ziglang", "c++"]
        for executable, sources in (
            (cls.executable, [FIXTURES / "emit_events.cpp"]),
            (cls.sketch, [FIXTURES / "release_all.cpp", SKETCH / "tile_slot.cpp"]),
        ):
            subprocess.run(
                [
                    *command, "-std=c++11",
                    "-I", FIXTURES,
                    "-I", SKETCH,
                    SKETCH / "serial_handler.cpp",
                    *sources,
                    "-o", executable,
                ],
                cwd=build.name,
                check=True,
                timeout=180,
            )

    def assert_exchange(self, *chunks, replies=(), releases=(), executable=None):
        result = subprocess.run(
            [executable or self.executable, *chunks], capture_output=True, check=True, timeout=5
        )
        expected = "".join(line + EOL for line in replies).encode("ascii")
        self.assertEqual(result.stdout, expected)
        # The test double records calls to releaseTile() on a separate channel.
        self.assertEqual(result.stderr.splitlines(), [str(i).encode("ascii") for i in releases])

    def test_sender_emits_tile_button_reset_and_error_events(self):
        self.assert_exchange(replies=[
            "TILE_DETECTED 1 04A10B7F",
            "TILE_RELEASED 1 04A10B7F",
            "BUTTON_PRESSED 2",
            "RESET",
            "ERROR TAG_LOST 1 04A10B7F",
            "ERROR RELEASE_BLOCKED 1 04A10B7F",
            "ERROR HOLD_TIMEOUT 1 04A10B7F",
            "TILE_DETECTED 0 00010F10A0FEFF",
            "TILE_DETECTED 2 00010203040506070809",
            "BUTTON_PRESSED 0",
            "BUTTON_PRESSED 3",
        ])

    def test_a0_to_a3_select_a4_is_unused_and_a5_resets(self):
        self.assert_exchange("buttons", executable=self.sketch, replies=[
            "BUTTON_PRESSED 0",
            "BUTTON_PRESSED 1",
            "BUTTON_PRESSED 2",
            "BUTTON_PRESSED 3",
            "RESET",
        ])

    def test_release_tile_targets_each_slot(self):
        for index in (0, 1, 2):
            with self.subTest(slot=index):
                self.assert_exchange(f"RELEASE_TILE {index}" + EOL, releases=[index])

    def test_release_all_targets_every_slot_once(self):
        self.assert_exchange("RELEASE_ALL" + EOL, releases=[0, 1, 2])

    def test_empty_board_confirms_once_per_full_release(self):
        self.assert_exchange("empty", executable=self.sketch, replies=[
            "ALL_SLOTS_CLEAR",
            "ALL_SLOTS_CLEAR",
        ])

    def test_release_all_waits_for_held_and_pending_tiles(self):
        self.assert_exchange("partial", executable=self.sketch, replies=[
            "TILE_DETECTED 0 00000001",
            "TILE_RELEASED 0 00000001",
            "TILE_RELEASED 1 00000002",
            "ALL_SLOTS_CLEAR",
        ])

    def test_hold_timeout_releases_every_slot_without_a_command(self):
        self.assert_exchange("hold_timeout", executable=self.sketch, replies=[
            "TILE_DETECTED 1 00000002",
            "TILE_DETECTED 0 00000001",
            "ERROR HOLD_TIMEOUT 1 00000002",
            "TILE_RELEASED 0 00000001",
            "ERROR RELEASE_BLOCKED 1 00000002",
            "TILE_RELEASED 1 00000002",
            "ALL_SLOTS_CLEAR",
            "TILE_DETECTED 2 00000003",
        ])

    def test_lost_slot_ignores_tags_until_released(self):
        for scenario in ("lost_all", "lost_single"):
            with self.subTest(scenario=scenario):
                replies = [
                    "TILE_DETECTED 0 00000001",
                    "ERROR TAG_LOST 0 00000001",
                    "TILE_RELEASED 0 00000001",
                ]
                if scenario == "lost_all":
                    replies.append("ALL_SLOTS_CLEAR")
                replies.append("TILE_DETECTED 0 00000004")
                self.assert_exchange(scenario, executable=self.sketch, replies=replies)

    def test_blocked_single_release_leaves_other_slots_playable(self):
        self.assert_exchange("blocked_single", executable=self.sketch, replies=[
            "TILE_DETECTED 0 00000001",
            "ERROR RELEASE_BLOCKED 0 00000001",
            "TILE_DETECTED 1 00000002",
            "TILE_RELEASED 0 00000001",
        ])

    def test_blocked_release_delays_all_clear_and_new_holds(self):
        self.assert_exchange("blocked", executable=self.sketch, replies=[
            "TILE_DETECTED 0 00000001",
            "TILE_DETECTED 1 00000002",
            "TILE_DETECTED 2 00000003",
            "TILE_RELEASED 0 00000001",
            "TILE_RELEASED 1 00000002",
            "ERROR RELEASE_BLOCKED 2 00000003",
            "TILE_RELEASED 2 00000003",
            "ALL_SLOTS_CLEAR",
            "TILE_DETECTED 0 00000004",
            "TILE_RELEASED 0 00000004",  # RELEASE_TILE does not produce ALL_SLOTS_CLEAR.
        ])

    def test_release_all_rejects_arguments_and_trailing_spaces(self):
        for command in ("RELEASE_ALL 1", "RELEASE_ALL "):
            with self.subTest(command=command):
                reply = f'ERROR INVALID_ARGUMENT "{command}"'
                self.assert_exchange(command + EOL, replies=[reply])

    def test_command_error_examples(self):
        oversized = "X" * (MAX_COMMAND_BYTES + 1)
        cases = [
            ("EJECT 1", 'ERROR UNKNOWN_COMMAND "EJECT 1"'),
            ("RELEASE_TILE 5", 'ERROR INVALID_ARGUMENT "RELEASE_TILE 5"'),
            ('RELEASE_TILE "1"', r'ERROR INVALID_ARGUMENT "RELEASE_TILE \"1\""'),
            (oversized, f'ERROR COMMAND_TOO_LONG "{oversized}"'),
        ]
        for command, reply in cases:
            with self.subTest(command=command):
                self.assert_exchange(command + EOL, replies=[reply])

    def test_invalid_arguments_never_release_a_slot(self):
        invalid = ["", " ", "  1", " -1", " +1", " 1x", " 1 ", " 1 2", " 3", " 4294967296"]
        for suffix in invalid:
            command = "RELEASE_TILE" + suffix
            with self.subTest(command=command):
                reply = f'ERROR INVALID_ARGUMENT "{command}"'
                self.assert_exchange(command + EOL, replies=[reply])

    def test_unknown_commands_echo_the_entire_quoted_line(self):
        cases = [
            ("RELEASE 1", 'ERROR UNKNOWN_COMMAND "RELEASE 1"'),
            ("RELEASE_ALLXYZ", 'ERROR UNKNOWN_COMMAND "RELEASE_ALLXYZ"'),
            ("RELEASE_TILEX 1", 'ERROR UNKNOWN_COMMAND "RELEASE_TILEX 1"'),
            ("release_tile 1", 'ERROR UNKNOWN_COMMAND "release_tile 1"'),
            ('EJECT  "a\\b"  ', r'ERROR UNKNOWN_COMMAND "EJECT  \"a\\b\"  "'),
            ("EJECT a\x01b", r'ERROR UNKNOWN_COMMAND "EJECT a\u0001b"'),
        ]
        for command, reply in cases:
            with self.subTest(command=command):
                self.assert_exchange(command + EOL, replies=[reply])

    def test_partial_commands_wait_for_newline(self):
        command = "RELEASE_TILE 1"
        self.assert_exchange(command, "\r")
        # Deliver one byte per call, including the two parts of CRLF.
        self.assert_exchange(*(command + EOL), releases=[1])

    def test_blank_and_queued_lines(self):
        self.assert_exchange("\r\nRELEASE_TILE 2\r\n\nRELEASE_ALL\nRELEASE_TILE 0\n", releases=[2, 0, 1, 2, 0])

    def test_command_length_limit_and_recovery(self):
        prefix = "RELEASE_TILE "
        exact = prefix + "1".zfill(MAX_COMMAND_BYTES - len(prefix))
        one_over = exact + "0"
        reply = f'ERROR COMMAND_TOO_LONG "{one_over}"'
        for ending in (EOL, "\n"):
            with self.subTest(ending=ending):
                self.assert_exchange(exact + ending, releases=[1])
                self.assert_exchange(one_over + ending, replies=[reply])

        # Discard the whole oversized line, including a suffix that looks like a valid command.
        escaped_tail = ' "a\\b"\x01'
        padding = "X" * (MAX_COMMAND_BYTES + 1 - len(escaped_tail))
        oversized = padding + escaped_tail + "Y" * 10
        self.assert_exchange(oversized)
        reply = rf'ERROR COMMAND_TOO_LONG "{padding} \"a\\b\"\u0001"'
        self.assert_exchange(
            oversized[:MAX_COMMAND_BYTES], oversized[MAX_COMMAND_BYTES:], "RELEASE_TILE 1\r\nRELEASE_TILE 2\r\n",
            replies=[reply], releases=[2],
        )

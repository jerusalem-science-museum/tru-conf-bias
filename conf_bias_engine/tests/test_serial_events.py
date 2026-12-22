"""Compile the Arduino sender on the host using a C++ compiler or pip install ziglang."""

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


def capture_serial_output() -> bytes:
    compiler = shutil.which("g++") or shutil.which("clang++")
    command = [compiler] if compiler else [sys.executable, "-m", "ziglang", "c++"]
    with tempfile.TemporaryDirectory() as build:
        executable = Path(build) / "emit_events.exe"
        subprocess.run(
            [
                *command, "-std=c++11",
                "-I", FIXTURES,
                "-I", SKETCH,
                SKETCH / "serial_events.cpp",
                FIXTURES / "emit_events.cpp",
                "-o", executable,
            ],
            cwd=build,
            check=True,
        )
        return subprocess.check_output([executable])


class SerialEventsTests(unittest.TestCase):
    def test_sender_matches_protocol(self):
        protocol = json.loads((ROOT / "serial_protocol.json").read_text(encoding="utf-8"))
        wire = protocol["wire_format"]
        events = protocol["events"]
        errors = events["error"]["error_types"]
        self.assertEqual(set(events), {"tile_detected", "button_pressed", "reset", "error"})
        self.assertEqual(set(errors), {"TAG_LOST", "RELEASE_BLOCKED"})

        # Supply the same inputs as emit_events.cpp. The specification determines field order.
        def line(event_name, **values):
            event = events[event_name]
            fields = event["fields"]
            if event_name == "error":
                fields = fields + errors[values["error_type"]]["fields"]
            self.assertCountEqual(fields, values.keys())
            tokens = [event["wire_name"]] + [str(values[field]) for field in fields]
            return wire["separator"].join(tokens)

        tile = {"slot_index": 1, "uid": "04A10B7F"}
        examples = [
            line("tile_detected", **tile),
            line("button_pressed", button_index=2),
            line("reset"),
            line("error", error_type="TAG_LOST", **tile),
            line("error", error_type="RELEASE_BLOCKED", **tile),
        ]
        self.assertEqual(examples, [
            events["tile_detected"]["example"],
            events["button_pressed"]["example"],
            events["reset"]["example"],
            errors["TAG_LOST"]["example"],
            errors["RELEASE_BLOCKED"]["example"],
        ])
        expected = examples + [
            line("tile_detected", slot_index=0, uid="00010F10A0FEFF"),
            line("tile_detected", slot_index=2, uid="00010203040506070809"),
            line("button_pressed", button_index=0),
            line("button_pressed", button_index=4),
        ]
        expected_bytes = "".join(text + wire["line_ending"] for text in expected).encode(wire["encoding"])
        self.assertEqual(capture_serial_output(), expected_bytes)

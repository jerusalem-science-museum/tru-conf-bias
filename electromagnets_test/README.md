# Electromagnet test

Use this sketch to check each magnet’s wiring, holding force, and automatic shutoff without using the RFID readers.

## Setup

Connect D4 and D3 to the two MOSFET control inputs. The modules share ground with the Nano and switch the separate 12 V supply to the magnets. Keep a flyback diode across each coil and support the tiles so they cannot fall when power cuts out.

Upload [electromagnets_test.ino](electromagnets_test.ino) to the Arduino Nano and open Serial Monitor at **115200 baud**. Both magnets start off.

## Configuration

Edit the constants at the top of the sketch and upload again to change these settings.

| Parameter | Default | Purpose |
| --- | --- | --- |
| `MAGNET_PINS` | `{4, 3}` | M0 uses D4 and M1 uses D3. Swap the entries to reverse the labels. |
| `PULSE_MS` | `2000` | Each pulse lasts two seconds. |
| `REST_MS` | `1000` | Minimum time off between pulses for each magnet, in milliseconds. |

## Serial commands

| Send | Action |
| --- | --- |
| `1` / `2` | Pulse M0 / M1 respectively. |
| `3` | Pulse both together if both are ready. |
| `0` | Stop both magnets early. |
| `s` or `S` | Show each output’s pin and state. |

Each magnet cycles through **ready → on → resting → ready**. A request involving a magnet that is on or resting is ignored. Repeated commands cannot extend a pulse.

## Quick check

Send `1` and `2` separately and confirm which tile each magnet holds. Once both report ready, send `3` and check that both release automatically. Repeat with `0` during the pulse to check early release.

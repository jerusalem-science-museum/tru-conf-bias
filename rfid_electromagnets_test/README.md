# RFID and electromagnet test

Use this sketch to check whether switching either magnet interferes with RFID reads. **Tags only print their UIDs.** Only serial commands activate the magnets.

## Setup

Connect D4 and D3 to the two MOSFET control inputs. The modules share ground with the Nano and switch the separate 12 V supply to the magnets. Keep a flyback diode across each coil and support the tiles so they cannot fall when power cuts out.

Both MFRC522 readers share MOSI (D11), MISO (D12), SCK (D13), and reset (D7). Install the `MFRC522` library in the Arduino IDE. The Nano platform includes `SPI`.

Upload [rfid_electromagnets_test.ino](rfid_electromagnets_test.ino) to the Arduino Nano and open Serial Monitor at **115200 baud**. Both magnets start off. Check that both readers report a firmware version.

## Configuration

Edit the constants at the top of the sketch and upload again to change these settings.

| Parameter | Default | Purpose |
| --- | --- | --- |
| `CS_PINS` | `{9, 10}` | Reader 0 and 1 chip-select pins (SDA/SS). |
| `RESET_PIN` | `7` | Shared reader reset pin. |
| `MAGNET_PINS` | `{4, 3}` | M0 uses D4 and M1 uses D3. Swap the entries to reverse the labels. |
| `PULSE_MS` | `1000` | Each pulse lasts one second. |
| `REST_MS` | `1000` | Minimum time off between pulses for each magnet, in milliseconds. |

## Serial commands

| Send | Action |
| --- | --- |
| `1` / `2` | Pulse M0 / M1 respectively. |
| `3` | Pulse both together if both are ready. |
| `0` | Stop both magnets early. |
| `s` or `S` | Show each output’s pin and state. |

Each magnet cycles through **ready → on → resting → ready**. A request involving a magnet that is on or resting is ignored. Repeated commands cannot extend a pulse. An RFID operation in progress can briefly delay shutoff or a serial command.

## Quick check

Present a tag to each reader with both magnets off. Repeat during pulses using `1`, `2`, then `3`. Remove and present the tag again for each scan because the reader halts it after a successful read. Check for missed UIDs, unexpected resets, or reader errors. The reader and magnet numbers in the log show the configured pairing.

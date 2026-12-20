# RFID tile holders

[rfid_tile_holders.ino](rfid_tile_holders.ino) controls two vertical tile slots in the Confirmation Bias exhibit. Each slot pairs an MFRC522 RFID reader with a 12 V electromagnet. When a visitor inserts a tagged tile, the reader confirms the tag and the magnet holds the tile in place. When the magnet switches off, gravity drops the tile out of the slot.

Each slot accepts any compatible tag, one tile at a time. The sketch uses the tag's unique identifier (UID) to distinguish a tile that is still in range from a replacement. Each slot tracks its own UID, phase, and timers, so one can release a tile while the other keeps holding.

## Setup and wiring

1. Open [rfid_tile_holders.ino](rfid_tile_holders.ino) in the Arduino IDE. The sketch uses the built-in `SPI` library and the `MFRC522` library by GithubCommunity. The development setup used MFRC522 1.4.12.
2. Select **Arduino Nano** under **Arduino AVR Boards**, choose **ATmega328P**, and select the board's port.
3. Check the pin assignments below. Support the tiles and keep the drop path clear during testing. Uploading, resetting, or losing power can release a tile.
4. Upload the sketch and open Serial Monitor at **115200 baud**. Both magnets start off. The sketch prints the pin assignments and firmware version for each reader, then begins scanning automatically.

| Slot | Reader chip select (SDA/SS) | Magnet control (MOSFET PWM input) | Release command |
| --- | --- | --- | --- |
| 0 | D10 | M0 on D7 | `1` |
| 1 | D9 | M1 on D6 | `2` |

Both readers share MOSI (D11), MISO (D12), SCK (D13), and reset (D4). Both chip-select pins start HIGH. The Nano pulls one LOW to select that reader for an SPI transfer.

The Nano drives each MOSFET module with a digital HIGH for on and LOW for off. The dedicated 12 V supply powers the magnets through the modules. The Nano and modules share ground. Each coil has a flyback diode across it, with the striped end toward the positive terminal.

## Configuration

Edit these constants near the top of the sketch and upload again. Both slots use the same timing settings, measured in milliseconds.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `CS_PINS` | `{10, 9}` | Reader chip-select pins for slots 0 and 1, in order. |
| `EM_PINS` | `{7, 6}` | Magnet control pins for slots 0 and 1, in order. |
| `RESET_PIN` | `4` | Shared RFID reader reset pin. |
| `ACTIVATION_DELAY_MS` | `250` | Minimum time from first detection to a confirming read of the same UID before switching on. |
| `TAG_LOSS_MS` | `2000` | Time without a successful UID read before the slot returns to `EMPTY`. Also determines when the same tile can trigger again after release. |
| `MAX_HOLD_MS` | `15000UL` | Maximum hold time of 15 seconds, measured from when the magnet switches on. Further reads do not restart it. |
| `POLL_MS` | `75` | Minimum interval between the starts of consecutive scans on the same reader. |

**If the wrong magnet activates**, swap the entries in just one array. For example, changing `EM_PINS` to `{6, 7}` pairs reader D10 with magnet D6 and reader D9 with magnet D7. Swapping both arrays only changes the slot numbers.

## How a slot works

| Phase | Magnet | What happens |
| --- | --- | --- |
| `EMPTY` | Off | The first successful UID read starts the activation delay and moves the slot to `WAITING`. |
| `WAITING` | Off | A successful read of the same UID at least 250 ms after detection switches the magnet on and starts `HOLDING`. A single brief scan cannot activate it. |
| `HOLDING` | On | The magnet stays on through brief missed reads. A 15-second timeout or serial release switches it off and enters `RELEASING`. Two seconds without a successful read switch it off and go directly to `EMPTY`. |
| `RELEASING` | Off | The same UID cannot reactivate the magnet while the tile falls past the reader. After two seconds without a successful read, the slot returns to `EMPTY`. |

Two rules apply across phases.

- **Tag loss.** In any occupied phase, `checkTimers()` returns the slot to `EMPTY` when `millis() - lastSeen` reaches `TAG_LOSS_MS`. A single missed scan leaves the phase unchanged.
- **Tile replacement.** A different UID immediately switches the magnet off and starts a fresh `WAITING` period for the new tile. The new tile can enter without a two-second gap.

### Why RELEASING matters

A falling tile can still be close enough to read after the magnet switches off. Returning immediately to `EMPTY` could let the magnet catch that same tile again. In `RELEASING`, successful reads of the same UID keep refreshing `lastSeen` while the magnet stays off.

For example, if a reader still sees the tile 300 ms after release and never sees it again, the slot becomes ready about 2.3 seconds after release. If the tile gets stuck and remains readable, the magnet stays off. The two-second interval starts at the **last successful read**, so there is no separate cooldown timer.

### How the sketch checks presence

`loop()` alternates between the two readers. `serviceControls()` checks both sets of timers and handles serial input between RFID operations. The sketch uses `millis()` so a slot can wait without pausing the other slot.

`pollReader()` calls `PICC_WakeupA()` so a tag that was halted after the previous scan can respond again. Only a successful `PICC_ReadCardSerial()` calls `observeTag()` and refreshes `lastSeen`. The reader then halts the tag until the next scan. This lets the sketch track a stationary tile without printing its UID on every pass.

Timing is approximate. With scans 75 ms apart, the first confirming read after a 250 ms delay might occur at 300 ms. An RFID operation already in progress can also briefly delay a timer check or serial command.

## Serial Monitor

Send one character at **115200 baud**. Spaces and line endings are ignored.

| Command | Action |
| --- | --- |
| `1` | Release M0 only. |
| `2` | Release M1 only. |
| `0` | Release both magnets. |
| `s` or `S` | Print the phase description and output state for both slots. |

A release during `WAITING` cancels activation and enters `RELEASING`. Releasing an empty slot leaves it ready. The status describes the commanded output. The Nano has no sensor to confirm that a tile physically dropped.

This example shows a tile held until timeout and then dropped out of range.

```text
[Reader 0 D10 / M0 D7] Detected UID 83 164 32 219
[Reader 0 D10 / M0 D7] ON, holding
[Reader 0 D10 / M0 D7] Hold timeout, OFF
[Reader 0 D10 / M0 D7] Tag lost, OFF, ready
```

## Bench checks

- Present a tile at each slot separately and confirm the correct magnet activates. With both slots holding, send `1` and verify M1 stays on.
- Send `0` while keeping a tile in range. Check that it stays released. Move it out of range until the ready message appears, then present it again.
- Interrupt RFID communication briefly during a hold, then for longer than two seconds. Only the longer interruption should release the tile.
- Check the configured timeout with a supported tile. The 15-second setting controls the software. The magnets' thermal rating for repeated holds still needs verification before exhibit use.

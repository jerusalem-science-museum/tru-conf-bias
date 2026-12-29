#pragma once

#include "Arduino.h"
#include <SPI.h>
#include "serial_handler.h"
#include "tile_slot.h"

/*
 *
 *========== Arduino Nano pinout ======
 *                             _______
 *                        TXD-|       |-Vin
 *                        RXD-|       |-Gnd
 *                        RST-|       |-RST
 *                        GND-|       |-+5V
 *                         D2-|       |-A7
 *             RFID_RST    D3-|       |-A6
 *             LEDs        D4-|       |-A5     RST_BTN
 *             EM_3        D5-|       |-A4
 *             EM_2        D6-|       |-A3     BTN_3
 *             EM_1        D7-|       |-A2     BTN_2
 *             RFID_3      D8-|       |-A1     BTN_1
 *             RFID_2      D9-|       |-A0     BTN_0
 *             RFID_1     D10-|       |-Ref
 *             SPI MOSI   D11-|       |-3.3V
 *             SPI MISO   D12-|       |-D13    SPI CLK
 *                             --USB--
 */

const byte NUM_SLOTS = 3;
// Entries at the same index form a pair:
const byte MFRC_CS_PINS[NUM_SLOTS] = {10, 9, 8};
const byte EM_PINS[NUM_SLOTS] = {7, 6, 5};
const byte MFRC_RESET_PIN = 3;
const byte LED_DATA_PIN = 4; // Reserved for the addressable slot indicators.
const byte NUM_SELECT_BTNS = 4;
const byte SELECT_BTN_PINS[NUM_SELECT_BTNS] = {A0, A1, A2, A3}; // BTN0 through BTN3, in order.
const byte RST_BTN_PIN = A5;                                    // Reset button, active-low.
const byte BTN_PRESSED_LEVEL = LOW;
const unsigned long BTN_DEBOUNCE_MS = 25;

TileSlot tileSlots[NUM_SLOTS];
bool releaseAllTileInProgress = false;

struct ButtonState
{
  byte lastReading;
  byte stableLevel;
  unsigned long lastChangeMs;
};

ButtonState selectButtonStates[NUM_SELECT_BTNS];
ButtonState resetButtonState;

/// Enable the pull-up and record the initial level so a button held at startup is ignored until released.
void setupButton(byte pin, ButtonState &state)
{
  pinMode(pin, INPUT_PULLUP);
  state.lastReading = digitalRead(pin);
  state.stableLevel = state.lastReading;
  state.lastChangeMs = millis();
}

void setup_IO()
{
  // setup RFID readers and electromagnets pins:
  for (byte i = 0; i < NUM_SLOTS; ++i)
  {
    // Set each idle level before enabling its output to avoid a startup pulse.
    digitalWrite(EM_PINS[i], LOW); // Active-high magnet driver: LOW keeps the magnet off.
    pinMode(EM_PINS[i], OUTPUT);
    digitalWrite(MFRC_CS_PINS[i], HIGH); // Active-low chip select: HIGH keeps the rfidReader deselected.
    pinMode(MFRC_CS_PINS[i], OUTPUT);
  }

  // initialize the tile slots (which init the RFID readers):
  SPI.begin();
  for (byte i = 0; i < NUM_SLOTS; ++i)
  {
    tileSlots[i].init(i, EM_PINS[i], MFRC_CS_PINS[i], MFRC_RESET_PIN);
  }

  // Each button connects its input to ground when pressed (LOW).
  for (byte i = 0; i < NUM_SELECT_BTNS; ++i)
  {
    setupButton(SELECT_BTN_PINS[i], selectButtonStates[i]);
  }
  setupButton(RST_BTN_PIN, resetButtonState);
}

/// Sample the pin at time now (from millis()). Return true once per debounced press.
bool buttonWasPressed(byte pin, ButtonState &state, unsigned long now)
{
  byte reading = digitalRead(pin);
  if (reading != state.lastReading)
  {
    state.lastReading = reading;
    state.lastChangeMs = now;
  }

  if (reading == state.stableLevel || now - state.lastChangeMs < BTN_DEBOUNCE_MS)
  {
    return false;
  }

  state.stableLevel = reading;
  return reading == BTN_PRESSED_LEVEL;
}

/// Poll all buttons once and report each debounced selection or reset press.
void handleButtonPress()
{
  unsigned long now = millis();
  for (byte i = 0; i < NUM_SELECT_BTNS; ++i)
  {
    if (buttonWasPressed(SELECT_BTN_PINS[i], selectButtonStates[i], now))
    {
      SerialEvents::buttonPressedEvent(i);
    }
  }
  if (buttonWasPressed(RST_BTN_PIN, resetButtonState, now))
  {
    SerialEvents::resetEvent();
    // TODO: Add reset logic here if needed (maybe the PI will handle everything)
  }
}

bool allSlotsEmpty()
{
  for (const TileSlot &slot : tileSlots)
    if (!slot.isEmpty())
      return false;
  return true;
}

void releaseAllTiles(unsigned long now)
{
  releaseAllTileInProgress = true;
  for (TileSlot &slot : tileSlots)
    slot.releaseTile(now);
}

/// Service every slot's deadlines, then give one RFID reader a turn on the shared SPI bus.
void handleTileDetection()
{
  static byte nextSlot = 0;
  const unsigned long now = millis();
  for (const TileSlot &slot : tileSlots)
  {
    if (slot.holdTimedOut(now))
    {
      releaseAllTiles(now);
      slot.reportHoldTimeout();
      break;
    }
  }
  for (TileSlot &slot : tileSlots)
    slot.checkTimers(now);

  tileSlots[nextSlot].pollIfDue(now, releaseAllTileInProgress);
  nextSlot = (nextSlot + 1) % NUM_SLOTS;

  if (releaseAllTileInProgress && allSlotsEmpty())
  {
    SerialEvents::allSlotsClearEvent();
    releaseAllTileInProgress = false;
  }
}

/// Handle at most one complete command from the Pi per loop pass.
void handleCommands()
{
  const char *command = SerialCommands::readCommand();
  if (!command)
    return;

  switch (SerialCommands::getCommandType(command))
  {
  case SerialCommands::CommandType::RELEASE_TILE:
  {
    byte slotIndex;
    if (SerialCommands::getSlotIndex(command, slotIndex, NUM_SLOTS))
      tileSlots[slotIndex].releaseTile(millis());
    else
      SerialEvents::errorEvent(SerialEvents::CommandError::InvalidArgument, command);
    break;
  }
  case SerialCommands::CommandType::RELEASE_ALL:
  {
    if (SerialCommands::hasArguments(command))
    {
      SerialEvents::errorEvent(SerialEvents::CommandError::InvalidArgument, command);
      break;
    }

    releaseAllTiles(millis());
    break;
  }
  case SerialCommands::CommandType::UNKNOWN:
    SerialEvents::errorEvent(SerialEvents::CommandError::UnknownCommand, command);
    break;
  }
}

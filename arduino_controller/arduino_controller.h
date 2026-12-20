#include "Arduino.h"
#include <SPI.h>
#include <MFRC522.h> //https://github.com/miguelbalboa/rfid
#pragma once

/*
 *
 *========== Arduino Nano pinout ======
 *                             _______
 *                        TXD-|       |-Vin
 *                        RXD-|       |-Gnd
 *                        RST-|       |-RST
 *                        GND-|       |-+5V
 *                         D2-|       |-A7
 *                         D3-|       |-A6
 *                         D4-|       |-A5     RST_BTN
 *             EM_3        D5-|       |-A4     BTN_4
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
const byte MFRC_RESET_PIN = 4 ;
const byte BUTTON_PINS[] = {A0, A1, A2, A3, A4}; // BTN0 through BTN4, in order.

MFRC522 readers[NUM_SLOTS];

void setup_IO()
{
  // setup RFID readers and electromagnets pins:
  for (byte i = 0; i < NUM_SLOTS; ++i)
  {
    // Set each idle level before enabling its output to avoid a startup pulse.
    digitalWrite(EM_PINS[i], LOW); // Active-high magnet driver: LOW keeps the magnet off.
    pinMode(EM_PINS[i], OUTPUT);
    digitalWrite(MFRC_CS_PINS[i], HIGH); // Active-low chip select: HIGH keeps the reader deselected.
    pinMode(MFRC_CS_PINS[i], OUTPUT);
  }

  // initialize the RFID readers:
  SPI.begin();
  for (byte i = 0; i < NUM_SLOTS; ++i)
  {
    readers[i].PCD_Init(MFRC_CS_PINS[i], MFRC_RESET_PIN);
  }

  // Each button connects its input to ground when pressed (LOW).
  for (byte btn_pin : BUTTON_PINS)
  {
    pinMode(btn_pin, INPUT_PULLUP);
  }
}

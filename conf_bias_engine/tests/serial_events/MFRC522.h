#pragma once

#include <Arduino.h>
#include <assert.h>

struct MFRC522
{
  struct Uid
  {
    byte size;
    byte uidByte[10];
    byte sak;
  };

  enum StatusCode { STATUS_OK, STATUS_COLLISION, STATUS_TIMEOUT };
  static Uid tags[20]; // Indexed by chip select pin. A zero-length UID means no tag.
  byte chipSelectPin;
  Uid uid;

  void PCD_Init(byte pin, byte resetPin)
  {
    assert(resetPin == 3); // All three readers share D3. D4 is reserved for LEDs.
    chipSelectPin = pin;
  }
  StatusCode PICC_WakeupA(byte *, byte *)
  {
    return tags[chipSelectPin].size ? STATUS_OK : STATUS_TIMEOUT;
  }
  bool PICC_ReadCardSerial()
  {
    uid = tags[chipSelectPin];
    return true;
  }
  void PICC_HaltA() {}
};

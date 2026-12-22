#pragma once

#include <Arduino.h>

struct MFRC522
{
  struct Uid
  {
    byte size;
    byte uidByte[10];
    byte sak;
  };
};

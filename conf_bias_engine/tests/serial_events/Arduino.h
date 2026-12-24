#pragma once

#include <stdio.h>
#include <string.h>

using byte = unsigned char;
using __FlashStringHelper = char;
#define F(text) text
const int HEX = 16;

// The command fixture and the simulated sketch supply their own pins and clock.
enum { A0, A1, A2, A3, A4, A5 };
enum { LOW, HIGH, OUTPUT, INPUT_PULLUP };
inline void pinMode(byte, byte) {}
void digitalWrite(byte pin, byte level);
inline int digitalRead(byte) { return HIGH; }
unsigned long millis();

// Each input chunk is a fragment of the ASCII stream. Only Serial writes to stdout.
struct TestSerial
{
  const char *input = "";
  void begin(unsigned long) {}
  int available() { return strlen(input); }
  int read() { return *input ? *input++ : -1; }

  void print(const char *text) { fputs(text, stdout); }
  void print(char character) { putchar(character); }
  void print(byte value, int base = 10)
  {
    printf(base == HEX ? "%X" : "%u", static_cast<unsigned>(value));
  }

  void println() { print("\r\n"); }

  template <typename T>
  void println(T value)
  {
    print(value);
    println();
  }
};

extern TestSerial Serial;

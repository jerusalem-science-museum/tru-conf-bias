#pragma once

#include <stdio.h>

using byte = unsigned char;
using __FlashStringHelper = char;
#define F(text) text
const int HEX = 16;

// Send the sketch's Serial output to the test process's stdout.
struct TestSerial
{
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

// Run the sketch and real TileSlot state machines with simulated RFID readers.
#include "arduino_controller.ino"
#include <assert.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

TestSerial Serial;
MFRC522::Uid MFRC522::tags[20];
static unsigned long clockMs = 0;
static byte pins[20];
static int pressedPin = -1;

unsigned long millis() { return clockMs; }
void digitalWrite(byte pin, byte level) { pins[pin] = level; }
int digitalRead(byte pin)
{
  assert(pin != A4); // The unused input must not be polled in place of a button.
  return pin == pressedPin ? LOW : HIGH;
}

static void runFor(unsigned long durationMs)
{
  for (unsigned long i = 0; i < durationMs; ++i)
  {
    ++clockMs;
    loop();
  }
}

static void setTag(byte slot, byte id)
{
  MFRC522::tags[MFRC_CS_PINS[slot]] = id ? MFRC522::Uid{4, {0, 0, 0, id}, 0} : MFRC522::Uid{};
}

static void releaseAll()
{
  Serial.input = "RELEASE_ALL\r\n";
  loop();
  for (byte pin : EM_PINS)
    assert(pins[pin] == LOW);
}

int main(int argc, char *argv[])
{
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  assert(argc == 2);
  setup();

  if (strcmp(argv[1], "buttons") == 0)
  {
    // Include unused A4 between the four answers and the reset button.
    for (int pin = A0; pin <= A5; ++pin)
    {
      pressedPin = pin;
      runFor(BTN_DEBOUNCE_MS + 1);
      pressedPin = -1;
      runFor(BTN_DEBOUNCE_MS + 1);
    }
  }
  else if (strcmp(argv[1], "empty") == 0)
  {
    releaseAll();
    runFor(10);
    releaseAll();
    runFor(10);
  }
  else if (strcmp(argv[1], "partial") == 0)
  {
    setTag(0, 1);
    runFor(400);
    setTag(1, 2);
    runFor(100); // Slot 1 has a pending read but has not activated yet.
    assert(pins[EM_PINS[0]] == HIGH && pins[EM_PINS[1]] == LOW);
    releaseAll();
    setTag(0, 0);
    setTag(1, 0);
    runFor(1600);
  }
  else if (strcmp(argv[1], "hold_timeout") == 0)
  {
    setTag(1, 2);
    while (pins[EM_PINS[1]] == LOW && clockMs < 500)
      runFor(1);
    assert(pins[EM_PINS[1]] == HIGH);
    setTag(0, 1);
    runFor(899999);
    assert(pins[EM_PINS[0]] == HIGH && pins[EM_PINS[1]] == HIGH);
    runFor(1); // No serial command from the Pi.
    for (byte pin : EM_PINS)
      assert(pins[pin] == LOW);
    assert(releaseAllTileInProgress);

    setTag(0, 0);
    setTag(2, 3);
    runFor(3200); // Slot 1 blocks release. Slot 2 cannot start a new hold.
    assert(releaseAllTileInProgress && pins[EM_PINS[2]] == LOW);
    setTag(1, 0);
    runFor(2000);
    assert(!releaseAllTileInProgress && pins[EM_PINS[2]] == HIGH);
  }
  else if (strcmp(argv[1], "lost_all") == 0 || strcmp(argv[1], "lost_single") == 0)
  {
    setTag(0, 1);
    runFor(400);
    assert(pins[EM_PINS[0]] == HIGH);
    setTag(0, 0);
    runFor(2100);
    assert(pins[EM_PINS[0]] == LOW && !tileSlots[0].isEmpty());
    setTag(0, 1);
    runFor(500);
    assert(pins[EM_PINS[0]] == LOW);
    setTag(0, 4);
    runFor(500);
    assert(pins[EM_PINS[0]] == LOW);

    if (strcmp(argv[1], "lost_all") == 0)
      releaseAll();
    else
    {
      Serial.input = "RELEASE_TILE 0\n"; // Delayed rejection of an unknown tag.
      loop();
    }
    runFor(1499);
    assert(!tileSlots[0].isEmpty());
    runFor(500);
    assert(pins[EM_PINS[0]] == HIGH); // The replacement can now be accepted.
  }
  else if (strcmp(argv[1], "blocked_single") == 0)
  {
    setTag(0, 1);
    runFor(400);
    Serial.input = "RELEASE_TILE 0\n";
    loop();
    runFor(3200);
    setTag(1, 2);
    runFor(400);
    assert(pins[EM_PINS[0]] == LOW && pins[EM_PINS[1]] == HIGH);
    setTag(0, 0);
    runFor(1600);
    assert(tileSlots[0].isEmpty() && pins[EM_PINS[1]] == HIGH);
  }
  else if (strcmp(argv[1], "blocked") == 0)
  {
    for (byte i = 0; i < NUM_SLOTS; ++i)
    {
      setTag(i, i + 1);
      runFor(400);
      assert(pins[EM_PINS[i]] == HIGH);
    }

    releaseAll();
    setTag(0, 0);
    setTag(1, 0);
    runFor(1600);
    setTag(0, 4); // A new tile arrives while slot 2 is still blocked.
    runFor(1600);
    assert(pins[EM_PINS[0]] == LOW);

    setTag(2, 0);
    runFor(2000);
    assert(pins[EM_PINS[0]] == HIGH); // Detection resumed after ALL_SLOTS_CLEAR.
    Serial.input = "RELEASE_TILE 0\n";
    loop();
    setTag(0, 0);
    runFor(1600);
  }
  else
    return 1;
}

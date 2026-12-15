#include <cassert>
#include <cstdint>
#include <vector>
#define BDPIN_BUZZER 31
struct Played { unsigned frequency, duration; };
static std::vector<Played> played;
static unsigned stops = 0;
void tone(uint8_t pin, unsigned frequency, unsigned long duration) {
  assert(pin == 31); played.push_back({frequency, static_cast<unsigned>(duration)});
}
void noTone(uint8_t pin) { assert(pin == 31); ++stops; }
#include "../firmware/TurtleRiderRadio.h"

int main() {
  TurtleRiderRadio radio;
  assert(!radio.active()); assert(!radio.update(1000)); assert(played.empty());
  assert(!radio.command(1, 1000));  // Stock startup command is left untouched.
  assert(played.empty());
  assert(radio.command(64, 1000));
  const unsigned roots[4] = {294, 330, 392, 294};
  const unsigned figure[8] = {0, 587, 440, 392, 784, 440, 740, 440};
  for (unsigned step = 0; step < 64; ++step) {
    const uint32_t now = 1000 + step * 240;
    assert(radio.command(66, now)); assert(radio.update(now));
    assert(played.size() == step + 1);
    assert(played.back().frequency == (step % 8 == 0 ? roots[step / 16] : figure[step % 8]));
    assert(played.back().duration == 0); // Full sustain: no deliberate note gap.
    radio.update(now + 239); assert(played.size() == step + 1);
  }
  assert(radio.command(65, 16121));
  assert(!radio.active() && stops == 1);  // Stop cuts a note in this very call.
  const auto count = played.size(); radio.command(66, 16122); radio.update(16123);
  assert(played.size() == count);  // Delayed keepalive cannot resurrect music.
  radio.command(64, 20000); radio.update(20000);radio.update(21501);
  assert(!radio.active() && stops == 2);  // Missing program lease stops sound.
  const auto start_count = played.size();
  radio.startup(30000);
  for (unsigned step = 0; step < 8; ++step) {
    radio.update(30000 + step * 240);
    assert(played.size() == start_count + step + 1);
    assert(played.back().frequency == (step == 0 ? 294 : figure[step]));
    assert(played.back().duration == 0);
  }
  radio.update(31919); assert(radio.active());
  radio.update(31920); assert(!radio.active() && stops == 3);
  radio.update(34000); assert(played.size() == start_count + 8); // Startup never loops.
  radio.startup(40000);radio.update(40000);radio.command(65,40001);
  assert(!radio.active() && stops == 4); // STOP also interrupts a startup tone.
}

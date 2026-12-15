// User-supplied melody; D major, 1=D4. Startup: first 8 notes once, legato.
#pragma once
#include <stdint.h>

class TurtleRiderRadio {
 public:
  static constexpr uint8_t PLAY = 64, STOP = 65, KEEPALIVE = 66;
  static constexpr uint32_t EIGHTH_MS = 240;  // 125 BPM, eighth notes.
  static constexpr uint32_t LEASE_MS = 1500;

  bool command(uint8_t value, uint32_t now) {
    if (value == STOP) { cancel(); return true; }
    if (value == PLAY) {
      cancel(); active_ = true; startup_ = false; started_ = renewed_ = now;
      last_step_ = UINT32_MAX;
      return true;
    }
    if (value == KEEPALIVE) {
      if (active_) renewed_ = now;  // A delayed keepalive can never restart music.
      return true;
    }
    return false;
  }

  void startup(uint32_t now) {
    cancel(); active_ = true; startup_ = true; started_ = renewed_ = now;
    last_step_ = UINT32_MAX;
  }

  bool update(uint32_t now) {
    if (!active_) return false;
    if (!startup_ && static_cast<uint32_t>(now - renewed_) > LEASE_MS) {
      cancel(); return true;
    }
    const uint32_t step = static_cast<uint32_t>(now - started_) / EIGHTH_MS;
    if (startup_ && step >= 8) { cancel(); return true; }
    if (step != last_step_) {
      last_step_ = step;
      const uint8_t index = step % 64;
      const uint8_t roots[4] = {1, 2, 4, 1};
      const uint8_t figure[8] = {0, 8, 5, 4, 11, 5, 10, 5};
      const uint8_t degree = index % 8 == 0 ? roots[index / 16] : figure[index % 8];
      // Duration 0 sustains until the next note, STOP, startup end or lease loss.
      tone(BDPIN_BUZZER, frequency(degree), 0);
    }
    return true;
  }

  void cancel() {
    if (active_) noTone(BDPIN_BUZZER);
    active_ = false; startup_ = false;
  }

  bool active() const { return active_; }

  static uint16_t frequency(uint8_t degree) {
    switch (degree) {
      case 1: return 294;  // D4
      case 2: return 330;  // E4
      case 4: return 392;  // G4
      case 5: return 440;  // A4
      case 8: return 587;  // D5
      case 10: return 740; // F#5
      case 11: return 784; // G5
      default: return 0;
    }
  }

 private:
  bool active_ = false, startup_ = false;
  uint32_t started_ = 0, renewed_ = 0, last_step_ = UINT32_MAX;
};

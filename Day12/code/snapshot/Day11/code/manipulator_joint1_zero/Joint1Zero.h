// Joint 1 calibration: camera-facing center, originally 180 degrees clockwise.
// The other four DYNAMIXEL coordinates retain the vendor protocol unchanged.
#pragma once
#include <stdint.h>

class Joint1Zero {
 public:
  bool ready() const { return ready_; }
  int32_t home() const { return home_; }

  bool initialize(int32_t raw) {
    if (ready_) return true;
    // A cold-boot absolute encoder cannot distinguish the two cable windings
    // at the rear endpoint. Require a start pose away from that endpoint.
    const int64_t value = raw;
    const int64_t center = ((value + (value >= 0 ? 2048 : -2048)) / 4096) * 4096;
    const int64_t delta = value - center;
    if (delta <= -1984 || delta >= 1984) return false;
    home_ = static_cast<int32_t>(center);
    ready_ = true;
    return true;
  }

  int32_t reported(int32_t raw) const {
    return raw - home_ + 2048;
  }

  bool target(int32_t logical, int32_t &raw) const {
    if (!ready_ || logical < 0 || logical > 4096) return false;
    raw = logical - 2048 + home_;
    return true;
  }

 private:
  bool ready_ = false;
  int32_t home_ = 0;
};

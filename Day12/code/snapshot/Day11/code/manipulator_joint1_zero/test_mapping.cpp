#include <cassert>
#include <initializer_list>
#include "Joint1Zero.h"

int main() {
  Joint1Zero zero;
  int32_t raw;
  assert(!zero.target(2048, raw));
  assert(!zero.initialize(2048));  // rear boot pose is ambiguous
  assert(zero.initialize(0));
  assert(zero.reported(0) == 2048);
  assert(zero.target(0, raw) && raw == -2048);   // clockwise 180 from new zero
  assert(zero.target(4096, raw) && raw == 2048); // counterclockwise 180
  assert(!zero.target(-1, raw) && !zero.target(4097, raw));
  for (int32_t position : {-2048, -1024, 0, 1024, 2048}) {
    assert(zero.target(zero.reported(position), raw) && raw == position);
  }
  Joint1Zero after_power_cycle;
  assert(after_power_cycle.initialize(3072));
  assert(after_power_cycle.reported(3072) == 1024); // clockwise 90, not +270
  assert(after_power_cycle.target(2048, raw) && raw == 4096);
  Joint1Zero negative_turn;
  assert(negative_turn.initialize(-4097));
  assert(negative_turn.reported(-4097) == 2047);
  assert(negative_turn.target(2048, raw) && raw == -4096);
}

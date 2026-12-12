// Compile against a rendered DDD example. Emit the same panel bytes the ESP32 would send.
#include <cassert>
#include <cstdio>
#include "Schedule.h"

int main() {
  static_assert(kSlots == 14 && kLinks == 4 && kFrames == 61);
  Schedule s;
  assert(s.frame() == 0);
  s.click(true);
  assert(s.link == 3);
  s.click(false);
  assert(s.link == 0);
  s.click(true);
  s.move(1);
  assert(s.frame() == kSaved);
  s.move(1);
  assert(s.frame() == kFull);
  s.move(-1);
  assert(s.page == 0);
  for (int i = 0; i < 4; ++i) s.move(1);
  s.click(false);
  assert(s.saved == 4 && s.frame() == kSaved + 5);
  s.move(-1);
  assert(s.frame() == 3);
  s.move(-1);
  assert(s.page == 4);
  s.update(20261204, 720);
  assert(s.current == kUnset && s.phase == 0);
  s.update(20261205, 884);
  assert(s.current == 8 && s.phase == 1 && s.page == 4);
  s.view = View::Profile;
  assert(s.frame() == 7);
  s.update(20261205, 885);
  assert(s.current == 9 && s.frame() == 11);
  s.move(1);
  assert(s.frame() == kNow + 10);
  s.move(1);
  assert(s.page == 9);
  s.update(20261205, 929);
  assert(s.phase == 2);
  s.update(20261205, 930);
  assert(s.phase == 3 && s.current == 10 && s.page == 9);
  s.view = View::Profile;
  assert(s.frame() == 15);
  s.update(0, 0);
  assert(s.frame() == 3);
  s.move(-1);
  assert(s.page == 10);
  s.update(20261206, 0);
  s.browse();
  s.move(1);
  assert(s.page == 13);
  s.view = View::Summary;
  assert(s.frame() == kNow + 15);

  Schedule fresh;
  fresh.update(20261204, 1200);
  fresh.move(1);
  assert(fresh.frame() == kNow);
  for (int m = 0; m < 1440; ++m) {
    fresh.update(20261205, m);
    assert(fresh.phase == (m < 885 ? 1 : m < 930 ? 2 : 3));
    assert(fresh.frame() >= kNow && fresh.frame() < kSaved);
  }
  uint8_t image[48000];
  assert(!unpack(-1, image, sizeof(image)));
  assert(!unpack(kFrames, image, sizeof(image)));
  assert(!unpack(0, image, sizeof(image) - 1));
  for (int i = 0; i < kFrames; ++i) {
    assert(unpack(i, image, sizeof(image)));
    if (fwrite(image, 1, sizeof(image), stdout) != sizeof(image)) return 1;
  }
}

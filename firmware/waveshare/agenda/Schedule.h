#pragma once
#include <stdint.h>
#include <string.h>
#include "BadgeFrames.h"

// Slot -1 is before registration. kSlots means the event date has passed.
constexpr int kUnset = -2;
constexpr int kSlots = sizeof(kStarts) / sizeof(kStarts[0]);
constexpr int kFull = 4 * kLinks;
constexpr int kNow = kFull + kSlots;
constexpr int kSaved = kNow + kSlots + 2;
constexpr int kFrames = kSaved + kSlots + 1;
static_assert(kFrames + 1 == sizeof(kOffsets) / sizeof(kOffsets[0]));
static_assert(kBadgeStart < kLinks);

enum class View { Profile, Summary, Agenda };
struct Schedule {
  int phase = 0;  // neutral, before, live, after
  int current = kUnset;
  int saved = kUnset;
  int page = 0;
  int link = kBadgeStart;
  View view = View::Profile;

  void update(int date, int minute) {
#ifdef EVENT_SHIFT_MINUTES
    // Translate the RTC day and its neighbours to event-local minutes, including year boundaries.
    if (date == kEventDate || date == kPreviousDay || date == kFollowingDay) {
      minute += EVENT_SHIFT_MINUTES;
      if (date == kPreviousDay) minute -= 1440;
      if (date == kFollowingDay) minute += 1440;
      date = minute < 0 ? kPreviousDay : minute >= 1440 ? kFollowingDay : kEventDate;
    }
#endif
    // A clock that has jumped back before a previously reached session is unreliable.
    if (!date || (date < kEventDate && saved >= 0)) {
      phase = 0;
      current = kUnset;
      return;
    }
    if (date > kEventDate) {
      phase = 3;
      current = kSlots;
      return;
    }
    phase = 1;
    current = -1;
    if (date < kEventDate) return;
    if (minute >= kEnd) phase = 3;
    else if (minute >= kStart) phase = 2;
    while (current + 1 < kSlots && kStarts[current + 1] <= minute) ++current;
    if (current >= 0) saved = current;
  }

  void browse() {
    int slot = current == kUnset ? saved : current;
    page = slot < 0 ? 0 : slot >= kSlots ? kSlots - 1 : slot;
    view = View::Agenda;
  }

  void move(int direction) {
    if (view == View::Agenda) {
      int next = page + direction;
      if (next >= 0 && next < kSlots) page = next;
    } else if (view == View::Profile && direction > 0) view = View::Summary;
    else if (view == View::Summary && direction < 0) view = View::Profile;
    else browse();
  }

  void click(bool previous) {
    if (view == View::Profile) link = (link + (previous ? kLinks - 1 : 1)) % kLinks;
    else if (view == View::Agenda && current == kUnset) {
      saved = page;
      view = View::Summary;
    }
  }

  int frame() const {
    if (view == View::Profile) return phase * kLinks + link;
    if (view == View::Agenda) return kFull + page;
    if (current == kUnset) return kSaved + (saved < 0 ? 0 : saved + 1);
    return kNow + current + 1;
  }
};

inline bool unpack(int frame, uint8_t* output, size_t size) {
  if (frame < 0 || frame >= kFrames) return false;
  const uint8_t* src = kBadgeFrames[0] + kOffsets[frame];
  const uint8_t* end = kBadgeFrames[0] + kOffsets[frame + 1];
  while (src < end) {
    uint8_t control = *src++;
    size_t n = (control & 127) + 1;
    if (n > size || size_t(end - src) < (control & 128 ? 1 : n)) return false;
    if (control & 128) memset(output, *src++, n);
    else {
      memcpy(output, src, n);
      src += n;
    }
    output += n;
    size -= n;
  }
  return size == 0;
}

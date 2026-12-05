#include <Arduino.h>
#include "BadgeFrames.h"
#include "EPD_3in97.h"

// This sketch is specific to the Waveshare ESP32-S3-ePaper-3.97 profile.
constexpr int kWheelClick = 5;
constexpr uint32_t kDebounceMs = 25;
constexpr uint32_t kHoldMs = 650;
constexpr size_t kFrameCount = sizeof(kBadgeFrames) / sizeof(kBadgeFrames[0]);
static_assert(sizeof(kBadgeFrames[0]) == EPD_3IN97_WIDTH * EPD_3IN97_HEIGHT / 8);
static_assert(kBadgeStart < kFrameCount);

size_t frame = kBadgeStart;
bool sampledDown = false;
bool stableDown = false;
bool pendingClick = false;
uint32_t sampledAt = 0;
uint32_t pressedAt = 0;

void showFrame() {
  EPD_3IN97_Init();
  EPD_3IN97_Display_Base(kBadgeFrames[frame]);
  EPD_3IN97_Sleep();
  Serial.printf("DRAW badge frame=%u/%u\n", unsigned(frame + 1), unsigned(kFrameCount));
}

void stepFrame(bool previous) {
  if (kFrameCount == 1) return;
  frame = (frame + (previous ? kFrameCount - 1 : 1)) % kFrameCount;
  showFrame();
}

void setup() {
  DEV_Module_Init();
  pinMode(kWheelClick, INPUT_PULLUP);
  sampledDown = stableDown = digitalRead(kWheelClick) == LOW;
  showFrame();
}

void loop() {
  const uint32_t now = millis();
  const bool down = digitalRead(kWheelClick) == LOW;
  if (down != sampledDown) {
    sampledDown = down;
    sampledAt = now;
  }
  if (sampledDown != stableDown && now - sampledAt >= kDebounceMs) {
    stableDown = sampledDown;
    if (stableDown) {
      pressedAt = sampledAt;
      pendingClick = true;
    } else if (pendingClick) {
      pendingClick = false;
      stepFrame(sampledAt - pressedAt >= kHoldMs);
    }
  }
  if (pendingClick && sampledDown && now - pressedAt >= kHoldMs) {
    pendingClick = false;
    stepFrame(true);
  }
  delay(10);
}

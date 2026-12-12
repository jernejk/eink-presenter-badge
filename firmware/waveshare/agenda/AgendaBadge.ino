#include <Arduino.h>
#include <Preferences.h>
#include <Wire.h>
#include <time.h>

#include "Schedule.h"
#include "EPD_3in97.h"

constexpr int kWheelUp = 4;
constexpr int kWheel = 5;
constexpr int kWheelDown = 6;
constexpr int kBoot = 0;
constexpr int kNoButton = -1;
constexpr uint32_t kButtonDebounceMs = 25;
constexpr uint32_t kWheelHoldMs = 650;
constexpr uint8_t kRtcAddress = 0x51;
constexpr uint8_t kRtcSeconds = 0x04;

Schedule schedule;
Preferences storage;
bool storageReady = false;
int lastSaved = kUnset;
int shown = -1;
uint8_t image[EPD_3IN97_WIDTH * EPD_3IN97_HEIGHT / 8];
uint32_t lastClockCheck = 0;
int stableButton = kNoButton;
int sampledButton = kNoButton;
uint32_t sampledSince = 0;
uint32_t wheelPressedAt = 0;
bool profileWheelPending = false;
char line[32];
size_t lineLength = 0;
bool lineTooLong = false;

int fromBcd(uint8_t value) {
  if ((value & 0x0f) > 9 || (value >> 4) > 9) return -1;
  return 10 * (value >> 4) + (value & 0x0f);
}

uint8_t toBcd(int value) {
  return (value / 10 << 4) | value % 10;
}

bool readClock(tm& stamp) {
  Wire.beginTransmission(kRtcAddress);
  Wire.write(kRtcSeconds);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(kRtcAddress, 7) != 7) return false;
  const uint8_t seconds = Wire.read();
  if (seconds & 0x80) return false;
  stamp.tm_sec = fromBcd(seconds & 0x7f);
  stamp.tm_min = fromBcd(Wire.read() & 0x7f);
  stamp.tm_hour = fromBcd(Wire.read() & 0x3f);
  stamp.tm_mday = fromBcd(Wire.read() & 0x3f);
  stamp.tm_wday = Wire.read() & 0x07;
  const int month = fromBcd(Wire.read() & 0x1f);
  const int year = fromBcd(Wire.read());
  stamp.tm_mon = month - 1;
  stamp.tm_year = year + 100;
  return year >= 0 && month >= 1 && month <= 12 && stamp.tm_mday >= 1 && stamp.tm_mday <= 31 &&
         stamp.tm_hour >= 0 && stamp.tm_hour < 24 && stamp.tm_min >= 0 && stamp.tm_min < 60 &&
         stamp.tm_sec >= 0 && stamp.tm_sec < 60;
}

bool setClock(const char* value) {
  char* end = nullptr;
  const auto epoch = strtoll(value, &end, 10);
  if (*end || epoch < 946684800LL || epoch >= 4102416000LL - 36000) return false;
  const time_t brisbane = epoch + 36000;
  tm stamp{};
  if (!gmtime_r(&brisbane, &stamp)) return false;
  const uint8_t registers[] = {
    toBcd(stamp.tm_sec), toBcd(stamp.tm_min), toBcd(stamp.tm_hour), toBcd(stamp.tm_mday),
    toBcd(stamp.tm_wday), toBcd(stamp.tm_mon + 1), toBcd(stamp.tm_year - 100),
  };
  Wire.beginTransmission(kRtcAddress);
  Wire.write(kRtcSeconds);
  Wire.write(registers, sizeof(registers));
  return Wire.endTransmission() == 0;
}

void readSchedule() {
  tm stamp{};
  if (!readClock(stamp)) schedule.update(0, 0);
  else schedule.update((stamp.tm_year + 1900) * 10000 + (stamp.tm_mon + 1) * 100 + stamp.tm_mday,
                       stamp.tm_hour * 60 + stamp.tm_min);
}

void refresh() {
  if (storageReady && schedule.saved != lastSaved) {
    if (storage.putInt(kSlotKey, schedule.saved)) lastSaved = schedule.saved;
    else {
      Serial.println("ERROR saving slot");
      storageReady = false;
    }
  }
  int frame = schedule.frame();
  if (frame == shown) return;
  if (!unpack(frame, image, sizeof(image))) {
    Serial.println("ERROR invalid frame");
    return;
  }
  if (schedule.view == View::Profile || shown < 0) {
    EPD_3IN97_Init();
    EPD_3IN97_Display_Base(image);
  } else {
    EPD_3IN97_Init_Fast();
    EPD_3IN97_Display_Fast_Base(image);
  }
  EPD_3IN97_Sleep();
  shown = frame;
  Serial.printf("DRAW frame=%d\n", shown);
}

void reportStatus() {
  tm stamp{};
  if (readClock(stamp)) {
    char formatted[24];
    strftime(formatted, sizeof(formatted), "%Y-%m-%d %H:%M:%S", &stamp);
    Serial.printf("BOARD clock=%s AEST\n", formatted);
  } else Serial.println("BOARD clock=unset");
  const char* page = schedule.view == View::Profile ? "profile" :
                     schedule.view == View::Summary ? "now-next" : "agenda";
  Serial.printf("BOARD view=%s link=%d phase=%d current=%d agenda=%d saved=%d frame=%d\n",
                page, schedule.link + 1, schedule.phase, schedule.current + 1, schedule.page + 1,
                schedule.saved + 1, shown);
}

void handleButton(int button) {
  if (button == kBoot) schedule.view = View::Profile;
  else if (button == kWheel) schedule.click(false);
  else if (button == kWheelUp) schedule.move(-1);
  else if (button == kWheelDown) schedule.move(1);
}

int readButton() {
  if (digitalRead(kBoot) == LOW) return kBoot;
  if (digitalRead(kWheelDown) == LOW) return kWheelDown;
  if (digitalRead(kWheelUp) == LOW) return kWheelUp;
  if (digitalRead(kWheel) == LOW) return kWheel;
  return kNoButton;
}

void pollButtons() {
  if (schedule.view != View::Profile) profileWheelPending = false;
  const uint32_t now = millis();
  const int button = readButton();
  if (button != sampledButton) {
    sampledButton = button;
    sampledSince = now;
  }
  if (sampledButton != stableButton && now - sampledSince >= kButtonDebounceMs) {
    stableButton = sampledButton;
    if (stableButton == kNoButton && profileWheelPending) {
      profileWheelPending = false;
      schedule.click(sampledSince - wheelPressedAt >= kWheelHoldMs);
      return;
    }
    profileWheelPending = stableButton == kWheel && schedule.view == View::Profile;
    if (profileWheelPending) wheelPressedAt = sampledSince;
    else if (stableButton != kNoButton) handleButton(stableButton);
  }
  if (profileWheelPending && sampledButton == kWheel && now - wheelPressedAt >= kWheelHoldMs) {
    profileWheelPending = false;
    schedule.click(true);
  }
}

void handleCommand() {
  if (strcmp(line, "STATUS") == 0) { refresh(); reportStatus(); }
  else if (strcmp(line, "NEXT") == 0) handleButton(kWheel);
  else if (strcmp(line, "PREV") == 0 && schedule.view == View::Profile) schedule.click(true);
  else if (strcmp(line, "DOWN") == 0) handleButton(kWheelDown);
  else if (strcmp(line, "UP") == 0) handleButton(kWheelUp);
  else if (strcmp(line, "BOOT") == 0) handleButton(kBoot);
  else if (strncmp(line, "CLOCK ", 6) == 0 && setClock(line + 6)) {
    readSchedule();
    refresh();
    reportStatus();
  } else Serial.println("ERROR unknown command or invalid clock");
}

void setup() {
  DEV_Module_Init();
  Wire.begin(41, 42, 100000);
  Wire.setTimeOut(40);
  for (int pin : {kWheelUp, kWheel, kWheelDown, kBoot}) pinMode(pin, INPUT_PULLUP);
  sampledButton = stableButton = readButton();

  storageReady = storage.begin("ddd-agenda", false);
  if (storageReady) {
    int slot = storage.getInt(kSlotKey, kUnset);
    if (slot >= 0 && slot < kSlots) schedule.saved = lastSaved = slot;
  }
  readSchedule();
  refresh();
}

void loop() {
  while (Serial.available()) {
    const int ch = Serial.read();
    // Ignore the five-byte heartbeat from the Mac's separate Fleet badge discovery.
    if (!lineTooLong && lineLength == 4 && ch == 'H' && memcmp(line, "EINK", 4) == 0) {
      lineLength = 0;
      continue;
    }
    if (ch == '\n') {
      line[lineLength] = '\0';
      if (lineTooLong) Serial.println("ERROR command too long");
      else if (lineLength) handleCommand();
      lineLength = 0;
      lineTooLong = false;
    } else if (ch != '\r') {
      if (lineLength < sizeof(line) - 1) line[lineLength++] = ch;
      else lineTooLong = true;
    }
  }

  pollButtons();

  if (millis() - lastClockCheck >= 1000) {
    lastClockCheck = millis();
    readSchedule();
  }
  refresh();
  delay(15);
}

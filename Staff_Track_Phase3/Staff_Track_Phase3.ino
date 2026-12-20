#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <RTClib.h>

// ==========================================
// 1. OLED CONFIGURATION
// ==========================================
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

// ==========================================
// 2. RTC CONFIGURATION
// ==========================================
RTC_DS3231 rtc;
DateTime lastValidTime(2026, 12, 21, 0, 0, 0);
bool rtcOk = false;

// ==========================================
// 3. PIN CONFIGURATION
// ==========================================
const int CHECK_IN  = 32;
const int CHECK_OUT = 33;

const int GREEN_LED = 26;
const int RED_LED   = 27;

// ==========================================
// 4. BUTTON VARIABLES
// ==========================================
int lastInReading  = HIGH;
int lastOutReading = HIGH;

int stableInState  = HIGH;
int stableOutState = HIGH;

unsigned long lastInDebounce  = 0;
unsigned long lastOutDebounce = 0;

const unsigned long DEBOUNCE_DELAY = 50;

// ==========================================
// 5. SYSTEM VARIABLES
// ==========================================
bool checkInMode = true;
unsigned long lastDisplayUpdate = 0;
bool rtcPowerWarning = false;

void updateLEDs();
void checkButtons();
void updateDisplay();
DateTime readSafeTime();

// ==========================================
// 6. SETUP
// ==========================================
void setup() {
  Serial.begin(115200);

  Wire.begin(21, 22);
  Wire.setClock(400000);

  pinMode(CHECK_IN, INPUT_PULLUP);
  pinMode(CHECK_OUT, INPUT_PULLUP);

  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);

  checkInMode = true;
  updateLEDs();

  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED NOT FOUND");
    while (true) {
      delay(1000);
    }
  }

  if (!rtc.begin()) {
    Serial.println("RTC NOT FOUND");
    display.clearDisplay();
    display.setTextSize(1);
    display.setTextColor(SSD1306_WHITE);
    display.setCursor(0, 20);
    display.println("RTC NOT FOUND");
    display.display();
    while (true) {
      delay(1000);
    }
  }

  rtcOk = true;

  // TIME IS LOCKED: never call rtc.adjust() here.
  if (rtc.lostPower()) {
    rtcPowerWarning = true;
    Serial.println("WARNING: RTC LOST POWER - replace CR2032 and re-run Code 1");
  }

  lastValidTime = readSafeTime();
  Serial.println("STAFF_TRACK READY (TIME LOCKED)");
  updateDisplay();
}

// ==========================================
// 7. MAIN LOOP
// ==========================================
void loop() {
  checkButtons();

  if (millis() - lastDisplayUpdate >= 250) {
    lastDisplayUpdate = millis();
    updateDisplay();
  }
}

// ==========================================
// 8. SAFE RTC READ
// ==========================================
DateTime readSafeTime() {
  if (!rtcOk) {
    return lastValidTime;
  }

  DateTime candidate = rtc.now();
  if (candidate.year() >= 2020 && candidate.year() <= 2099 &&
      candidate.month() >= 1 && candidate.month() <= 12 &&
      candidate.day() >= 1 && candidate.day() <= 31 &&
      candidate.hour() < 24 && candidate.minute() < 60 && candidate.second() < 60) {
    lastValidTime = candidate;
  } else {
    Serial.println("RTC READ GLITCH - keeping last valid time");
  }
  return lastValidTime;
}

// ==========================================
// 9. BUTTON DETECTION
// ==========================================
void checkButtons() {
  unsigned long nowMs = millis();

  int inReading  = digitalRead(CHECK_IN);
  int outReading = digitalRead(CHECK_OUT);

  if (inReading != lastInReading) {
    lastInDebounce = nowMs;
  }
  if ((nowMs - lastInDebounce) > DEBOUNCE_DELAY) {
    if (inReading != stableInState) {
      stableInState = inReading;
      if (stableInState == LOW) {
        checkInMode = true;
        updateLEDs();
        Serial.println("MODE: CHECK IN");
      }
    }
  }
  lastInReading = inReading;

  if (outReading != lastOutReading) {
    lastOutDebounce = nowMs;
  }
  if ((nowMs - lastOutDebounce) > DEBOUNCE_DELAY) {
    if (outReading != stableOutState) {
      stableOutState = outReading;
      if (stableOutState == LOW) {
        checkInMode = false;
        updateLEDs();
        Serial.println("MODE: CHECK OUT");
      }
    }
  }
  lastOutReading = outReading;
}

// ==========================================
// 10. LED CONTROL
// ==========================================
void updateLEDs() {
  if (checkInMode) {
    digitalWrite(GREEN_LED, HIGH);
    digitalWrite(RED_LED, LOW);
  } else {
    digitalWrite(GREEN_LED, LOW);
    digitalWrite(RED_LED, HIGH);
  }
}

// ==========================================
// 11. OLED DISPLAY
// ==========================================
void updateDisplay() {
  DateTime now = readSafeTime();

  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);

  // Header
  display.setTextSize(1);
  display.setCursor(25, 0);
  display.print("STAFF_TRACK");
  if (rtcPowerWarning) {
    display.setCursor(104, 0);
    display.print("BAT!");
  }

  display.drawLine(0, 11, 127, 11, SSD1306_WHITE);

  // Date
  display.setCursor(15, 16);
  if (now.day() < 10) display.print("0");
  display.print(now.day());
  display.print("/");
  if (now.month() < 10) display.print("0");
  display.print(now.month());
  display.print("/");
  display.print(now.year());

  // Time (12-hour + AM/PM)
  int hour24 = now.hour();
  int hour12 = hour24 % 12;
  if (hour12 == 0) hour12 = 12;

  display.setTextSize(2);
  display.setCursor(4, 29);
  if (hour12 < 10) display.print("0");
  display.print(hour12);
  display.print(":");
  if (now.minute() < 10) display.print("0");
  display.print(now.minute());
  display.print(":");
  if (now.second() < 10) display.print("0");
  display.print(now.second());

  display.setTextSize(1);
  display.setCursor(106, 36);
  display.print(hour24 >= 12 ? "PM" : "AM");

  // Mode
  display.drawLine(0, 50, 127, 50, SSD1306_WHITE);
  display.setCursor(0, 54);
  display.print(checkInMode ? "MODE: CHECK IN" : "MODE: CHECK OUT");

  display.display();
}

#include <Wire.h>
#include <RTClib.h>

RTC_DS3231 rtc;

// Edit to your exact current time (24-hour format for hour)
#define RTC_SET_YEAR   2026
#define RTC_SET_MONTH  12
#define RTC_SET_DAY    21
#define RTC_SET_HOUR   1
#define RTC_SET_MINUTE 10
#define RTC_SET_SECOND 0

void setup() {
  Serial.begin(115200);
  delay(1000);

  Wire.begin(21, 22);

  if (!rtc.begin()) {
    Serial.println("RTC NOT FOUND");
    while (true);
  }

  rtc.adjust(DateTime(
    RTC_SET_YEAR,
    RTC_SET_MONTH,
    RTC_SET_DAY,
    RTC_SET_HOUR,
    RTC_SET_MINUTE,
    RTC_SET_SECOND
  ));

  DateTime now = rtc.now();
  Serial.print("RTC LOCKED TO: ");
  Serial.println(now.timestamp());
}

void loop() {
}

#include <SPI.h>
#include <SD.h>

#define SD_CS 13

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("STAFF_TRACK FINAL STORAGE TEST");

  SPI.begin(18, 19, 23, SD_CS);

  if (!SD.begin(SD_CS, SPI)) {
    Serial.println("SD INITIALIZATION FAILED");
    return;
  }

  File file = SD.open("/attendance_queue.jsonl", FILE_APPEND);

  if (!file) {
    Serial.println("FILE OPEN FAILED");
    return;
  }

  // Append three test records
  for (int i = 1; i <= 3; i++) {
    file.print("{\"staff_id\":\"T00");
    file.print(i);
    file.println("\",\"event_type\":\"IN\",\"test\":true}");
  }

  file.flush();
  file.close();

  Serial.println("3 NEW RECORDS WRITTEN");

  // Read all records
  file = SD.open("/attendance_queue.jsonl", FILE_READ);

  if (!file) {
    Serial.println("FILE READ FAILED");
    return;
  }

  int count = 0;

  Serial.println("--- STORED RECORDS ---");

  while (file.available()) {
    String line = file.readStringUntil('\n');

    if (line.length() > 0) {
      Serial.println(line);
      count++;
    }
  }

  file.close();

  Serial.print("TOTAL RECORDS: ");
  Serial.println(count);

  Serial.println("--- TEST COMPLETE ---");
}

void loop() {
}

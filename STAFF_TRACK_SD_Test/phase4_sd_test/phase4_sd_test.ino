/*
  StaffPulse - PHASE 4: microSD card test
  Serial Monitor (115200, Newline) - type one letter and press Enter:
    w = write one test line
    r = read and print the whole file
    d = delete the test file (start clean)
*/
#include <SPI.h>
#include <SD.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SD_CS 13
Adafruit_SSD1306 display(128, 64, &Wire, -1);   // if your OLED is 128x32, change 64 to 32

const char* TEST_FILE = "/attendance_queue.jsonl";
bool sdOk = false;
unsigned long lastTry = 0;

void showMsg(String big, String small = "") {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(big.length() <= 10 ? 2 : 1);
  display.setCursor(0, 0);
  display.println(big);
  display.setTextSize(1);
  display.setCursor(0, 40);
  display.println(small);
  display.display();
}

bool startSD() {
  SD.end();
  if (!SD.begin(SD_CS)) return false;
  if (SD.cardType() == CARD_NONE) return false;
  return true;
}

int countLines() {
  File f = SD.open(TEST_FILE);
  if (!f) return 0;
  int n = 0;
  while (f.available()) {
    String s = f.readStringUntil('\n');
    s.trim();
    if (s.length() > 0) n++;
  }
  f.close();
  return n;
}

void writeLine() {
  int n = countLines() + 1;
  String line = "{\"test_line\":" + String(n) + ",\"ms\":" + String(millis()) + "}";
  File f = SD.open(TEST_FILE, FILE_APPEND);   // APPEND = add to the end, never erase
  if (!f) {
    Serial.println("Could not open file. Card removed?");
    sdOk = false;
    showMsg("STORAGE ERROR", "Check SD card");
    return;
  }
  f.println(line);
  f.flush();
  f.close();
  Serial.println("Saved: " + line);
  showMsg("SAVED", "Line number " + String(n));
}

void readAll() {
  File f = SD.open(TEST_FILE);
  if (!f) { Serial.println("File not found (empty card)."); return; }
  Serial.println("---- file contents ----");
  while (f.available()) Serial.write(f.read());
  Serial.println("---- end ----");
  f.close();
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  showMsg("Phase 4", "SD card test");
  delay(1000);
  sdOk = startSD();
  if (sdOk) {
    showMsg("SD OK", "Type w, r or d");
    Serial.println("SD card OK. Type w (write), r (read), d (delete file).");
  } else {
    showMsg("STORAGE ERROR", "Check SD card");
    Serial.println("SD card NOT found.");
  }
}

void loop() {
  if (!sdOk) {                                   // keep trying every 3 seconds
    if (millis() - lastTry > 3000) {
      lastTry = millis();
      sdOk = startSD();
      if (sdOk) { showMsg("SD OK", "Type w, r or d"); Serial.println("SD card found."); }
      else showMsg("STORAGE ERROR", "Check SD card");
    }
    return;
  }
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'w') writeLine();
    else if (c == 'r') readAll();
    else if (c == 'd') { SD.remove(TEST_FILE); Serial.println("File deleted."); showMsg("DELETED", "Start clean"); }
  }
}
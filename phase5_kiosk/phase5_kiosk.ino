#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <RTClib.h>

// ==========================================
// 1. PIN CONFIGURATION
// ==========================================

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1

#define IN_BUTTON 32
#define OUT_BUTTON 33

#define GREEN_LED 26
#define RED_LED 27

#define SD_CS 13

// ==========================================
// 2. OBJECTS
// ==========================================

Adafruit_SSD1306 display(
  SCREEN_WIDTH,
  SCREEN_HEIGHT,
  &Wire,
  OLED_RESET
);

RTC_DS3231 rtc;

// ==========================================
// 3. VARIABLES
// ==========================================

const char* FILE_NAME = "/staffpulse.jsonl";

bool sdReady = false;
bool rtcReady = false;
bool clockValid = false;

bool staffInside[4] = {false, false, false, false};

unsigned long lastEventTime[4] = {0, 0, 0, 0};

const unsigned long TOO_SOON_MS = 5000;
const unsigned long IDLE_TIMEOUT = 15000;
const unsigned long BUTTON_DEBOUNCE = 50;

unsigned long lastActivity = 0;
unsigned long lastSDCheck = 0;

int selectedMode = 0;

int totalEvents = 0;
int sequenceNumber = 0;

String staffIDs[4] = {
  "",
  "T001",
  "T002",
  "T003"
};

// ==========================================
// 4. OLED FUNCTIONS
// ==========================================

void showMessage(String line1, String line2 = "") {

  display.clearDisplay();

  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 15);
  display.println(line1);

  display.setCursor(0, 35);
  display.println(line2);

  display.display();
}


void showClock() {

  if (!rtcReady || !clockValid) {
    showMessage("CLOCK NEEDS", "ADMIN CHECK");
    return;
  }

  DateTime now = rtc.now();

  display.clearDisplay();

  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 5);

  display.print(now.day());
  display.print("/");
  display.print(now.month());
  display.print("/");
  display.println(now.year());

  display.setTextSize(2);

  display.setCursor(5, 23);

  if (now.hour() < 10) display.print("0");
  display.print(now.hour());

  display.print(":");

  if (now.minute() < 10) display.print("0");
  display.print(now.minute());

  display.print(":");

  if (now.second() < 10) display.print("0");
  display.print(now.second());

  display.setTextSize(1);

  display.setCursor(0, 52);
  display.println("Press IN or OUT");

  display.display();
}

// ==========================================
// 5. LED FUNCTIONS
// ==========================================

void greenBlink() {

  digitalWrite(GREEN_LED, HIGH);
  delay(300);
  digitalWrite(GREEN_LED, LOW);
}


void redBlink() {

  digitalWrite(RED_LED, HIGH);
  delay(300);
  digitalWrite(RED_LED, LOW);
}

// ==========================================
// 6. SD CARD FUNCTIONS
// ==========================================

bool initializeSD() {

  if (!SD.begin(SD_CS)) {
    return false;
  }

  if (SD.cardType() == CARD_NONE) {
    return false;
  }

  return true;
}


void checkSD() {

  if (millis() - lastSDCheck < 3000) {
    return;
  }

  lastSDCheck = millis();

  if (!sdReady) {

    sdReady = initializeSD();

    if (sdReady) {
      loadAttendance();
      showMessage("STORAGE READY", "StaffPulse");
      delay(1000);
    }
  }
}

// ==========================================
// 7. JSON READING FUNCTIONS
// ==========================================

String getJSONValue(String line, String key) {

  String search = "\"" + key + "\":\"";

  int start = line.indexOf(search);

  if (start == -1) {
    return "";
  }

  start += search.length();

  int finish = line.indexOf("\"", start);

  if (finish == -1) {
    return "";
  }

  return line.substring(start, finish);
}

// ==========================================
// 8. LOAD PREVIOUS ATTENDANCE
// ==========================================

void loadAttendance() {

  totalEvents = 0;
  sequenceNumber = 0;

  for (int i = 1; i <= 3; i++) {
    staffInside[i] = false;
  }

  File file = SD.open(FILE_NAME, FILE_READ);

  if (!file) {

    File newFile = SD.open(FILE_NAME, FILE_WRITE);

    if (newFile) {
      newFile.close();
    }

    return;
  }

  while (file.available()) {

    String line = file.readStringUntil('\n');

    String staff = getJSONValue(line, "staff_id");
    String type = getJSONValue(line, "event_type");

    if (staff == "" || type == "") {
      continue;
    }

    int id = 0;

    if (staff == "T001") id = 1;
    if (staff == "T002") id = 2;
    if (staff == "T003") id = 3;

    if (id == 0) continue;

    totalEvents++;

    int seqStart = line.indexOf("\"sequence_no\":");

    if (seqStart != -1) {

      seqStart += 14;

      int seqEnd = line.indexOf(",", seqStart);

      if (seqEnd != -1) {

        int seq = line.substring(seqStart, seqEnd).toInt();

        if (seq > sequenceNumber) {
          sequenceNumber = seq;
        }
      }
    }

    if (type == "IN") {
      staffInside[id] = true;
    }

    if (type == "OUT") {
      staffInside[id] = false;
    }
  }

  file.close();
}

// ==========================================
// 9. CLEAR OLD ATTENDANCE DATA
// ==========================================

bool clearAttendance() {

  if (!sdReady) {

    Serial.println("CLEAR FAILED: SD NOT READY");
    return false;
  }

  // Delete previous attendance file

  if (SD.exists(FILE_NAME)) {

    if (!SD.remove(FILE_NAME)) {

      Serial.println("CLEAR FAILED: DELETE ERROR");
      return false;
    }
  }

  // Create a fresh empty file

  File newFile = SD.open(FILE_NAME, FILE_WRITE);

  if (!newFile) {

    sdReady = false;

    Serial.println("CLEAR FAILED: FILE CREATION ERROR");
    return false;
  }

  newFile.close();

  // Reset event counters

  totalEvents = 0;
  sequenceNumber = 0;

  // Reset staff attendance status

  for (int i = 1; i <= 3; i++) {

    staffInside[i] = false;
    lastEventTime[i] = 0;
  }

  Serial.println("---------------------");
  Serial.println("ATTENDANCE DATA CLEARED");
  Serial.println("TOTAL EVENTS: 0");
  Serial.println("SEQUENCE: 0");
  Serial.println("T001: OUTSIDE");
  Serial.println("T002: OUTSIDE");
  Serial.println("T003: OUTSIDE");
  Serial.println("RTC: UNCHANGED");
  Serial.println("---------------------");

  showMessage("DATA CLEARED", "SYSTEM RESET");
  delay(1500);

  return true;
}

// ==========================================
// 10. SAVE ATTENDANCE TO SD
// ==========================================

bool saveAttendance(int id, String type) {

  if (!sdReady) {
    return false;
  }

  DateTime now = rtc.now();

  char timestamp[30];

  snprintf(
    timestamp,
    sizeof(timestamp),
    "%04d-%02d-%02dT%02d:%02d:%02d+05:30",
    now.year(),
    now.month(),
    now.day(),
    now.hour(),
    now.minute(),
    now.second()
  );

  int nextSequence = sequenceNumber + 1;

  char eventID[30];

  snprintf(
    eventID,
    sizeof(eventID),
    "KIOSK01-%06d",
    nextSequence
  );

  String record = "{";

  record += "\"event_id\":\"";
  record += eventID;

  record += "\",\"sequence_no\":";
  record += String(nextSequence);

  record += ",\"staff_id\":\"";
  record += staffIDs[id];

  record += "\",\"event_type\":\"";
  record += type;

  record += "\",\"timestamp_local\":\"";
  record += timestamp;

  record += "\",\"device_id\":\"KIOSK-01\"";

  record += ",\"sync_status\":\"PENDING\"";

  record += "}\n";

  File file = SD.open(FILE_NAME, FILE_APPEND);

  if (!file) {
    sdReady = false;
    return false;
  }

  size_t written = file.print(record);

  file.flush();
  file.close();

  if (written != record.length()) {
    sdReady = false;
    return false;
  }

  sequenceNumber = nextSequence;
  totalEvents++;

  return true;
}

// ==========================================
// 10A. SEND ATTENDANCE TO LAPTOP
// ==========================================

void sendAttendanceForSync() {

  if (!sdReady) {
    Serial.println("SYNC_ERROR: SD NOT READY");
    return;
  }

  File file = SD.open(FILE_NAME, FILE_READ);

  if (!file) {
    Serial.println("SYNC_ERROR: FILE OPEN FAILED");
    return;
  }

  Serial.println("SYNC_BEGIN");

  while (file.available()) {

    String line = file.readStringUntil('\n');
    line.trim();

    if (line.length() > 0) {
      Serial.print("EVENT:");
      Serial.println(line);
    }
  }

  file.close();

  Serial.println("SYNC_END");
}

// ==========================================
// 11. SERIAL MOCK FINGERPRINT
// ==========================================

int scanFingerId() {

  showMessage("READY TO SCAN", "Type ID: 1 / 2 / 3");

  unsigned long start = millis();

  String input = "";

  while (millis() - start < IDLE_TIMEOUT) {

    checkSD();

    if (!sdReady) {
      return -1;
    }

    if (Serial.available()) {

      char c = Serial.read();

      if (c == '\n' || c == '\r') {

        if (input.length() > 0) {
          return input.toInt();
        }

      } else {

        if (isDigit(c)) {
          input += c;
        }
      }
    }

    delay(10);
  }

  return 0;
}

// ==========================================
// 12. ATTENDANCE PROCESSING
// ==========================================

void processAttendance(int id) {

  if (id == 0) {

    showMessage("SCAN TIMEOUT", "Try again");
    delay(1500);

    return;
  }

  if (id == 99 || id < 1 || id > 3) {

    showMessage("NOT RECOGNISED", "Try again");

    redBlink();

    delay(1500);

    return;
  }

  // TOO SOON CHECK

  if (
    lastEventTime[id] != 0 &&
    millis() - lastEventTime[id] < TOO_SOON_MS
  ) {

    showMessage("TOO SOON", staffIDs[id]);

    redBlink();

    delay(1500);

    return;
  }

  // CHECK IN

  if (selectedMode == 1) {

    if (staffInside[id]) {

      showMessage("ALREADY IN", staffIDs[id]);

      redBlink();

      delay(1500);

      return;
    }

    if (!saveAttendance(id, "IN")) {

      showMessage("STORAGE ERROR");
      return;
    }

    staffInside[id] = true;

    lastEventTime[id] = millis();

    showMessage(staffIDs[id] + " IN", "SAVED SUCCESSFULLY");

    greenBlink();

    delay(1500);
  }

  // CHECK OUT

  else if (selectedMode == 2) {

    if (!staffInside[id]) {

      showMessage("NO IN FOUND", staffIDs[id]);

      redBlink();

      delay(1500);

      return;
    }

    if (!saveAttendance(id, "OUT")) {

      showMessage("STORAGE ERROR");
      return;
    }

    staffInside[id] = false;

    lastEventTime[id] = millis();

    showMessage(staffIDs[id] + " OUT", "SAVED SUCCESSFULLY");

    greenBlink();

    delay(1500);
  }
}

// ==========================================
// 13. TIME SETTING THROUGH SERIAL
// ==========================================

void setClock(String command) {

  int year, month, day;
  int hour, minute, second;

  int result = sscanf(
    command.c_str(),
    "SETTIME %d-%d-%d %d:%d:%d",
    &year,
    &month,
    &day,
    &hour,
    &minute,
    &second
  );

  if (result != 6) {

    Serial.println("INVALID FORMAT");
    return;
  }

  if (
    year < 2024 || year > 2099 ||
    month < 1 || month > 12 ||
    day < 1 || day > 31 ||
    hour < 0 || hour > 23 ||
    minute < 0 || minute > 59 ||
    second < 0 || second > 59
  ) {

    Serial.println("INVALID DATE/TIME");
    return;
  }

  rtc.adjust(
    DateTime(year, month, day, hour, minute, second)
  );

  clockValid = true;

  Serial.println("CLOCK UPDATED");

  showMessage("CLOCK UPDATED", "TIME SET SUCCESS");
  delay(1500);
}

// ==========================================
// 14. SERIAL COMMANDS
// ==========================================

void checkSerialCommands() {

  if (!Serial.available()) return;

  String command = Serial.readStringUntil('\n');

  command.trim();

  if (command.startsWith("SETTIME")) {

    setClock(command);
  }

  else if (command == "CLEAR") {

    clearAttendance();
  }

  else if (command == "SYNC") {

    sendAttendanceForSync();
  }

  else if (command == "STATUS") {

    Serial.println("---------------------");

    Serial.print("SD STATUS: ");
    Serial.println(sdReady ? "READY" : "ERROR");

    Serial.print("RTC STATUS: ");
    Serial.println(clockValid ? "READY" : "CHECK REQUIRED");

    Serial.print("TOTAL EVENTS: ");
    Serial.println(totalEvents);

    Serial.print("SEQUENCE: ");
    Serial.println(sequenceNumber);

    Serial.print("T001: ");
    Serial.println(staffInside[1] ? "INSIDE" : "OUTSIDE");

    Serial.print("T002: ");
    Serial.println(staffInside[2] ? "INSIDE" : "OUTSIDE");

    Serial.print("T003: ");
    Serial.println(staffInside[3] ? "INSIDE" : "OUTSIDE");

    Serial.println("---------------------");
  }
}

// ==========================================
// 15. BUTTON FUNCTIONS
// ==========================================

bool buttonPressed(int pin) {

  if (digitalRead(pin) == LOW) {

    delay(BUTTON_DEBOUNCE);

    if (digitalRead(pin) == LOW) {

      while (digitalRead(pin) == LOW) {
        delay(5);
      }

      return true;
    }
  }

  return false;
}

// ==========================================
// 16. SETUP
// ==========================================

void setup() {

  Serial.begin(115200);
  Serial.setTimeout(100);

  Wire.begin(21, 22);

  pinMode(IN_BUTTON, INPUT_PULLUP);
  pinMode(OUT_BUTTON, INPUT_PULLUP);

  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);

  digitalWrite(GREEN_LED, LOW);
  digitalWrite(RED_LED, LOW);

  // OLED

  if (!display.begin(
    SSD1306_SWITCHCAPVCC,
    0x3C
  )) {

    Serial.println("OLED ERROR");

    while (true) {
      delay(1000);
    }
  }

  showMessage("STAFFPULSE", "Starting...");

  // RTC

  rtcReady = rtc.begin();

  if (rtcReady) {

    clockValid = !rtc.lostPower();

    DateTime now = rtc.now();

    if (
      now.year() < 2024 ||
      now.year() > 2099
    ) {
      clockValid = false;
    }
  }

  // SD CARD

  sdReady = initializeSD();

  if (sdReady) {
    loadAttendance();
  }

  Serial.println();
  Serial.println("STAFFPULSE STARTED");
  Serial.println("Type STATUS");
  Serial.println("Type CLEAR to erase attendance data");
  Serial.println("Type SETTIME YYYY-MM-DD HH:MM:SS");

  if (!sdReady) {

    showMessage("STORAGE ERROR", "Check SD Card");
  }

  else if (!clockValid) {

    showMessage("CLOCK NEEDS", "ADMIN CHECK");
  }

  else {

    showMessage("STAFFPULSE", "SYSTEM READY");
  }

  delay(1500);

  lastActivity = millis();
}

// ==========================================
// 17. MAIN LOOP
// ==========================================

void loop() {

  checkSD();

  checkSerialCommands();

  // STORAGE SAFETY

  if (!sdReady) {

    showMessage("STORAGE ERROR", "Check SD Card");

    delay(100);

    return;
  }

  // CLOCK SAFETY

  if (!rtcReady || !clockValid) {

    showMessage("CLOCK NEEDS", "ADMIN CHECK");

    delay(200);

    return;
  }

  // ACTIVE SCAN MODE

  if (selectedMode != 0) {

    if (millis() - lastActivity > IDLE_TIMEOUT) {

      selectedMode = 0;

      showClock();

      return;
    }

    return;
  }

  // NORMAL CLOCK SCREEN

  showClock();

  // CHECK IN BUTTON

  if (buttonPressed(IN_BUTTON)) {

    selectedMode = 1;

    lastActivity = millis();

    showMessage("READY: IN", "Enter ID in Serial");

    int id = scanFingerId();

    if (id != -1) {
      processAttendance(id);
    }

    selectedMode = 0;

    lastActivity = millis();

    return;
  }

  // CHECK OUT BUTTON

  if (buttonPressed(OUT_BUTTON)) {

    selectedMode = 2;

    lastActivity = millis();

    showMessage("READY: OUT", "Enter ID in Serial");

    int id = scanFingerId();

    if (id != -1) {
      processAttendance(id);
    }

    selectedMode = 0;

    lastActivity = millis();

    return;
  }

  delay(100);
}
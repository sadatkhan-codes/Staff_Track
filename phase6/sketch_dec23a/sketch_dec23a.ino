
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <RTClib.h>
#include <Adafruit_Fingerprint.h>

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

#define FINGER_RX 16
#define FINGER_TX 17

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

HardwareSerial FingerSerial(2);
Adafruit_Fingerprint finger(&FingerSerial);

// ==========================================
// 3. CONFIGURATION AND VARIABLES
// ==========================================

const char* FILE_NAME = "/staffpulse.jsonl";
const char* MAP_FILE = "/staffmap.csv";

const int MAX_STAFF = 20;

bool sdReady = false;
bool rtcReady = false;
bool clockValid = false;
bool fingerReady = false;

bool staffInside[MAX_STAFF + 1] = {false};

unsigned long lastEventTime[MAX_STAFF + 1] = {0};

const unsigned long TOO_SOON_MS = 5000;
const unsigned long IDLE_TIMEOUT = 15000;
const unsigned long BUTTON_DEBOUNCE = 50;

unsigned long lastActivity = 0;
unsigned long lastSDCheck = 0;
unsigned long diagnosticTimer = 0;

int selectedMode = 0;

int totalEvents = 0;
int sequenceNumber = 0;

String staffIDs[MAX_STAFF + 1];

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

void testLEDs() {

  Serial.println("[LED] Starting LED test");

  showMessage("LED TEST", "GREEN");
  greenBlink();

  delay(500);

  showMessage("LED TEST", "RED");
  redBlink();

  delay(500);

  Serial.println("[LED] Tests completed");

  showMessage("LED TEST", "COMPLETED");
  delay(1000);
}

// ==========================================
// 6. STAFF MAPPING
// ==========================================

bool validStaffID(String id) {

  if (id.length() < 2 || id.length() > 15) {
    return false;
  }

  for (int i = 0; i < id.length(); i++) {

    char c = id.charAt(i);

    if (
      !isAlphaNumeric(c) &&
      c != '_' &&
      c != '-'
    ) {
      return false;
    }
  }

  return true;
}

int findStaffSlot(String staffID) {

  for (int i = 1; i <= MAX_STAFF; i++) {

    if (staffIDs[i] == staffID) {
      return i;
    }
  }

  return 0;
}

void loadStaffMap() {

  for (int i = 1; i <= MAX_STAFF; i++) {
    staffIDs[i] = "";
  }

  File file = SD.open(MAP_FILE, FILE_READ);

  // First installation: create the original mappings.
  if (!file) {

    staffIDs[1] = "T001";
    staffIDs[2] = "T002";
    staffIDs[3] = "T003";

    File newFile = SD.open(MAP_FILE, FILE_WRITE);

    if (newFile) {

      newFile.println("1,T001");
      newFile.println("2,T002");
      newFile.println("3,T003");

      newFile.flush();
      newFile.close();

      Serial.println("[MAP] Default mappings created");

    } else {

      Serial.println("[MAP ERROR] Cannot create mapping file");
    }

    return;
  }

  // Mapping file is append-only.
  // The latest entry for a slot is authoritative.

  while (file.available()) {

    String line = file.readStringUntil('\n');
    line.trim();

    int comma = line.indexOf(',');

    if (comma == -1) continue;

    int slot = line.substring(0, comma).toInt();

    String staffID = line.substring(comma + 1);
    staffID.trim();

    if (
      slot >= 1 &&
      slot <= MAX_STAFF &&
      validStaffID(staffID)
    ) {
      staffIDs[slot] = staffID;
    }
  }

  file.close();

  // Reject duplicate staff mappings.
  for (int i = 1; i <= MAX_STAFF; i++) {

    if (staffIDs[i] == "") continue;

    for (int j = i + 1; j <= MAX_STAFF; j++) {

      if (staffIDs[i] == staffIDs[j]) {

        Serial.print("[MAP WARNING] Duplicate staff ID: ");
        Serial.println(staffIDs[i]);

        staffIDs[j] = "";
      }
    }
  }

  Serial.println("[MAP] Loaded");
}

bool saveStaffMapping(int slot, String staffID) {

  if (
    slot < 1 ||
    slot > MAX_STAFF ||
    !validStaffID(staffID)
  ) {
    return false;
  }

  int existingSlot = findStaffSlot(staffID);

  if (existingSlot != 0 && existingSlot != slot) {

    Serial.println("[MAP ERROR] Staff ID already assigned");

    return false;
  }

  File file = SD.open(MAP_FILE, FILE_APPEND);

  if (!file) {

    Serial.println("[MAP ERROR] Cannot open mapping file");

    return false;
  }

  String record = String(slot) + "," + staffID + "\n";

  size_t written = file.print(record);

  file.flush();
  file.close();

  if (written != record.length()) {

    Serial.println("[MAP ERROR] Mapping write incomplete");

    return false;
  }

  staffIDs[slot] = staffID;

  Serial.print("[MAP] Slot ");
  Serial.print(slot);
  Serial.print(" assigned to ");
  Serial.println(staffID);

  return true;
}

// ==========================================
// 7. SD CARD FUNCTIONS
// ==========================================

bool initializeSD() {

  Serial.println("[SD] Initializing");

  if (!SD.begin(SD_CS)) {

    Serial.println("[SD ERROR] Initialization failed");

    return false;
  }

  if (SD.cardType() == CARD_NONE) {

    Serial.println("[SD ERROR] No card detected");

    return false;
  }

  Serial.println("[SD OK] Ready");

  return true;
}

void checkSD() {

  if (millis() - lastSDCheck < 3000) {
    return;
  }

  lastSDCheck = millis();

  if (!sdReady) {

    Serial.println("[SD] Retrying");

    sdReady = initializeSD();

    if (sdReady) {

      loadStaffMap();
      loadAttendance();

      showMessage("STORAGE READY", "STAFF_TRACK");

      delay(1000);
    }
  }
}

// ==========================================
// 8. JSON READING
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
// 9. LOAD PREVIOUS ATTENDANCE
// ==========================================

void loadAttendance() {

  totalEvents = 0;
  sequenceNumber = 0;

  for (int i = 1; i <= MAX_STAFF; i++) {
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

    // Restore sequence number even if a staff
    // mapping is currently unavailable.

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

    if (staff == "" || type == "") {
      continue;
    }

    int slot = findStaffSlot(staff);

    if (slot == 0) {
      continue;
    }

    totalEvents++;

    if (type == "IN") {
      staffInside[slot] = true;
    }

    else if (type == "OUT") {
      staffInside[slot] = false;
    }
  }

  file.close();

  Serial.print("[SD] Events loaded: ");
  Serial.println(totalEvents);

  Serial.print("[SD] Sequence: ");
  Serial.println(sequenceNumber);
}

// ==========================================
// 10. CLEAR COMMAND - DISABLED
// ==========================================

void clearAttendance() {

  if (!sdReady) {
    Serial.println("RESET FAILED: SD NOT READY");
    return;
  }

  if (SD.exists(FILE_NAME)) {
    if (!SD.remove(FILE_NAME)) {
      Serial.println("RESET FAILED: FILE DELETE ERROR");
      return;
    }
  }

  File newFile = SD.open(FILE_NAME, FILE_WRITE);

  if (!newFile) {
    Serial.println("RESET FAILED: FILE CREATE ERROR");
    sdReady = false;
    return;
  }

  newFile.flush();
  newFile.close();

  totalEvents = 0;
  sequenceNumber = 0;

  for (int i = 1; i <= 3; i++) {
    staffInside[i] = false;
    lastEventTime[i] = 0;
  }

  Serial.println("RESET SUCCESS");
  Serial.println("SD ATTENDANCE: EMPTY");
  Serial.println("EVENT COUNT: 0");
  Serial.println("SEQUENCE: 0");
}

// ==========================================
// 11. SAVE ATTENDANCE
// ==========================================

bool saveAttendance(int slot, String type) {

  if (
    !sdReady ||
    !rtcReady ||
    !clockValid ||
    slot < 1 ||
    slot > MAX_STAFF ||
    staffIDs[slot] == ""
  ) {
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
  record += staffIDs[slot];

  record += "\",\"event_type\":\"";
  record += type;

  record += "\",\"timestamp_local\":\"";
  record += timestamp;

  record += "\",\"device_id\":\"KIOSK-01\"";

  record += ",\"sync_status\":\"PENDING\"";

  record += "}\n";

  File file = SD.open(FILE_NAME, FILE_APPEND);

  if (!file) {

    Serial.println("[ERROR] SD file open failed");

    sdReady = false;

    return false;
  }

  size_t written = file.print(record);

  file.flush();
  file.close();

  if (written != record.length()) {

    Serial.println("[ERROR] SD write incomplete");

    sdReady = false;

    return false;
  }

  sequenceNumber = nextSequence;
  totalEvents++;

  Serial.print("[SAVED] ");
  Serial.println(record);

  return true;
}

// ==========================================
// 12. USB SYNCHRONISATION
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
// 13. FINGERPRINT INITIALIZATION
// ==========================================

void initializeFingerprint() {

  Serial.println("[FINGER] Initializing R307S");

  FingerSerial.begin(
    57600,
    SERIAL_8N1,
    FINGER_RX,
    FINGER_TX
  );

  delay(500);

  finger.begin(57600);

  if (finger.verifyPassword()) {

    fingerReady = true;

    Serial.println("[FINGER OK] R307S connected");

    if (finger.getParameters() == FINGERPRINT_OK) {

      Serial.print("[FINGER] Capacity: ");
      Serial.println(finger.capacity);
    }

    if (finger.getTemplateCount() == FINGERPRINT_OK) {

      Serial.print("[FINGER] Stored templates: ");
      Serial.println(finger.templateCount);
    }

  } else {

    fingerReady = false;

    Serial.println("[FINGER ERROR] Sensor not detected");
  }
}

// ==========================================
// 14. WAIT FOR FINGER
// ==========================================

bool waitForFingerImage(unsigned long timeoutMs) {

  unsigned long start = millis();

  while (millis() - start < timeoutMs) {

    uint8_t result = finger.getImage();

    if (result == FINGERPRINT_OK) {
      return true;
    }

    if (result != FINGERPRINT_NOFINGER) {

      Serial.print("[FINGER] Capture code: ");
      Serial.println(result);
    }

    delay(100);
  }

  return false;
}

void waitForFingerRemoval() {

  showMessage("REMOVE FINGER", "Please wait");

  while (true) {

    uint8_t result = finger.getImage();

    if (result == FINGERPRINT_NOFINGER) {
      break;
    }

    delay(100);
  }

  delay(500);
}

// ==========================================
// 15. FINGERPRINT ENROLLMENT
// ==========================================

void enrollFingerprint(int slot, String staffID) {

  if (!sdReady || !fingerReady) {

    Serial.println("[ENROLL ERROR] SD or sensor unavailable");

    return;
  }

  if (
    slot < 1 ||
    slot > MAX_STAFF ||
    !validStaffID(staffID)
  ) {

    Serial.println("[ENROLL ERROR] Invalid slot or staff ID");

    return;
  }

  if (
    staffIDs[slot] != "" &&
    staffIDs[slot] != staffID
  ) {

    Serial.println("[ENROLL ERROR] Slot already assigned");
    Serial.println("Use its existing staff ID or choose another slot.");

    return;
  }

  int existingSlot = findStaffSlot(staffID);

  if (existingSlot != 0 && existingSlot != slot) {

    Serial.println("[ENROLL ERROR] Staff ID already assigned");

    return;
  }

  Serial.println();
  Serial.println("==============================");
  Serial.println("FINGERPRINT ENROLLMENT");
  Serial.println("==============================");

  Serial.print("Slot: ");
  Serial.println(slot);

  Serial.print("Staff ID: ");
  Serial.println(staffID);

  // FIRST CAPTURE

  showMessage("ENROLLMENT", "Place finger");

  Serial.println("[ENROLL] Place finger");

  if (!waitForFingerImage(20000)) {

    Serial.println("[ENROLL ERROR] First capture timeout");

    showMessage("ENROLL FAILED", "Timeout");

    return;
  }

  if (finger.image2Tz(1) != FINGERPRINT_OK) {

    Serial.println("[ENROLL ERROR] First image processing failed");

    showMessage("IMAGE ERROR", "Try again");

    return;
  }

  Serial.println("[ENROLL] First image captured");

  waitForFingerRemoval();

  // SECOND CAPTURE

  showMessage("ENROLLMENT", "Place same finger");

  Serial.println("[ENROLL] Place the SAME finger again");

  if (!waitForFingerImage(20000)) {

    Serial.println("[ENROLL ERROR] Second capture timeout");

    showMessage("ENROLL FAILED", "Timeout");

    return;
  }

  if (finger.image2Tz(2) != FINGERPRINT_OK) {

    Serial.println("[ENROLL ERROR] Second image processing failed");

    showMessage("IMAGE ERROR", "Try again");

    return;
  }

  Serial.println("[ENROLL] Second image captured");

  // CREATE MODEL

  if (finger.createModel() != FINGERPRINT_OK) {

    Serial.println("[ENROLL ERROR] Fingerprints did not match");

    showMessage("NOT MATCHED", "Try again");

    redBlink();

    return;
  }

  Serial.println("[ENROLL] Fingerprint model created");

  // STORE TEMPLATE IN SENSOR

  if (finger.storeModel(slot) != FINGERPRINT_OK) {

    Serial.println("[ENROLL ERROR] Sensor storage failed");

    showMessage("STORAGE ERROR", "Sensor");

    redBlink();

    return;
  }

  Serial.println("[ENROLL] Sensor template stored");

  // SAVE MAPPING ON SD

  if (!saveStaffMapping(slot, staffID)) {

    Serial.println("[WARNING] Template stored but mapping failed");
    Serial.println("Do not enroll another template in this slot.");

    showMessage("MAP ERROR", "Admin required");

    redBlink();

    return;
  }

  Serial.println("[SUCCESS] ENROLLMENT COMPLETED");

  showMessage("ENROLL SUCCESS", staffID);

  greenBlink();

  delay(1500);
}

// ==========================================
// 16. REAL FINGERPRINT SCANNING
// ==========================================

int scanFingerId() {

  if (!fingerReady) {

    showMessage("SENSOR ERROR", "Check R307S");

    redBlink();

    return -1;
  }

  showMessage("READY TO SCAN", "Place finger");

  Serial.println("[SCAN] Waiting for fingerprint");

  unsigned long start = millis();

  while (millis() - start < IDLE_TIMEOUT) {

    uint8_t result = finger.getImage();

    if (result == FINGERPRINT_NOFINGER) {

      delay(100);
      continue;
    }

    if (result != FINGERPRINT_OK) {

      Serial.print("[SCAN ERROR] Capture code: ");
      Serial.println(result);

      delay(200);

      continue;
    }

    Serial.println("[SCAN] Image captured");

    if (finger.image2Tz() != FINGERPRINT_OK) {

      Serial.println("[SCAN ERROR] Image processing failed");

      showMessage("SCAN ERROR", "Try again");

      redBlink();

      return -1;
    }

    Serial.println("[SCAN] Image processed");

    result = finger.fingerSearch();

    if (result == FINGERPRINT_NOTFOUND) {

      Serial.println("[SCAN] Fingerprint not enrolled");

      showMessage("NOT RECOGNISED", "Not enrolled");

      redBlink();

      return -1;
    }

    if (result != FINGERPRINT_OK) {

      Serial.println("[SCAN ERROR] Search failed");

      showMessage("SCAN ERROR", "Search failed");

      redBlink();

      return -1;
    }

    Serial.print("[SCAN] Template ID: ");
    Serial.println(finger.fingerID);

    Serial.print("[SCAN] Confidence: ");
    Serial.println(finger.confidence);

    return finger.fingerID;
  }

  Serial.println("[SCAN] Timeout");

  return 0;
}

// ==========================================
// 17. ATTENDANCE PROCESSING
// ==========================================

void processAttendance(int slot) {

  if (slot == 0) {

    showMessage("SCAN TIMEOUT", "Try again");

    delay(1500);

    return;
  }

  if (slot < 1 || slot > MAX_STAFF || staffIDs[slot] == "") {

    Serial.println("[ATTENDANCE] Unknown template or mapping");

    showMessage("NOT RECOGNISED", "Unknown ID");

    redBlink();

    delay(1500);

    return;
  }

  String staff = staffIDs[slot];

  if (
    lastEventTime[slot] != 0 &&
    millis() - lastEventTime[slot] < TOO_SOON_MS
  ) {

    showMessage("TOO SOON", staff);

    redBlink();

    delay(1500);

    return;
  }

  // CHECK IN

  if (selectedMode == 1) {

    if (staffInside[slot]) {

      showMessage("ALREADY IN", staff);

      redBlink();

      delay(1500);

      return;
    }

    if (!saveAttendance(slot, "IN")) {

      showMessage("STORAGE ERROR");

      redBlink();

      return;
    }

    staffInside[slot] = true;

    lastEventTime[slot] = millis();

    showMessage(
      staff + " IN",
      "SAVED SUCCESSFULLY"
    );

    greenBlink();

    delay(1500);
  }

  // CHECK OUT

  else if (selectedMode == 2) {

    if (!staffInside[slot]) {

      showMessage("NO IN FOUND", staff);

      redBlink();

      delay(1500);

      return;
    }

    if (!saveAttendance(slot, "OUT")) {

      showMessage("STORAGE ERROR");

      redBlink();

      return;
    }

    staffInside[slot] = false;

    lastEventTime[slot] = millis();

    showMessage(
      staff + " OUT",
      "SAVED SUCCESSFULLY"
    );

    greenBlink();

    delay(1500);
  }
}

// ==========================================
// 18. CLOCK SETTING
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
// 19. SERIAL COMMANDS
// ==========================================

void printStatus() {

  Serial.println();
  Serial.println("---------------------");

  Serial.print("SD STATUS: ");
  Serial.println(sdReady ? "READY" : "ERROR");

  Serial.print("RTC STATUS: ");
  Serial.println(clockValid ? "READY" : "CHECK REQUIRED");

  Serial.print("FINGERPRINT: ");
  Serial.println(fingerReady ? "READY" : "ERROR");

  Serial.println("WIFI STATUS: DISABLED");

  Serial.print("TOTAL EVENTS: ");
  Serial.println(totalEvents);

  Serial.print("SEQUENCE: ");
  Serial.println(sequenceNumber);

  Serial.println("REGISTERED STAFF:");

  for (int i = 1; i <= MAX_STAFF; i++) {

    if (staffIDs[i] != "") {

      Serial.print("Slot ");
      Serial.print(i);
      Serial.print(": ");
      Serial.print(staffIDs[i]);
      Serial.print(" - ");
      Serial.println(staffInside[i] ? "INSIDE" : "OUTSIDE");
    }
  }

  Serial.println("---------------------");
}

void checkSerialCommands() {

  if (!Serial.available()) return;

  String command = Serial.readStringUntil('\n');

  command.trim();

  if (command.startsWith("SETTIME")) {

    setClock(command);
  }

  else if (command.startsWith("ENROLL ")) {

    int firstSpace = command.indexOf(' ');
    int secondSpace = command.indexOf(' ', firstSpace + 1);

    if (secondSpace == -1) {

      Serial.println("FORMAT: ENROLL slot staffID");

      return;
    }

    int slot = command.substring(
      firstSpace + 1,
      secondSpace
    ).toInt();

    String staffID = command.substring(secondSpace + 1);
    staffID.trim();

    enrollFingerprint(slot, staffID);
  }

  else if (command == "STATUS") {

    printStatus();
  }

  else if (command == "SYNC") {

    sendAttendanceForSync();
  }

  else if (command == "CLEAR") {

    clearAttendance();
  }

  else if (command == "HELP") {

    Serial.println();
    Serial.println("AVAILABLE COMMANDS:");
    Serial.println("STATUS");
    Serial.println("SETTIME YYYY-MM-DD HH:MM:SS");
    Serial.println("ENROLL slot staffID");
    Serial.println("SYNC");
    Serial.println("CLEAR (disabled)");
    Serial.println("HELP");
  }

  else if (command.length() > 0) {

    Serial.println("UNKNOWN COMMAND");
    Serial.println("Type HELP");
  }
}

// ==========================================
// 20. BUTTON FUNCTIONS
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
// 21. SETUP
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

  showMessage("STAFF_TRACK", "Starting...");

  testLEDs();

  // RTC

  Serial.println("[RTC] Initializing");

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

    Serial.println("[RTC] Ready");

  } else {

    clockValid = false;

    Serial.println("[RTC ERROR] Not detected");
  }

  // SD

  Serial.println("[SD] Initializing");

  sdReady = initializeSD();

  if (sdReady) {

    loadStaffMap();
    loadAttendance();

    Serial.println("[SD] Attendance and mapping loaded");
  }

  // FINGERPRINT

  initializeFingerprint();

  // OFFLINE MODE

  Serial.println("[WIFI] Disabled");
  Serial.println("[SYSTEM] Offline mode");

  // STARTUP

  Serial.println();
  Serial.println("==========================");
  Serial.println("STAFF_TRACK STARTED");
  Serial.println("==========================");

  Serial.println("Commands:");
  Serial.println("STATUS");
  Serial.println("SETTIME YYYY-MM-DD HH:MM:SS");
  Serial.println("ENROLL slot staffID");
  Serial.println("SYNC");
  Serial.println("CLEAR (disabled)");
  Serial.println("HELP");

  if (!sdReady) {

    showMessage("STORAGE ERROR", "Check SD Card");
  }

  else if (!clockValid) {

    showMessage("CLOCK NEEDS", "ADMIN CHECK");
  }

  else if (!fingerReady) {

    showMessage("SENSOR ERROR", "Check R307S");
  }

  else {

    showMessage("STAFF_TRACK", "SYSTEM READY");
  }

  delay(1500);

  lastActivity = millis();

  Serial.println("[READY] Main loop starting");
}

// ==========================================
// 22. MAIN LOOP
// ==========================================

void loop() {

  if (millis() - diagnosticTimer >= 5000) {

    diagnosticTimer = millis();

    Serial.println("[RUNNING] Main loop working");
  }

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

  // CHECK IN

  if (buttonPressed(IN_BUTTON)) {

    selectedMode = 1;

    lastActivity = millis();

    showMessage("READY: IN", "Place finger");

    int slot = scanFingerId();

    if (slot >= 0) {
      processAttendance(slot);
    }

    selectedMode = 0;

    lastActivity = millis();

    return;
  }

  // CHECK OUT

  if (buttonPressed(OUT_BUTTON)) {

    selectedMode = 2;

    lastActivity = millis();

    showMessage("READY: OUT", "Place finger");

    int slot = scanFingerId();

    if (slot >= 0) {
      processAttendance(slot);
    }

    selectedMode = 0;

    lastActivity = millis();

    return;
  }

  delay(100);
}

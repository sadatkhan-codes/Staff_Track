
#include <Adafruit_Fingerprint.h>

#define FINGER_RX 16
#define FINGER_TX 17

HardwareSerial FingerSerial(2);
Adafruit_Fingerprint finger(&FingerSerial);

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\n==============================");
  Serial.println("STAFF_TRACK - ESP32 R307S");
  Serial.println("==============================");

  FingerSerial.begin(
    57600,
    SERIAL_8N1,
    FINGER_RX,
    FINGER_TX
  );

  delay(500);
  finger.begin(57600);

  if (finger.verifyPassword()) {
    Serial.println("[SUCCESS] R307S CONNECTED");

    if (finger.getParameters() == FINGERPRINT_OK) {
      Serial.print("Capacity: ");
      Serial.println(finger.capacity);
    }

    if (finger.getTemplateCount() == FINGERPRINT_OK) {
      Serial.print("Stored fingerprints: ");
      Serial.println(finger.templateCount);
    }
  } else {
    Serial.println("[ERROR] SENSOR NOT DETECTED");
  }
}

void loop() {
  if (!finger.verifyPassword()) {
    Serial.println("[ERROR] Sensor communication lost");
    delay(2000);
    return;
  }

  Serial.println("Place a finger on the sensor...");

  uint8_t result = finger.getImage();

  if (result == FINGERPRINT_OK) {
    Serial.println("[SUCCESS] Finger image captured");

    result = finger.image2Tz();

    if (result == FINGERPRINT_OK) {
      Serial.println("[SUCCESS] Finger image processed");

      result = finger.fingerSearch();

      if (result == FINGERPRINT_OK) {
        Serial.print("Fingerprint ID: ");
        Serial.println(finger.fingerID);

        Serial.print("Confidence: ");
        Serial.println(finger.confidence);
      } else if (result == FINGERPRINT_NOTFOUND) {
        Serial.println("[INFO] Fingerprint not enrolled");
      } else {
        Serial.println("[ERROR] Search failed");
      }
    } else {
      Serial.println("[ERROR] Image processing failed");
    }
  } else if (result == FINGERPRINT_NOFINGER) {
    Serial.println("[WAITING] No finger detected");
  } else {
    Serial.print("[ERROR] Image capture code: ");
    Serial.println(result);
  }

  delay(1500);
}

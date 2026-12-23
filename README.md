# STAFF_TRACK v3 — USB Serial Demonstration

**An Offline Smart Staff Attendance Management System**

STAFF_TRACK is an offline staff attendance management prototype combining embedded hardware, biometric identification, local data storage, and a browser-based administrative dashboard.

The ESP32 acts as the attendance-recording kiosk, while the laptop runs the Flask backend and maintains the SQLite database.

The physical R307S fingerprint sensor is used for biometric enrollment and identification. Attendance events are recorded locally on the ESP32's microSD card and transferred to the laptop through USB Serial synchronization.

**No cloud database, online hosting, Wi-Fi synchronization, or paid subscription is required.**

---

## 1. What's Included

- ESP32-based attendance kiosk.
- R307S fingerprint sensor for biometric enrollment and identification.
- Flask backend and SQLite database.
- Browser-based administrative dashboard.
- USB Serial attendance synchronization.
- OLED display for system information and feedback.
- DS3231 real-time clock for timestamps.
- MicroSD card for local attendance-event storage.
- Physical IN and OUT buttons.
- Green and red LED status indicators.
- Staff management and attendance records.

## 2. Hardware and Software

### Hardware Components

| Component | Purpose |
|---|---|
| ESP32 DevKit V1 | Main embedded controller |
| R307S fingerprint sensor | Fingerprint enrollment and identification |
| SSD1306 OLED | Display and system feedback |
| DS3231 RTC | Independent date and time |
| MicroSD module | Local attendance-event storage |
| IN/OUT buttons | Attendance action selection |
| Green and red LEDs | Visual status indication |

### Software and Technologies

| Technology | Purpose |
|---|---|
| Embedded C++ | ESP32 firmware |
| Arduino IDE | Firmware development |
| Python | Backend programming |
| Flask | Local web server and API |
| SQLite | Local structured database |
| HTML, CSS, JavaScript | Administrative dashboard |
| USB Serial | Attendance data synchronization |
| Git and GitHub | Source-code management |

## 3. System Architecture

STAFF_TRACK uses a local architecture in which the ESP32 records attendance events and the laptop manages the synchronized database.

### Attendance Data Flow

1. An administrator creates a staff record through the software workflow.
2. A fingerprint is enrolled using the physical R307S sensor.
3. The fingerprint template is stored in the sensor's internal memory and associated with the staff member's assigned identity.
4. During attendance, the sensor identifies the registered fingerprint.
5. The staff member selects IN or OUT using the physical button.
6. The ESP32 obtains the timestamp from the DS3231 RTC.
7. The attendance event is written to the microSD card.
8. USB Serial synchronization transfers saved attendance events to the laptop.
9. The Flask backend processes the incoming records.
10. SQLite stores the structured attendance events.
11. The administrative dashboard displays the synchronized information.

### Architecture Overview

```text
              STAFF MEMBER
                    |
             R307S FINGERPRINT
                  SENSOR
                    |
             FINGERPRINT ID
                    |
               ESP32 KIOSK
                    |
              IN / OUT BUTTON
                    |
                DS3231 RTC
                    |
           ATTENDANCE EVENT
                    |
                 MICROSD
                    |
               USB SERIAL
                    |
              FLASK BACKEND
                 (Laptop)
                    |
             SQLITE DATABASE
                    |
        ADMINISTRATIVE DASHBOARD
```

The microSD card provides local event storage, while the laptop's SQLite database provides structured attendance management.

## 4. Data Safety Instructions

Before updating the project:

1. Back up your existing `Staff_Track` folder.
2. Keep a separate backup of your existing `data` folder.
3. Do not delete `data/staffpulse.db`.
4. Do not type `CLEAR` into the ESP32 Serial Monitor.
5. Do not format the microSD card.
6. Do not overwrite your existing database with files from an update ZIP.

The ESP32 maintains its attendance JSONL file on the microSD card. USB synchronization does not automatically delete the SD-card event file.

The backend uses unique event IDs to prevent repeated synchronization from creating duplicate attendance records.

## 5. Installation and Configuration

### Part A — Update the Laptop Project

1. Back up your existing `Staff_Track` folder.
2. Extract the project update ZIP.
3. Copy these items into your existing project directory:

```text
backend/
dashboard/
phase5_kiosk/
requirements.txt
run_staff_track.bat
.gitignore
```

4. Replace existing code files when Windows asks.
5. Do not replace or delete your original `data` folder.

Your project directory should remain:

```text
C:\Users\Sadat\Desktop\Staff_Track
```

### Start the Flask Server

Open PowerShell and run:

```powershell
cd C:\Users\Sadat\Desktop\Staff_Track

.\venv\Scripts\Activate.ps1

pip install -r requirements.txt

python backend\app.py
```

Alternatively, double-click:

```text
run_staff_track.bat
```

Keep the server terminal open during the demonstration.

Open the administrative dashboard on the laptop:

```text
http://127.0.0.1:5000/dashboard
```

The Flask server and SQLite database operate locally on the laptop.

## 6. ESP32 Firmware Setup

Open the firmware file:

```text
phase5_kiosk/phase5_kiosk.ino
```

Open it in Arduino IDE.

Select the ESP32 board and the appropriate COM port.

The firmware uses the existing hardware configuration and dependencies for:

- R307S fingerprint sensor.
- OLED display.
- DS3231 RTC.
- MicroSD storage.
- IN/OUT buttons.
- LED indicators.
- USB Serial communication.

Upload the sketch to the ESP32.

No Wi-Fi credentials, server IP address, wireless configuration, or HTTP synchronization settings are required for this USB-only demonstration.

Do not format the microSD card.

## 7. Fingerprint Enrollment and Attendance Demonstration

### Step 1 — Start the Laptop Server

Start the Flask server and open:

```text
http://127.0.0.1:5000/dashboard
```

### Step 2 — Connect the ESP32

Connect the ESP32 to the laptop using a USB data cable.

Open Arduino IDE Serial Monitor using:

- Baud rate: `115200`
- Line ending: `Newline` or `Both NL & CR`

### Step 3 — Register a Staff Member

Create the staff member's record through the administrative software workflow.

Assign the staff member an identification number, such as `T001`.

### Step 4 — Enroll the Fingerprint

Use the firmware's fingerprint enrollment workflow through the Serial Monitor.

The R307S sensor guides the enrollment process, requiring the fingerprint to be scanned twice for confirmation.

After successful enrollment, the fingerprint template is stored in the sensor's internal memory and associated with the registered staff identity.

### Step 5 — Demonstrate Check-in

1. Ask the registered staff member to scan their enrolled fingerprint.
2. The R307S sensor identifies the fingerprint.
3. Press the physical IN button.
4. The ESP32 records the attendance event with the RTC timestamp.
5. The event is saved locally on the microSD card.

### Step 6 — Synchronize Attendance Through USB

Use the existing USB Serial synchronization workflow to transfer saved attendance records to the laptop.

The Flask backend processes the incoming events and imports them into SQLite.

Check the administrative dashboard for the updated attendance record.

### Step 7 — Demonstrate Check-out

1. Scan the same registered fingerprint.
2. Wait for successful identification.
3. Press the physical OUT button.
4. The ESP32 records the checkout event.
5. Synchronize again through USB Serial.
6. Verify that the checkout event appears in the dashboard.

## 8. USB Synchronization Details

USB Serial is the data-transfer mechanism used in this demonstration.

The ESP32 stores attendance events locally before synchronization.

The laptop receives these events through USB Serial communication. The Flask backend processes the incoming records and stores them in the SQLite database.

Unique event IDs help prevent duplicate database entries when previously synchronized records are transferred again.

The microSD card remains the local attendance-event storage location.

## 9. Data Storage Locations

| Storage | Location | Purpose |
| ESP32 microSD card | `/staffpulse.jsonl` | Local attendance-event records |
| Laptop | `data/staffpulse.db` | Structured SQLite database |
| R307S sensor | Internal sensor memory | Fingerprint templates |

Fingerprint templates are stored in the sensor's internal memory rather than being treated as ordinary attendance records in the laptop's SQLite database.

## 10. Verification

### ESP32 Hardware

- ESP32 starts successfully.
- OLED displays system information.
- RTC provides the expected timestamp.
- R307S sensor initializes successfully.
- Fingerprint enrollment works.
- Registered fingerprints can be identified.
- IN button works.
- OUT button works.
- LED feedback works.
- SD card initializes successfully.
- Attendance events are written to the SD card.

### Laptop Backend

- Flask server starts successfully.
- Dashboard opens at `127.0.0.1:5000/dashboard`.
- SQLite database is accessible.
- Staff records can be created.
- Fingerprint identities are associated with staff records.
- USB Serial synchronization works.
- Imported events appear in the dashboard.
- Repeated synchronization does not create duplicate database records.

### Data Integrity

- Events remain stored on the SD card after synchronization.
- Attendance records contain the expected staff ID and timestamp.
- Unknown fingerprints are rejected.
- Existing database records are preserved.

## 11. Current Prototype Status and Limitations

STAFF_TRACK v3 is an **offline USB-connected attendance demonstration prototype**, not a completed institutional deployment.

The prototype includes:

- ESP32-based attendance recording.
- Physical R307S fingerprint enrollment and identification.
- Local microSD event storage.
- RTC-based timestamps.
- Physical IN/OUT controls.
- Laptop-hosted Flask backend.
- Laptop-hosted SQLite database.
- USB Serial synchronization.
- Browser-based administrative dashboard.

The laptop must be powered on and the Flask server must be running during synchronization.

There is no cloud database, online hosting, Wi-Fi synchronization, or subscription-based service.

### Future Improvements

1. Administrator authentication and access control.
2. More robust synchronization and recovery.
3. Multiple kiosk support.
4. Monthly attendance reports and PDF generation.
5. Improved power management.
6. Secure backup and data recovery.
7. Privacy-conscious biometric management and retention policies.

Before real institutional deployment, the system would require additional security, reliability, backup, and recovery testing.

## 12. Project Information

**Project:** STAFF_TRACK

**Description:** Offline Smart Staff Attendance Management System

**Developer:** Mohd Sadat Khan

**Institution:** Birla Institute of Technology, Mesra

**Branch:** Electronics and Communication Engineering

**Project Status:** Offline USB-connected prototype / sponsor demonstration

**GitHub Repository:** [https://github.com/sadatkhan-codes/Staff_Track](https://github.com/sadatkhan-codes/Staff_Track)

---

*Built through experimentation, hardware troubleshooting, software development, and system integration.*

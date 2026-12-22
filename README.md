# STAFF_TRACK v3 - Local Wi-Fi Sponsor Demo

STAFF_TRACK is an offline-first attendance prototype. In this demo, the laptop runs the Flask website and keeps the SQLite database. The ESP32 and administrator phone connect to the same home/school Wi-Fi network. The ESP32 sends each saved SD-card event to the laptop over the local network; the phone opens the dashboard from the laptop and refreshes automatically.

**No cloud database, online hosting, WhatsApp service, or subscription is used.** Internet access is not required after Python packages and Arduino libraries are installed. The laptop must remain powered on and running the server during this demo.

## What is included

- Existing Flask + SQLite backend and dashboard.
- Existing USB serial synchronisation remains available.
- Wi-Fi event synchronisation from ESP32 to laptop API.
- Dashboard refresh every 5 seconds while the page is open.
- Existing OLED, RTC, SD card, IN/OUT buttons, LEDs and serial mock fingerprint workflow.
- Existing teacher, attendance, history and report features.

## Important data safety

1. Do not delete `data/staffpulse.db`.
2. Do not type `CLEAR` into the ESP32 Serial Monitor.
3. Keep a copy of your existing `data` folder before replacing code.
4. The ESP32 keeps its attendance JSONL file on the microSD card. Wi-Fi synchronisation does not delete the SD file. The server safely ignores repeated event IDs.

The ZIP intentionally does not include your personal SQLite database. Copy the new code into your existing project and keep your original `data` folder.

## Part A - Update the laptop project

1. Make a backup copy of your current `Staff_Track` folder (or at minimum its `data` folder).
2. Extract this ZIP.
3. Copy the extracted project's `backend`, `dashboard`, `phase5_kiosk`, `requirements.txt`, `run_staff_track.bat`, and `.gitignore` into your existing `C:\Users\Sadat\Desktop\Staff_Track` folder.
4. When Windows asks, replace the code files/folders. **Do not replace or delete the existing `data` folder.**
5. Double-click `run_staff_track.bat`, or run the commands below in PowerShell:

```powershell
cd C:\Users\Sadat\Desktop\Staff_Track
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python backend\app.py
```

Keep the server window open. The server listens on port 5000 on the laptop's local network interface.

## Part B - Find the laptop's Wi-Fi address

1. Keep the laptop connected to your home Wi-Fi.
2. Open a second PowerShell window.
3. Run:

```powershell
ipconfig
```

4. Under the **Wireless LAN adapter Wi-Fi** section, find **IPv4 Address**, for example `192.168.1.10`.
5. On the laptop, open `http://127.0.0.1:5000/dashboard`.
6. On your phone, connect to the same Wi-Fi and open `http://192.168.1.10:5000/dashboard`, replacing the example IP with your laptop's actual IPv4 address.

If Windows Firewall asks whether Python can communicate on a network, allow it on **Private networks only**. Do not enable public-network access. If the phone cannot open the page, check that both devices are on the same Wi-Fi and that the Wi-Fi router does not have client/AP isolation enabled.

## Part C - Configure ESP32 Wi-Fi

Open `phase5_kiosk/phase5_kiosk.ino` in Arduino IDE. At the top, change these three lines:

```cpp
const char* WIFI_SSID = "YOUR_HOME_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_HOME_WIFI_PASSWORD";
const char* SERVER_URL = "http://192.168.1.10:5000/api/events/import";
```

- Put your exact Wi-Fi name between the first quotes.
- Put your Wi-Fi password between the second quotes.
- Replace `192.168.1.10` with the laptop's IPv4 address from Part B.
- ESP32 Wi-Fi uses 2.4 GHz. If your router has separate 2.4 GHz and 5 GHz names, choose the 2.4 GHz network.
- Keep the laptop and ESP32 on the same home network.

Select the same ESP32 board and COM port you used previously, then upload the sketch. Required Arduino libraries are the same as your previous firmware, plus the ESP32 board's built-in `WiFi` and `HTTPClient` libraries. Do not format the SD card.

**Do not share a screenshot or commit the sketch after entering your Wi-Fi password.** The Wi-Fi password is private. For a public GitHub repository, replace it with placeholders before committing.

## Part D - Sponsor demo

1. Start the Flask server on the laptop and leave it running.
2. Connect the phone to the same Wi-Fi. Open the laptop's IPv4 dashboard URL in the phone browser.
3. Connect ESP32 by USB to the laptop. Open Arduino Serial Monitor at 115200 baud, with line ending set to **Newline** (or Both NL & CR).
4. Wait for the ESP32 to print `WIFI CONNECTED. ESP32 IP: ...`. If it does not connect, verify Wi-Fi name, password, laptop IP and 2.4 GHz support.
5. Press the physical IN button. When OLED says `READY: IN`, type `1` in Serial Monitor and press Enter. This is the current mock fingerprint input for T001.
6. The ESP32 saves the event to microSD. Within approximately 15 seconds, it sends saved events to the laptop. The dashboard on the laptop and phone refreshes within approximately 5 seconds after the database receives the event.
7. For checkout, press OUT, type `1`, and press Enter.
8. Repeat with `2` for T002 or `3` for T003. Do not use `99` except when demonstrating unknown-ID rejection.

The serial monitor is still used for mock fingerprint IDs because the physical fingerprint sensor has not yet been installed. The OLED and physical IN/OUT buttons remain part of the demonstration.

## How the data moves

ESP32 button + mock ID -> RTC timestamp -> microSD JSONL record -> local Wi-Fi HTTP request -> Flask API on laptop -> SQLite database on laptop -> phone/laptop dashboard refresh.

The phone does not receive a direct ESP32 push notification. Its browser requests updated dashboard data from the laptop every five seconds. The phone must be on the same local Wi-Fi and the laptop server must be running.

## Existing USB sync

The old USB sync route and `backend/sync_serial.py` remain in the project. The Wi-Fi method and USB method both send the same event IDs; the backend's unique event ID check prevents duplicates if both methods send the same events.

## Verification checklist

- Laptop dashboard opens at `127.0.0.1:5000/dashboard`.
- Phone dashboard opens at `LAPTOP_IPV4:5000/dashboard`.
- ESP32 Serial Monitor prints `WIFI CONNECTED` and an IP address.
- After an IN/OUT event, Serial Monitor eventually prints `WIFI SYNC CHECK COMPLETE`.
- The event appears on the phone dashboard after refresh.
- Repeated Wi-Fi sync does not create duplicate database rows.
- With Wi-Fi temporarily unavailable, events continue to be written to the SD card; they can upload after the connection returns.

## Current deployment level

This is a **local-network sponsor demo / prototype**, not final school deployment. The laptop is still the local server and database host. The phone is a dashboard client. There is no cloud database and no subscription. The firmware still uses serial mock IDs, not a fingerprint scanner. Before real school use, add administrator login/access control, secure network configuration, a tested backup/restore process, stable laptop IP or router reservation, physical fingerprint integration, and a proper device/SD recovery test. Do not expose port 5000 to the public internet.

import json
import time
import urllib.request
import urllib.error

import serial
from serial.tools import list_ports


# ==========================================
# CONFIGURATION
# ==========================================

BAUD = 115200
API = "http://127.0.0.1:5000/api/events/import"

KNOWN_PORT = "COM6"
PORT_TIMEOUT = 1
SYNC_TIMEOUT = 45
DETECTION_TIMEOUT = 10


# ==========================================
# PORT DETECTION
# ==========================================

def find_serial_ports():

    ports = list(list_ports.comports())

    if not ports:
        return []

    candidates = []

    # Prefer the previously working port.
    for port in ports:
        if port.device.upper() == KNOWN_PORT:
            candidates.append(port.device)

    # Add likely ESP32 USB serial devices.
    for port in ports:

        description = (
            (port.description or "") +
            " " +
            (port.manufacturer or "")
        ).lower()

        if any(keyword in description for keyword in [
            "cp210",
            "silicon labs",
            "ch340",
            "ch341",
            "usb serial",
            "usb uart",
            "uart"
        ]):

            if port.device not in candidates:
                candidates.append(port.device)

    # If only one port exists, try it.
    if len(ports) == 1:
        if ports[0].device not in candidates:
            candidates.append(ports[0].device)

    return candidates


# ==========================================
# FLASK COMMUNICATION
# ==========================================

def send_events(events):

    payload = json.dumps({
        "events": events
    }).encode("utf-8")

    request = urllib.request.Request(
        API,
        data=payload,
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        try:
            response = urllib.request.urlopen(
                request,
                timeout=30
            )

        except urllib.error.HTTPError as error:
            # HTTP 207 is a valid partial-import response.
            response = error

        with response:

            status_code = response.status

            raw_result = response.read().decode(
                "utf-8",
                errors="replace"
            )

            try:
                result = json.loads(raw_result)
            except json.JSONDecodeError:
                print("\nDATABASE ERROR: Invalid server response.")
                print(raw_result)
                return None

        print("\n================================")
        print("DATABASE IMPORT RESULT")
        print("================================")

        print("HTTP Status:", status_code)

        print(json.dumps(result, indent=4))

        imported = result.get("imported", 0)
        duplicates = result.get("duplicates", 0)
        rejected = result.get("rejected", [])

        print("\nIMPORT SUMMARY")
        print("Records received:", len(events))
        print("Imported:", imported)
        print("Duplicates:", duplicates)

        if isinstance(rejected, list):
            print("Rejected:", len(rejected))
        else:
            print("Rejected:", rejected)

        if status_code not in (200, 207):
            print("\nDATABASE IMPORT FAILED.")
            return None

        if result.get("success") is False:
            print("\nDATABASE REPORTED FAILURE.")
            return None

        if rejected:
            print("\nWARNING: Some records were rejected.")

        return result

    except urllib.error.URLError as error:

        print("\nDATABASE CONNECTION FAILED:", error)
        print("Make sure STAFF_TRACK Flask server is running.")

        return None

    except Exception as error:

        print("\nDATABASE ERROR:", error)
        return None


# ==========================================
# ESP32 SYNCHRONIZATION
# ==========================================

def read_sync_from_port(port):

    events = []

    print("\nTrying:", port)

    try:

        with serial.Serial(
            port,
            BAUD,
            timeout=PORT_TIMEOUT
        ) as esp:

            # ESP32 may restart when USB opens.
            time.sleep(3)

            esp.reset_input_buffer()

            esp.write(b"SYNC\n")
            esp.flush()

            started = False
            completed = False

            deadline = time.time() + SYNC_TIMEOUT

            while time.time() < deadline:

                line = esp.readline().decode(
                    "utf-8",
                    errors="replace"
                ).strip()

                if not line:
                    continue

                if line == "SYNC_BEGIN":

                    started = True

                    print("\nSYNC STARTED")
                    continue

                if line == "SYNC_END" and started:

                    completed = True

                    print("SYNC COMPLETED")
                    break

                if started and line.startswith("EVENT:"):

                    try:

                        event = json.loads(line[6:])

                        required = [
                            "event_id",
                            "staff_id",
                            "event_type",
                            "timestamp_local",
                            "device_id"
                        ]

                        if any(
                            not event.get(key)
                            for key in required
                        ):

                            print("Invalid event skipped.")
                            continue

                        events.append(event)

                        print(
                            event["event_id"],
                            event["staff_id"],
                            event["event_type"]
                        )

                    except json.JSONDecodeError:

                        print("Invalid event JSON skipped.")

            if not started:
                print("ESP32 did not respond to SYNC.")
                return None

            if not completed:
                print("\nSYNC FAILED: END MARKER NOT RECEIVED.")
                return None

            return events

    except serial.SerialException as error:

        print("USB ERROR:", error)
        return None

    except Exception as error:

        print("SERIAL ERROR:", error)
        return None


# ==========================================
# MAIN SYNCHRONIZATION
# ==========================================

def synchronize():

    print("========================================")
    print("       STAFF_TRACK USB SYNCHRONIZATION")
    print("========================================")

    ports = find_serial_ports()

    if not ports:

        print("\nNo serial ports detected.")
        print("Connect the ESP32 using its USB cable.")
        return

    print("\nDetected serial ports:", ", ".join(ports))

    events = None

    for port in ports:

        events = read_sync_from_port(port)

        if events is not None:
            break

    if events is None:

        print("\nSYNCHRONIZATION FAILED.")
        print("Check the ESP32 connection and close Arduino Serial Monitor.")
        return

    if not events:

        print("\nNo attendance records found on the kiosk.")
        return

    print("\nRecords received:", len(events))

    result = send_events(events)

    if result is None:

        print("\nIMPORT NOT CONFIRMED.")
        print("The records remain on the ESP32 SD card.")
        return

    print("\n========================================")
    print("       SYNCHRONIZATION FINISHED")
    print("========================================")

    print("The kiosk SD records have NOT been deleted.")
    print("You can safely run synchronization again.")


# ==========================================
# RUN
# ==========================================

if __name__ == "__main__":
    synchronize()
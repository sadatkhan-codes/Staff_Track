import json
import time
import serial
import urllib.request
import urllib.error

# ==========================================
# CONFIGURATION
# ==========================================

PORT = "COM6"
BAUD = 115200

API = "http://127.0.0.1:5000/api/events/import"


# ==========================================
# FLASK COMMUNICATION
# ==========================================

def send_events(events):

    payload = json.dumps({
        "events": events
    }).encode("utf-8")

    req = urllib.request.Request(
        API,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            result = json.loads(response.read().decode())

        print("\nDATABASE RESULT")
        print(json.dumps(result, indent=4))

        if result.get("rejected"):
            print("\nWARNING: Some records were rejected.")

        return result

    except Exception as error:
        print("DATABASE CONNECTION FAILED:", error)
        return None


# ==========================================
# ESP32 COMMUNICATION
# ==========================================

def synchronize():

    events = []

    print("STAFFPULSE USB SYNCHRONIZATION")
    print("Connecting to", PORT)

    try:

        with serial.Serial(
            PORT,
            BAUD,
            timeout=1
        ) as esp:

            # ESP32 may restart when USB serial opens.
            time.sleep(3)

            esp.reset_input_buffer()

            esp.write(b"SYNC\n")
            esp.flush()

            started = False
            completed = False

            deadline = time.time() + 45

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

                if line == "SYNC_END":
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

                        if any(not event.get(k) for k in required):
                            print("Invalid event skipped")
                            continue

                        events.append(event)

                        print(
                            event["event_id"],
                            event["staff_id"],
                            event["event_type"]
                        )

                    except json.JSONDecodeError:
                        print("Invalid JSON skipped")

            if not completed:
                print("\nSYNC FAILED: END MARKER NOT RECEIVED")
                print("Nothing was imported.")
                return

        if not events:
            print("\nNo attendance records found.")
            return

        print("\nRecords received:", len(events))

        result = send_events(events)

        if result and result.get("success"):
            print("\nSYNCHRONIZATION FINISHED")

    except serial.SerialException as error:

        print("\nUSB ERROR:", error)
        print("Check COM port and close Arduino Serial Monitor.")

    except Exception as error:

        print("\nERROR:", error)


# ==========================================
# RUN
# ==========================================

if __name__ == "__main__":
    synchronize()
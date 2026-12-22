
"""
STAFF_TRACK - Serial Communication Manager

Handles communication between the Flask backend and ESP32 kiosk.
Uses a shared lock to prevent simultaneous serial commands.
"""

import threading
import time

import serial
from serial.tools import list_ports

class SerialManagerError(RuntimeError):
    """Raised when an ESP32 serial operation fails."""
    pass

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

DEFAULT_BAUD_RATE = 115200
DEFAULT_PORT = "COM6"
SERIAL_TIMEOUT = 1
COMMAND_TIMEOUT = 8
SYNC_TIMEOUT = 30

SERIAL_LOCK = threading.RLock()

_current_port = None
_current_baud_rate = DEFAULT_BAUD_RATE


# --------------------------------------------------
# PORT DISCOVERY
# --------------------------------------------------

def find_serial_ports():
    """Return available serial ports."""

    ports = []

    for port in list_ports.comports():
        ports.append({
            "device": port.device,
            "description": port.description,
            "manufacturer": port.manufacturer,
            "hardware_id": port.hwid
        })

    return ports


def get_device_status():
    """Return detected serial ports and connection information."""

    ports = find_serial_ports()

    return {
        "success": True,
        "connected": False,
        "configured_port": DEFAULT_PORT,
        "available_ports": ports,
        "message": (
            "Serial ports detected."
            if ports
            else "No serial ports detected."
        )
    }


# --------------------------------------------------
# SERIAL CONNECTION
# --------------------------------------------------

def open_device(port=None, baud_rate=DEFAULT_BAUD_RATE):
    """
    Open an ESP32 serial connection.

    Returns an open pyserial connection.
    Caller must close it.
    """

    selected_port = port or DEFAULT_PORT

    connection = serial.Serial(
        port=selected_port,
        baudrate=baud_rate,
        timeout=SERIAL_TIMEOUT,
        write_timeout=3
    )

    time.sleep(2)

    connection.reset_input_buffer()

    return connection


def close_device(connection):
    """Safely close a serial connection."""

    if connection and connection.is_open:
        connection.close()


# --------------------------------------------------
# SERIAL COMMANDS
# --------------------------------------------------

def write_command(connection, command):
    """Send one command to the ESP32."""

    if not connection or not connection.is_open:
        raise RuntimeError("Serial connection is not open.")

    message = command.strip() + "\n"

    connection.write(message.encode("utf-8"))
    connection.flush()


def read_line(connection):
    """Read one line from the ESP32."""

    if not connection or not connection.is_open:
        raise RuntimeError("Serial connection is not open.")

    raw = connection.readline()

    if not raw:
        return ""

    return raw.decode("utf-8", errors="replace").strip()


def execute_command(command, port=None, timeout=COMMAND_TIMEOUT):
    """
    Execute a command and collect serial output.

    Returns:
        {
            "success": bool,
            "command": str,
            "output": list,
            "message": str
        }
    """

    output = []
    connection = None

    with SERIAL_LOCK:
        try:
            connection = open_device(port)

            write_command(connection, command)

            started = time.monotonic()
            last_data = started

            while time.monotonic() - started < timeout:
                line = read_line(connection)

                if line:
                    output.append(line)
                    last_data = time.monotonic()

                elif time.monotonic() - last_data >= 2:
                    break

            return {
                "success": True,
                "command": command,
                "output": output,
                "message": "Command sent."
            }

        except Exception as exc:
            return {
                "success": False,
                "command": command,
                "output": output,
                "message": str(exc)
            }

        finally:
            close_device(connection)


# --------------------------------------------------
# DEVICE STATUS
# --------------------------------------------------

def read_device_status(port=None):
    """Request STATUS from the ESP32."""

    result = execute_command(
        "STATUS",
        port=port,
        timeout=5
    )

    result["device_status"] = "\n".join(result["output"])

    return result


# --------------------------------------------------
# FINGERPRINT ENROLLMENT
# --------------------------------------------------

def enroll_template(slot, staff_id, port=None, timeout=90):
    """
    Request fingerprint enrollment from the ESP32.

    The existing firmware accepts:
        ENROLL slot staffID

    Enrollment succeeds only when the firmware reports:
        [SUCCESS] ENROLLMENT COMPLETED
    """

    if not isinstance(slot, int) or not 1 <= slot <= 20:
        return {
            "success": False,
            "message": "Fingerprint slot must be between 1 and 20.",
            "output": []
        }

    staff_id = str(staff_id).strip()

    if not staff_id:
        return {
            "success": False,
            "message": "Staff ID is required.",
            "output": []
        }

    command = f"ENROLL {slot} {staff_id}"

    output = []
    connection = None

    with SERIAL_LOCK:
        try:
            connection = open_device(port)

            write_command(connection, command)

            started = time.monotonic()
            success_marker_found = False

            while time.monotonic() - started < timeout:
                line = read_line(connection)

                if not line:
                    continue

                output.append(line)

                upper_line = line.upper()

                if "[SUCCESS] ENROLLMENT COMPLETED" in upper_line:
                    success_marker_found = True
                    break

                if (
                    "[ENROLL ERROR]" in upper_line
                    or "[ERROR]" in upper_line
                ):
                    return {
                        "success": False,
                        "message": line,
                        "output": output
                    }

            if success_marker_found:
                return {
                    "success": True,
                    "message": "Fingerprint enrollment completed.",
                    "slot": slot,
                    "staff_id": staff_id,
                    "output": output
                }

            return {
                "success": False,
                "message": "Enrollment timed out or success was not confirmed.",
                "output": output
            }

        except Exception as exc:
            return {
                "success": False,
                "message": str(exc),
                "output": output
            }

        finally:
            close_device(connection)


# --------------------------------------------------
# ATTENDANCE SYNCHRONIZATION
# --------------------------------------------------

def read_sync_events(port=None, timeout=SYNC_TIMEOUT):
    """
    Request SYNC and collect EVENT packets.

    Expected firmware protocol:
        SYNC_BEGIN
        EVENT:{JSON}
        EVENT:{JSON}
        SYNC_END
    """

    events = []
    output = []
    connection = None

    with SERIAL_LOCK:
        try:
            connection = open_device(port)

            write_command(connection, "SYNC")

            started = time.monotonic()
            sync_started = False
            sync_completed = False

            while time.monotonic() - started < timeout:
                line = read_line(connection)

                if not line:
                    continue

                output.append(line)

                if line == "SYNC_BEGIN":
                    sync_started = True
                    continue

                if line.startswith("EVENT:"):
                    if not sync_started:
                        continue

                    events.append(line[len("EVENT:"):].strip())
                    continue

                if line == "SYNC_END":
                    sync_completed = True
                    break

            if not sync_completed:
                return {
                    "success": False,
                    "events": events,
                    "output": output,
                    "message": "SYNC_END was not received."
                }

            return {
                "success": True,
                "events": events,
                "output": output,
                "message": f"Received {len(events)} attendance events."
            }

        except Exception as exc:
            return {
                "success": False,
                "events": events,
                "output": output,
                "message": str(exc)
            }

        finally:
            close_device(connection)


# --------------------------------------------------
# SERIAL BUSY CHECK
# --------------------------------------------------

def is_serial_busy():
    """Check whether another backend operation holds the serial lock."""

    return SERIAL_LOCK.locked()


# --------------------------------------------------
# DIRECT TEST
# --------------------------------------------------

if __name__ == "__main__":

    print("=" * 45)
    print("STAFF_TRACK SERIAL MANAGER TEST")
    print("=" * 45)

    print("\nAvailable serial ports:")

    for item in find_serial_ports():
        print(
            item["device"],
            "-",
            item["description"]
        )

    print("\nDevice detection:")
    print(get_device_status())

    print("\nThis test does not enroll fingerprints or modify attendance.")

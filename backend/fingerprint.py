
from datetime import datetime
import sqlite3

from database import get_connection

from serial_manager import (
    enroll_template,
    SerialManagerError
)


MAX_FINGERPRINT_SLOTS = 20


# ==========================================
# FIND AVAILABLE TEMPLATE SLOT
# ==========================================

def find_available_slot(connection, staff_id):

    teacher = connection.execute("""
        SELECT template_id
        FROM staff
        WHERE staff_id = ?
          AND active = 1
    """, (staff_id,)).fetchone()

    if teacher is None:

        raise ValueError(
            "Active teacher not found."
        )

    # Re-enrollment keeps the same slot.

    if teacher["template_id"] is not None:

        return teacher["template_id"]

    used_slots = {

        row["template_id"]

        for row in connection.execute("""
            SELECT template_id
            FROM staff
            WHERE template_id IS NOT NULL
        """).fetchall()

    }

    for slot in range(
        1,
        MAX_FINGERPRINT_SLOTS + 1
    ):

        if slot not in used_slots:

            return slot

    raise RuntimeError(
        "No available fingerprint slots."
    )


# ==========================================
# REGISTER FINGERPRINT
# ==========================================

def register_fingerprint(staff_id):

    if not isinstance(staff_id, str):

        raise ValueError(
            "Invalid staff ID."
        )

    staff_id = staff_id.strip()

    if not staff_id:

        raise ValueError(
            "Staff ID is required."
        )

    connection = get_connection()

    try:

        teacher = connection.execute("""
            SELECT
                staff_id,
                name,
                active,
                template_id
            FROM staff
            WHERE staff_id = ?
        """, (staff_id,)).fetchone()

        if teacher is None:

            raise ValueError(
                "Teacher does not exist."
            )

        if not teacher["active"]:

            raise ValueError(
                "Inactive teachers cannot enroll fingerprints."
            )

        slot = find_available_slot(
            connection,
            staff_id
        )

        # The ESP32 performs the actual two-step
        # capture, matching and SD mapping.

        result = enroll_template(
            slot,
            staff_id
        )

        if not result["success"]:

            raise SerialManagerError(
                "ESP32 did not confirm enrollment."
            )

        now = datetime.now().astimezone().isoformat()

        # Update database only after ESP32 success.

        connection.execute("""
            UPDATE staff

            SET
                template_id = ?,
                fingerprint_status = 'REGISTERED',
                updated_at = ?

            WHERE staff_id = ?
        """, (
            slot,
            now,
            staff_id
        ))

        connection.commit()

        return {

            "success": True,

            "staff_id": staff_id,

            "teacher_name": teacher["name"],

            "template_id": slot,

            "message": (
                f"Fingerprint registered for "
                f"{teacher['name']}."
            ),

            "device_output": result["output"]

        }

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# ==========================================
# RE-ENROLL FINGERPRINT
# ==========================================

def reenroll_fingerprint(staff_id):

    # The current firmware allows the same staff ID
    # to be enrolled again in its existing slot.
    #
    # A different teacher cannot take that slot.

    return register_fingerprint(staff_id)


# ==========================================
# GET FINGERPRINT INFORMATION
# ==========================================

def get_fingerprint_information(staff_id):

    connection = get_connection()

    try:

        teacher = connection.execute("""
            SELECT
                staff_id,
                name,
                template_id,
                fingerprint_status,
                active
            FROM staff
            WHERE staff_id = ?
        """, (staff_id,)).fetchone()

        if teacher is None:

            raise ValueError(
                "Teacher not found."
            )

        return dict(teacher)

    finally:

        connection.close()


# ==========================================
# CLEAR FINGERPRINT
# ==========================================

def clear_fingerprint(staff_id):

    # IMPORTANT:
    #
    # The currently uploaded Phase 6 firmware
    # has no DELETE template command.
    #
    # Do not clear the database mapping alone.
    # Doing so would leave an orphan template
    # inside the R307 sensor and on the SD card.
    #
    # This operation becomes available after
    # the coordinated firmware upgrade.

    raise NotImplementedError(
        "Fingerprint deletion requires the "
        "updated Phase 6 firmware. No database "
        "or sensor changes have been made."
    )

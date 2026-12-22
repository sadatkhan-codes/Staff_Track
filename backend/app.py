import sqlite3
import csv
import io
import subprocess
import sys
import threading

from pathlib import Path
from datetime import date

from flask import (
    Flask,
    jsonify,
    request,
    Response,
    send_from_directory
)

from database import get_connection


app = Flask(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_FOLDER = PROJECT_ROOT / "dashboard"


# ==========================================
# HOME AND DASHBOARD
# ==========================================

@app.route("/")
def home():
    return jsonify({
        "message": "STAFF-TRACK API IS RUNNING",
        "dashboard": "/dashboard"
    })


@app.route("/dashboard")
def dashboard():
    return send_from_directory(DASHBOARD_FOLDER, "index.html")


@app.route("/dashboard/<path:filename>")
def dashboard_files(filename):
    return send_from_directory(DASHBOARD_FOLDER, filename)


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/api/health")
def health_check():
    return jsonify({
        "status": "OK",
        "message": "Staff-Track backend is working"
    })


# ==========================================
# ADD TEACHER
# ==========================================

@app.route("/api/staff", methods=["POST"])
def add_staff():

    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "JSON data required"}), 400

    staff_id = data.get("staff_id")
    name = data.get("name")

    if not isinstance(staff_id, str) or not isinstance(name, str):
        return jsonify({
            "error": "staff_id and name must be strings"
        }), 400

    staff_id = staff_id.strip()
    name = name.strip()

    if not staff_id or not name:
        return jsonify({
            "error": "staff_id and name are required"
        }), 400

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO staff (staff_id, name)
            VALUES (?, ?)
        """, (staff_id, name))

        connection.commit()

        return jsonify({
            "message": "Teacher added successfully",
            "staff_id": staff_id,
            "name": name
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "Staff ID already exists"
        }), 409

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()


# ==========================================
# GET TEACHERS
# ==========================================

@app.route("/api/staff")
def get_staff():

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT staff_id, name, active, template_id, created_at
            FROM staff
            ORDER BY created_at DESC
        """)

        staff = [dict(row) for row in cursor.fetchall()]

        return jsonify({
            "staff": staff,
            "total": len(staff)
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()


# ==========================================
# DEACTIVATE TEACHER
# ==========================================

@app.route("/api/staff/<staff_id>/deactivate", methods=["PUT"])
def deactivate_staff(staff_id):

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT staff_id, active
            FROM staff
            WHERE staff_id = ?
        """, (staff_id,))

        staff = cursor.fetchone()

        if not staff:
            return jsonify({"error": "Teacher not found"}), 404

        if staff["active"] == 0:
            return jsonify({
                "error": "Teacher is already inactive"
            }), 409

        cursor.execute("""
            UPDATE staff
            SET active = 0, template_id = NULL
            WHERE staff_id = ?
        """, (staff_id,))

        connection.commit()

        return jsonify({
            "message": "Teacher deactivated successfully",
            "staff_id": staff_id,
            "active": 0
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()


# ==========================================
# ASSIGN FINGERPRINT TEMPLATE
# ==========================================

@app.route("/api/staff/<staff_id>/template", methods=["PUT"])
def assign_template(staff_id):

    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "JSON data required"}), 400

    template_id = data.get("template_id")

    if (
        isinstance(template_id, bool)
        or not isinstance(template_id, int)
        or template_id < 0
    ):
        return jsonify({
            "error": "template_id must be a non-negative integer"
        }), 400

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT staff_id, active
            FROM staff
            WHERE staff_id = ?
        """, (staff_id,))

        staff = cursor.fetchone()

        if not staff:
            return jsonify({"error": "Teacher not found"}), 404

        if staff["active"] == 0:
            return jsonify({
                "error": "Cannot assign template to an inactive teacher"
            }), 409

        cursor.execute("""
            UPDATE staff
            SET template_id = ?
            WHERE staff_id = ?
        """, (template_id, staff_id))

        connection.commit()

        return jsonify({
            "message": "Fingerprint template assigned successfully",
            "staff_id": staff_id,
            "template_id": template_id
        })

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "This template ID is already assigned to another teacher"
        }), 409

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()



# ==========================================
# DAILY ATTENDANCE HELPER
# ==========================================

def get_daily_attendance(cursor, selected_date):

    cursor.execute("""
        SELECT
            e.id,
            e.event_id,
            e.sequence_no,
            e.staff_id,
            s.name,
            e.event_type,
            e.timestamp_local,
            e.device_id,
            e.sync_status
        FROM attendance_events e
        JOIN staff s ON s.staff_id = e.staff_id
        WHERE substr(e.timestamp_local, 1, 10) = ?
        ORDER BY e.timestamp_local ASC, e.id ASC
    """, (selected_date,))

    events = cursor.fetchall()

    grouped = {}

    for event in events:

        staff_id = event["staff_id"]

        if staff_id not in grouped:
            grouped[staff_id] = {
                "staff_id": staff_id,
                "name": event["name"],
                "in_time": None,
                "out_time": None,
                "last_event": None,
                "event_count": 0
            }

        record = grouped[staff_id]

        record["event_count"] += 1
        record["last_event"] = event["event_type"]

        if event["event_type"] == "IN":
            if record["in_time"] is None:
                record["in_time"] = event["timestamp_local"]

        elif event["event_type"] == "OUT":
            record["out_time"] = event["timestamp_local"]

    attendance = []

    for record in grouped.values():

        if record["in_time"] is None:
            record["status"] = "Missing IN"

        elif record["last_event"] == "IN":
            record["status"] = "Missing OUT"

        else:
            record["status"] = "Completed"

        attendance.append(record)

    attendance.sort(
        key=lambda item: item["staff_id"]
    )

    return attendance


def get_missing_checkouts(cursor, selected_date):

    attendance = get_daily_attendance(
        cursor,
        selected_date
    )

    return [
        record
        for record in attendance
        if record["status"] == "Missing OUT"
    ]


# ==========================================
# DASHBOARD SUMMARY
# ==========================================

@app.route("/api/dashboard/summary")
def dashboard_summary():

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        today = date.today().isoformat()

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM staff
            WHERE active = 1
        """)

        active_staff = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM staff
        """)

        total_staff = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(DISTINCT staff_id) AS total
            FROM attendance_events
            WHERE substr(timestamp_local, 1, 10) = ?
            AND event_type = 'IN'
        """, (today,))

        today_in = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(DISTINCT staff_id) AS total
            FROM attendance_events
            WHERE substr(timestamp_local, 1, 10) = ?
            AND event_type = 'OUT'
        """, (today,))

        today_out = cursor.fetchone()["total"]

        missing = get_missing_checkouts(cursor, today)

        return jsonify({
            "date": today,
            "total_staff": total_staff,
            "active_staff": active_staff,
            "today_in": today_in,
            "today_out": today_out,
            "missing_checkouts": len(missing)
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()



# ==========================================
# DAILY ATTENDANCE
# ==========================================

@app.route("/api/attendance/daily")
def daily_attendance():

    selected_date = request.args.get(
        "date", date.today().isoformat()
    )

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        attendance = get_daily_attendance(
            cursor,
            selected_date
        )

        return jsonify({
            "date": selected_date,
            "total_records": len(attendance),
            "attendance": attendance
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()


# ==========================================
# HISTORICAL ATTENDANCE
# ==========================================

@app.route("/api/attendance/history")
def attendance_history():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    staff_id = request.args.get("staff_id")

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        query = """
            SELECT
                e.id,
                e.event_id,
                e.staff_id,
                s.name,
                e.event_type,
                e.timestamp_local,
                e.device_id,
                e.sync_status
            FROM attendance_events e
            JOIN staff s ON s.staff_id = e.staff_id
            WHERE 1=1
        """

        params = []

        if start_date:
            query += " AND substr(e.timestamp_local, 1, 10) >= ?"
            params.append(start_date)

        if end_date:
            query += " AND substr(e.timestamp_local, 1, 10) <= ?"
            params.append(end_date)

        if staff_id:
            query += " AND e.staff_id = ?"
            params.append(staff_id)

        query += " ORDER BY e.timestamp_local DESC, e.id DESC"

        cursor.execute(query, params)

        events = [dict(row) for row in cursor.fetchall()]

        return jsonify({
            "total_events": len(events),
            "attendance": events
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()



# ==========================================
# MISSING CHECKOUTS API
# ==========================================

@app.route("/api/attendance/missing-checkouts")
def missing_checkouts():

    selected_date = request.args.get(
        "date", date.today().isoformat()
    )

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        missing = get_missing_checkouts(
            cursor,
            selected_date
        )

        return jsonify({
            "date": selected_date,
            "total": len(missing),
            "missing_checkouts": missing
        })

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()



# ==========================================
# CSV EXPORT
# ==========================================

@app.route("/api/reports/attendance.csv")
def export_attendance():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    staff_id = request.args.get("staff_id")

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        query = """
            SELECT
                e.event_id,
                e.staff_id,
                s.name,
                e.event_type,
                e.timestamp_local,
                e.device_id,
                e.sync_status
            FROM attendance_events e
            JOIN staff s ON s.staff_id = e.staff_id
            WHERE 1=1
        """

        params = []

        if start_date:
            query += " AND substr(e.timestamp_local, 1, 10) >= ?"
            params.append(start_date)

        if end_date:
            query += " AND substr(e.timestamp_local, 1, 10) <= ?"
            params.append(end_date)

        if staff_id:
            query += " AND e.staff_id = ?"
            params.append(staff_id)

        query += " ORDER BY e.timestamp_local DESC"

        cursor.execute(query, params)

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Event ID",
            "Staff ID",
            "Teacher Name",
            "Event Type",
            "Timestamp",
            "Device ID",
            "Sync Status"
        ])

        for row in cursor.fetchall():
            writer.writerow(list(row))

        return Response(
            "\ufeff" + output.getvalue(),
            mimetype="text/csv",
            headers={
                "Content-Disposition":
                "attachment; filename=staffpulse_attendance.csv"
            }
        )

    except Exception as error:
        return jsonify({"error": str(error)}), 500

    finally:
        if connection:
            connection.close()


# ==========================================
# DATABASE STATUS
# ==========================================

@app.route("/api/database")
def database_check():

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM staff")
        staff_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM attendance_events")
        attendance_count = cursor.fetchone()[0]

        return jsonify({
            "database": "CONNECTED",
            "staff_count": staff_count,
            "attendance_count": attendance_count
        })

    except Exception as error:
        return jsonify({
            "database": "ERROR",
            "message": str(error)
        }), 500

    finally:
        if connection:
            connection.close()


# ==========================================
# ESP32 ATTENDANCE IMPORT
# ==========================================

@app.route("/api/events/import", methods=["POST"])
def import_events():

    data = request.get_json(silent=True) or {}
    events = data.get("events", [])

    if not isinstance(events, list) or not events:
        return jsonify({
            "success": False,
            "error": "No events received"
        }), 400

    connection = None

    imported = 0
    duplicates = 0
    rejected = []

    try:
        connection = get_connection()
        cursor = connection.cursor()

        for event in events:

            if not isinstance(event, dict):
                rejected.append({
                    "reason": "Invalid event"
                })
                continue

            required = [
                "event_id",
                "staff_id",
                "event_type",
                "timestamp_local",
                "device_id"
            ]

            if any(
                not isinstance(event.get(key), str)
                or not event.get(key).strip()
                for key in required
            ):
                rejected.append({
                    "event_id": event.get("event_id"),
                    "reason": "Missing or invalid required fields"
                })
                continue

            if event["event_type"] not in ("IN", "OUT"):
                rejected.append({
                    "event_id": event["event_id"],
                    "reason": "Invalid event type"
                })
                continue

            sequence_no = event.get("sequence_no")

            if sequence_no is not None and (
                isinstance(sequence_no, bool)
                or not isinstance(sequence_no, int)
                or sequence_no < 0
            ):
                rejected.append({
                    "event_id": event["event_id"],
                    "reason": "Invalid sequence number"
                })
                continue

            cursor.execute("""
                SELECT 1
                FROM attendance_events
                WHERE event_id = ?
            """, (event["event_id"],))

            if cursor.fetchone():
                duplicates += 1
                continue

            try:
                cursor.execute("""
                    INSERT INTO attendance_events (
                        event_id,
                        sequence_no,
                        staff_id,
                        event_type,
                        timestamp_local,
                        device_id,
                        sync_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'SYNCED')
                """, (
                    event["event_id"],
                    sequence_no,
                    event["staff_id"],
                    event["event_type"],
                    event["timestamp_local"],
                    event["device_id"]
                ))

                imported += 1

            except sqlite3.IntegrityError as error:
                rejected.append({
                    "event_id": event["event_id"],
                    "reason": str(error)
                })

        connection.commit()

        return jsonify({
            "success": True,
            "imported": imported,
            "duplicates": duplicates,
            "rejected": rejected
        })

    except Exception as error:

        if connection:
            connection.rollback()

        return jsonify({
            "success": False,
            "error": str(error)
        }), 500

    finally:
        if connection:
            connection.close()

# ==========================================
# WEBSITE USB SYNCHRONIZATION
# ==========================================

sync_lock = threading.Lock()


@app.route("/api/sync", methods=["POST"])
def synchronize_attendance():

    if not sync_lock.acquire(blocking=False):
        return jsonify({
            "success": False,
            "error": "Synchronization is already running."
        }), 409

    try:
        script_path = PROJECT_ROOT / "backend" / "sync_serial.py"

        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=70,
            cwd=str(PROJECT_ROOT)
        )

        output = result.stdout or ""
        errors = result.stderr or ""

        success = (
            "SYNCHRONIZATION FINISHED" in output
            or "No attendance records found." in output
        )

        return jsonify({
            "success": success,
            "message": (
                "Synchronization completed."
                if success
                else "Synchronization failed."
            ),
            "output": output,
            "errors": errors
        }), 200 if success else 500

    except subprocess.TimeoutExpired:
        return jsonify({
            "success": False,
            "error": "Synchronization timed out."
        }), 504

    except Exception as error:
        return jsonify({
            "success": False,
            "error": str(error)
        }), 500

    finally:
        sync_lock.release()

# ==========================================
# START SERVER
# ==========================================

if __name__ == "__main__":
    # Local-network mode: laptop hosts the database and dashboard.
    # ESP32 and administrator phone must be on the same trusted Wi-Fi.
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )
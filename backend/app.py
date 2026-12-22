
import csv
import io
import sqlite3
import subprocess
import sys
import threading

from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Flask, jsonify, request, Response, send_from_directory

from database import (
    get_connection,
    initialize_database,
    check_database
)

app = Flask(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_FOLDER = PROJECT_ROOT / "dashboard"

sync_lock = threading.Lock()


# ==========================================
# COMMON HELPERS
# ==========================================

def error(message, status=400):
    return jsonify({"success": False, "error": message}), status


def parse_timestamp(value):
    if not isinstance(value, str):
        return None

    try:
        parsed = datetime.fromisoformat(value.strip())

        if parsed.tzinfo is None:
            return None

        return parsed

    except ValueError:
        return None


def valid_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (ValueError, TypeError):
        return False


def get_all_events(cursor):
    cursor.execute("""
        SELECT
            e.id, e.event_id, e.sequence_no, e.staff_id,
            s.name, e.event_type, e.timestamp_local,
            e.device_id, e.sync_status
        FROM attendance_events e
        JOIN staff s ON s.staff_id = e.staff_id
        ORDER BY e.timestamp_local, e.id
    """)
    return cursor.fetchall()


def build_sessions(events):
    sessions = []
    states = {}

    for event in events:
        staff_id = event["staff_id"]
        event_time = parse_timestamp(event["timestamp_local"])

        if event_time is None:
            continue

        state = states.setdefault(staff_id, None)

        if event["event_type"] == "IN":

            # An old open session is treated as missed checkout
            # after 16 hours. No artificial OUT is created.
            if state is not None:
                elapsed = event_time - state["in_datetime"]

                if elapsed <= timedelta(hours=16):
                    continue

                state["status"] = "Missed OUT"
                sessions.append(state)

            states[staff_id] = {
                "staff_id": staff_id,
                "name": event["name"],
                "in_time": event["timestamp_local"],
                "out_time": None,
                "in_datetime": event_time,
                "out_datetime": None,
                "status": "Inside",
                "worked_minutes": 0
            }

        elif event["event_type"] == "OUT":

            if state is None:
                continue

            elapsed = event_time - state["in_datetime"]

            if elapsed.total_seconds() < 0:
                continue

            state["out_time"] = event["timestamp_local"]
            state["out_datetime"] = event_time
            state["worked_minutes"] = int(
                elapsed.total_seconds() // 60
            )
            state["status"] = "Completed"

            sessions.append(state)
            states[staff_id] = None

    for state in states.values():
        if state is not None:
            sessions.append(state)

    return sessions


def daily_records(cursor, selected_date):
    events = get_all_events(cursor)
    sessions = build_sessions(events)

    records = {}

    for session in sessions:
        session_date = session["in_time"][:10]

        if session_date != selected_date:
            continue

        staff_id = session["staff_id"]

        if staff_id not in records:
            records[staff_id] = {
                "staff_id": staff_id,
                "name": session["name"],
                "in_time": session["in_time"],
                "out_time": session["out_time"],
                "last_event": (
                    "IN" if session["status"] != "Completed" else "OUT"
                ),
                "event_count": 0,
                "sessions": [],
                "worked_minutes": 0,
                "status": session["status"]
            }

        record = records[staff_id]

        record["sessions"].append({
            "in_time": session["in_time"],
            "out_time": session["out_time"],
            "status": session["status"],
            "worked_minutes": session["worked_minutes"]
        })

        record["worked_minutes"] += session["worked_minutes"]

        if session["status"] != "Completed":
            record["status"] = session["status"]
            record["last_event"] = "IN"
            record["out_time"] = None
        else:
            record["last_event"] = "OUT"
            record["out_time"] = session["out_time"]

        record["event_count"] += 2 if session["out_time"] else 1

    return sorted(records.values(), key=lambda item: item["staff_id"])


def missing_records(cursor, selected_date):
    return [
        record for record in daily_records(cursor, selected_date)
        if record["status"] in ("Inside", "Missed OUT")
    ]


# ==========================================
# HOME AND DASHBOARD
# ==========================================

@app.route("/")
def home():
    return jsonify({
        "message": "STAFF_TRACK API IS RUNNING",
        "dashboard": "/dashboard"
    })


@app.route("/dashboard")
def dashboard():
    return send_from_directory(DASHBOARD_FOLDER, "index.html")


@app.route("/dashboard/<path:filename>")
def dashboard_files(filename):
    return send_from_directory(DASHBOARD_FOLDER, filename)


# ==========================================
# HEALTH
# ==========================================

@app.route("/api/health")
def health():
    return jsonify({
        "status": "OK",
        "message": "STAFF_TRACK backend is working"
    })


# ==========================================
# STAFF MANAGEMENT
# ==========================================

@app.route("/api/staff", methods=["GET"])
def get_staff():
    connection = get_connection()

    try:
        rows = connection.execute("""
            SELECT staff_id, name, active, template_id, created_at
            FROM staff
            ORDER BY created_at DESC
        """).fetchall()

        staff = [dict(row) for row in rows]

        return jsonify({
            "staff": staff,
            "total": len(staff)
        })

    finally:
        connection.close()


@app.route("/api/staff", methods=["POST"])
def add_staff():
    data = request.get_json(silent=True) or {}

    staff_id = data.get("staff_id")
    name = data.get("name")

    if not isinstance(staff_id, str) or not isinstance(name, str):
        return error("Staff ID and name must be text.")

    staff_id = staff_id.strip()
    name = name.strip()

    if not staff_id or not name:
        return error("Staff ID and name are required.")

    if len(staff_id) > 40 or len(name) > 100:
        return error("Staff ID or name is too long.")

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO staff (staff_id, name)
            VALUES (?, ?)
        """, (staff_id, name))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Teacher added successfully",
            "staff_id": staff_id,
            "name": name
        }), 201

    except sqlite3.IntegrityError:
        return error("Staff ID already exists.", 409)

    finally:
        connection.close()


@app.route("/api/staff/<path:staff_id>", methods=["PUT"])
def edit_staff(staff_id):
    data = request.get_json(silent=True) or {}
    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return error("A valid teacher name is required.")

    name = name.strip()

    if len(name) > 100:
        return error("Teacher name is too long.")

    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE staff
            SET name = ?
            WHERE staff_id = ?
        """, (name, staff_id))

        if cursor.rowcount == 0:
            return error("Teacher not found.", 404)

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Teacher updated successfully"
        })

    finally:
        connection.close()


@app.route("/api/staff/<path:staff_id>/deactivate", methods=["PUT"])
def deactivate_staff(staff_id):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE staff
            SET active = 0, template_id = NULL
            WHERE staff_id = ? AND active = 1
        """, (staff_id,))

        if cursor.rowcount == 0:
            return error("Teacher not found or already inactive.", 404)

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Teacher deactivated successfully"
        })

    finally:
        connection.close()


@app.route("/api/staff/<path:staff_id>/reactivate", methods=["PUT"])
def reactivate_staff(staff_id):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE staff
            SET active = 1
            WHERE staff_id = ? AND active = 0
        """, (staff_id,))

        if cursor.rowcount == 0:
            return error("Teacher not found or already active.", 404)

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Teacher reactivated successfully"
        })

    finally:
        connection.close()


@app.route("/api/staff/<path:staff_id>/template", methods=["PUT"])
def assign_template(staff_id):
    data = request.get_json(silent=True) or {}
    template_id = data.get("template_id")

    if (
        isinstance(template_id, bool)
        or not isinstance(template_id, int)
        or template_id < 1
    ):
        return error("Template ID must be a positive integer.")

    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE staff
            SET template_id = ?
            WHERE staff_id = ? AND active = 1
        """, (template_id, staff_id))

        if cursor.rowcount == 0:
            return error("Active teacher not found.", 404)

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Template assigned successfully",
            "template_id": template_id
        })

    except sqlite3.IntegrityError:
        return error("Template ID is already assigned.", 409)

    finally:
        connection.close()


# ==========================================
# DAILY ATTENDANCE
# ==========================================

@app.route("/api/attendance/daily")
def daily_attendance():
    selected_date = request.args.get(
        "date", date.today().isoformat()
    )

    if not valid_date(selected_date):
        return error("Invalid date.")

    connection = get_connection()

    try:
        records = daily_records(connection.cursor(), selected_date)

        return jsonify({
            "date": selected_date,
            "total_records": len(records),
            "attendance": records
        })

    finally:
        connection.close()


@app.route("/api/attendance/missing-checkouts")
def missing_checkouts():
    selected_date = request.args.get(
        "date", date.today().isoformat()
    )

    if not valid_date(selected_date):
        return error("Invalid date.")

    connection = get_connection()

    try:
        records = missing_records(connection.cursor(), selected_date)

        return jsonify({
            "date": selected_date,
            "total": len(records),
            "missing_checkouts": records
        })

    finally:
        connection.close()


# ==========================================
# DASHBOARD SUMMARY
# ==========================================

@app.route("/api/dashboard/summary")
def dashboard_summary():
    connection = get_connection()

    try:
        cursor = connection.cursor()
        today = date.today().isoformat()

        active = cursor.execute("""
            SELECT COUNT(*) FROM staff WHERE active = 1
        """).fetchone()[0]

        total = cursor.execute("""
            SELECT COUNT(*) FROM staff
        """).fetchone()[0]

        records = daily_records(cursor, today)

        checked_in = sum(
            1 for item in records
            if item["status"] in ("Inside", "Missed OUT")
        )

        checked_out = sum(
            1 for item in records
            if item["status"] == "Completed"
        )

        missing = missing_records(cursor, today)

        return jsonify({
            "date": today,
            "total_staff": total,
            "active_staff": active,
            "today_in": checked_in,
            "today_out": checked_out,
            "missing_checkouts": len(missing)
        })

    finally:
        connection.close()


# ==========================================
# ATTENDANCE HISTORY
# ==========================================

@app.route("/api/attendance/history")
def attendance_history():
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    staff_id = request.args.get("staff_id")

    if start_date and not valid_date(start_date):
        return error("Invalid start date.")

    if end_date and not valid_date(end_date):
        return error("Invalid end date.")

    if start_date and end_date and start_date > end_date:
        return error("Start date cannot be after end date.")

    connection = get_connection()

    try:
        query = """
            SELECT
                e.id, e.event_id, e.staff_id, s.name,
                e.event_type, e.timestamp_local,
                e.device_id, e.sync_status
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

        rows = connection.execute(query, params).fetchall()

        return jsonify({
            "total_events": len(rows),
            "attendance": [dict(row) for row in rows]
        })

    finally:
        connection.close()


# ==========================================
# CSV REPORT
# ==========================================

@app.route("/api/reports/attendance.csv")
def export_attendance():
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    staff_id = request.args.get("staff_id")

    if start_date and not valid_date(start_date):
        return error("Invalid start date.")

    if end_date and not valid_date(end_date):
        return error("Invalid end date.")

    connection = get_connection()

    try:
        query = """
            SELECT e.event_id, e.staff_id, s.name,
                   e.event_type, e.timestamp_local,
                   e.device_id, e.sync_status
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

        query += " ORDER BY e.timestamp_local"

        rows = connection.execute(query, params).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Event ID", "Staff ID", "Teacher Name",
            "Event Type", "Timestamp", "Device ID", "Sync Status"
        ])

        for row in rows:
            safe_row = list(row)

            # Prevent spreadsheet formula execution.
            safe_row[2] = str(safe_row[2])

            if safe_row[2].startswith(("=", "+", "-", "@")):
                safe_row[2] = "'" + safe_row[2]

            writer.writerow(safe_row)

        return Response(
            "\ufeff" + output.getvalue(),
            mimetype="text/csv",
            headers={
                "Content-Disposition":
                "attachment; filename=stafftrack_attendance.csv"
            }
        )

    finally:
        connection.close()


# ==========================================
# DATABASE STATUS
# ==========================================

@app.route("/api/database")
def database_status():
    connection = get_connection()

    try:
        staff_count = connection.execute(
            "SELECT COUNT(*) FROM staff"
        ).fetchone()[0]

        event_count = connection.execute(
            "SELECT COUNT(*) FROM attendance_events"
        ).fetchone()[0]

        return jsonify({
            "database": "CONNECTED",
            "integrity": check_database(),
            "staff_count": staff_count,
            "attendance_count": event_count
        })

    finally:
        connection.close()


# ==========================================
# ESP32 EVENT IMPORT
# ==========================================

@app.route("/api/events/import", methods=["POST"])
def import_events():
    data = request.get_json(silent=True) or {}
    events = data.get("events")

    if not isinstance(events, list) or not events:
        return error("A non-empty events list is required.")

    if len(events) > 10000:
        return error("Too many events in one request.", 413)

    connection = get_connection()

    imported = 0
    duplicates = 0
    rejected = []

    try:
        cursor = connection.cursor()

        for event in events:

            if not isinstance(event, dict):
                rejected.append({"reason": "Invalid event object"})
                continue

            required = (
                "event_id", "staff_id", "event_type",
                "timestamp_local", "device_id"
            )

            if any(
                not isinstance(event.get(key), str)
                or not event[key].strip()
                for key in required
            ):
                rejected.append({
                    "event_id": event.get("event_id"),
                    "reason": "Missing required fields"
                })
                continue

            event_id = event["event_id"].strip()
            staff_id = event["staff_id"].strip()
            event_type = event["event_type"].strip().upper()
            device_id = event["device_id"].strip()
            timestamp = event["timestamp_local"].strip()

            if len(event_id) > 120 or len(staff_id) > 40:
                rejected.append({
                    "event_id": event_id,
                    "reason": "Identifier too long"
                })
                continue

            if event_type not in ("IN", "OUT"):
                rejected.append({
                    "event_id": event_id,
                    "reason": "Invalid event type"
                })
                continue

            event_time = parse_timestamp(timestamp)

            if event_time is None:
                rejected.append({
                    "event_id": event_id,
                    "reason": "Invalid timestamp or missing timezone"
                })
                continue

            sequence = event.get("sequence_no")

            if sequence is not None and (
                isinstance(sequence, bool)
                or not isinstance(sequence, int)
                or sequence < 0
            ):
                rejected.append({
                    "event_id": event_id,
                    "reason": "Invalid sequence number"
                })
                continue

            existing = cursor.execute("""
                SELECT 1 FROM attendance_events WHERE event_id = ?
            """, (event_id,)).fetchone()

            if existing:
                duplicates += 1
                continue

            teacher = cursor.execute("""
                SELECT active FROM staff WHERE staff_id = ?
            """, (staff_id,)).fetchone()

            if not teacher or teacher["active"] != 1:
                rejected.append({
                    "event_id": event_id,
                    "reason": "Unknown or inactive teacher"
                })
                continue

            previous = cursor.execute("""
                SELECT event_type, timestamp_local
                FROM attendance_events
                WHERE staff_id = ?
                ORDER BY timestamp_local DESC, id DESC
                LIMIT 1
            """, (staff_id,)).fetchone()

            if previous:
                previous_time = parse_timestamp(
                    previous["timestamp_local"]
                )

                if previous_time is None or event_time < previous_time:
                    rejected.append({
                        "event_id": event_id,
                        "reason": "Event timestamp is earlier than previous event"
                    })
                    continue

                elapsed = event_time - previous_time

                if previous["event_type"] == event_type:
                    if event_type == "IN" and elapsed > timedelta(hours=16):
                        pass
                    else:
                        rejected.append({
                            "event_id": event_id,
                            "reason": (
                                "ALREADY IN" if event_type == "IN"
                                else "NOT CHECKED IN"
                            )
                        })
                        continue

            elif event_type == "OUT":
                rejected.append({
                    "event_id": event_id,
                    "reason": "NOT CHECKED IN"
                })
                continue

            try:
                cursor.execute("""
                    INSERT INTO attendance_events (
                        event_id, sequence_no, staff_id,
                        event_type, timestamp_local,
                        device_id, sync_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'SYNCED')
                """, (
                    event_id, sequence, staff_id,
                    event_type, timestamp, device_id
                ))

                imported += 1

            except sqlite3.IntegrityError:
                rejected.append({
                    "event_id": event_id,
                    "reason": "Database constraint rejected event"
                })

        connection.commit()

        return jsonify({
            "success": len(rejected) == 0,
            "imported": imported,
            "duplicates": duplicates,
            "rejected_count": len(rejected),
            "rejected": rejected
        }), 200 if not rejected else 207

    except Exception:
        connection.rollback()
        app.logger.exception("Event import failed")
        return error("Event import failed. Check the server log.", 500)

    finally:
        connection.close()


# ==========================================
# USB SYNCHRONIZATION
# ==========================================

@app.route("/api/sync", methods=["POST"])
def synchronize_attendance():

    if not sync_lock.acquire(blocking=False):
        return error("Synchronization is already running.", 409)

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

        success = (
            result.returncode == 0
            and (
                "SYNCHRONIZATION FINISHED" in output
                or "No attendance records found." in output
            )
        )

        return jsonify({
            "success": success,
            "message": (
                "Synchronization completed."
                if success else "Synchronization failed."
            ),
            "output": output,
            "errors": result.stderr or ""
        }), 200 if success else 500

    except subprocess.TimeoutExpired:
        return error("Synchronization timed out.", 504)

    except Exception:
        app.logger.exception("USB synchronization failed")
        return error("USB synchronization failed.", 500)

    finally:
        sync_lock.release()


# ==========================================
# STARTUP
# ==========================================

if __name__ == "__main__":
    initialize_database()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True
    )

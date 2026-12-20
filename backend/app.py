import sqlite3
from flask import Flask, jsonify, request
from database import get_connection

app = Flask(__name__)


# ==========================================
# HOME
# ==========================================

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "STAFF-TRACK API IS RUNNING"
    })


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/api/health", methods=["GET"])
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

    data = request.get_json()

    if not data:
        return jsonify({"error": "JSON data required"}), 400

    staff_id = data.get("staff_id")
    name = data.get("name")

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
# GET ALL TEACHERS
# ==========================================

@app.route("/api/staff", methods=["GET"])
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
            return jsonify({
                "error": "Teacher not found"
            }), 404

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
# ASSIGN FINGERPRINT TEMPLATE ID
# ==========================================

@app.route("/api/staff/<staff_id>/template", methods=["PUT"])
def assign_template(staff_id):

    data = request.get_json()

    if not data:
        return jsonify({"error": "JSON data required"}), 400

    template_id = data.get("template_id")

    if template_id is None:
        return jsonify({"error": "template_id is required"}), 400

    if isinstance(template_id, bool) or not isinstance(template_id, int) or template_id < 0:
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
# DATABASE CONNECTION TEST
# ==========================================

@app.route("/api/database", methods=["GET"])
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
# START SERVER
# ==========================================

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
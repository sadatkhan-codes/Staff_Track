
import sqlite3
from pathlib import Path
from datetime import datetime

# ==========================================
# STAFF_TRACK DATABASE CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_PATH = PROJECT_ROOT / "data" / "staffpulse.db"

DATABASE_TIMEOUT = 30


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=DATABASE_TIMEOUT
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")

    return connection


# ==========================================
# SAFE COLUMN MIGRATION
# ==========================================

def add_column_if_missing(
    connection,
    table,
    column,
    definition
):

    columns = connection.execute(
        f"PRAGMA table_info({table})"
    ).fetchall()

    existing = {
        row["name"]
        for row in columns
    }

    if column not in existing:

        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("BEGIN IMMEDIATE")

        # --------------------------------------
        # STAFF
        # --------------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS staff (

                staff_id TEXT PRIMARY KEY,

                name TEXT NOT NULL,

                active INTEGER NOT NULL DEFAULT 1
                    CHECK(active IN (0, 1)),

                template_id INTEGER UNIQUE,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP

            )
        """)

        # --------------------------------------
        # ATTENDANCE EVENTS
        # --------------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance_events (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                event_id TEXT NOT NULL UNIQUE,

                sequence_no INTEGER,

                staff_id TEXT NOT NULL,

                event_type TEXT NOT NULL
                    CHECK(event_type IN ('IN', 'OUT')),

                timestamp_local TEXT NOT NULL,

                device_id TEXT NOT NULL,

                sync_status TEXT DEFAULT 'SYNCED',

                received_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (staff_id)
                    REFERENCES staff(staff_id)

            )
        """)

        # --------------------------------------
        # ATTENDANCE CORRECTIONS
        # --------------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance_corrections (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                event_id TEXT NOT NULL,

                admin_user TEXT NOT NULL,

                before_value TEXT NOT NULL,

                after_value TEXT NOT NULL,

                reason TEXT NOT NULL,

                corrected_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (event_id)
                    REFERENCES attendance_events(event_id)

            )
        """)

        # --------------------------------------
        # CLOCK AUDIT
        # --------------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clock_audit (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                old_rtc_time TEXT NOT NULL,

                new_rtc_time TEXT NOT NULL,

                admin_user TEXT NOT NULL,

                reason TEXT NOT NULL,

                changed_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP

            )
        """)

        # ======================================
        # NEW UPGRADE FIELDS
        # ======================================

        # Teacher code is kept separate from the
        # immutable historical staff_id.

        add_column_if_missing(
            connection,
            "staff",
            "teacher_code",
            "TEXT"
        )

        add_column_if_missing(
            connection,
            "staff",
            "fingerprint_status",
            "TEXT NOT NULL DEFAULT 'NOT_REGISTERED'"
        )

        add_column_if_missing(
            connection,
            "staff",
            "updated_at",
            "TEXT"
        )

        # Existing teachers receive their
        # previous staff_id as their initial code.

        cursor.execute("""
            UPDATE staff
            SET teacher_code = staff_id
            WHERE teacher_code IS NULL
        """)

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_staff_teacher_code
            ON staff(teacher_code)
        """)

        # ======================================
        # DEVICE REGISTRY
        # ======================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS devices (

                device_id TEXT PRIMARY KEY,

                device_name TEXT,

                last_seen TEXT,

                last_sync TEXT,

                status TEXT NOT NULL DEFAULT 'UNKNOWN'

            )
        """)

        # ======================================
        # FINGERPRINT JOBS
        # ======================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fingerprint_jobs (

                job_id TEXT PRIMARY KEY,

                staff_id TEXT NOT NULL,

                operation TEXT NOT NULL,

                status TEXT NOT NULL,

                template_id INTEGER,

                message TEXT,

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL,

                FOREIGN KEY (staff_id)
                    REFERENCES staff(staff_id)

            )
        """)

        # ======================================
        # ADMIN AUDIT
        # ======================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_audit (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                action TEXT NOT NULL,

                entity_type TEXT,

                entity_id TEXT,

                before_value TEXT,

                after_value TEXT,

                reason TEXT,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP

            )
        """)

        # ======================================
        # PURGE HISTORY
        # ======================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS purge_history (

                purge_id TEXT PRIMARY KEY,

                cutoff_date TEXT NOT NULL,

                deleted_count INTEGER NOT NULL,

                backup_path TEXT NOT NULL,

                status TEXT NOT NULL,

                created_at TEXT NOT NULL

            )
        """)

        # ======================================
        # SYNC STATE
        # ======================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sync_state (

                device_id TEXT PRIMARY KEY,

                last_sequence INTEGER NOT NULL DEFAULT 0,

                last_sync TEXT,

                status TEXT NOT NULL DEFAULT 'UNKNOWN'

            )
        """)

        # ======================================
        # INDEXES
        # ======================================

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_staff
            ON attendance_events(staff_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_timestamp
            ON attendance_events(timestamp_local)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_staff_timestamp
            ON attendance_events(staff_id, timestamp_local)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_device
            ON attendance_events(device_id, sequence_no)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_fingerprint_jobs_staff
            ON fingerprint_jobs(staff_id)
        """)

        connection.commit()

        print("================================")
        print("STAFF_TRACK DATABASE READY")
        print("================================")
        print(f"Database: {DATABASE_PATH}")

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# ==========================================
# DATABASE HEALTH
# ==========================================

def check_database():

    connection = get_connection()

    try:

        result = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        return result[0] == "ok"

    finally:

        connection.close()


# ==========================================
# DATABASE STATISTICS
# ==========================================

def get_database_statistics():

    connection = get_connection()

    try:

        staff_count = connection.execute("""
            SELECT COUNT(*) FROM staff
        """).fetchone()[0]

        active_count = connection.execute("""
            SELECT COUNT(*)
            FROM staff
            WHERE active = 1
        """).fetchone()[0]

        attendance_count = connection.execute("""
            SELECT COUNT(*) FROM attendance_events
        """).fetchone()[0]

        return {

            "total_teachers": staff_count,

            "active_teachers": active_count,

            "attendance_events": attendance_count,

            "integrity": check_database()

        }

    finally:

        connection.close()


# ==========================================
# DIRECT EXECUTION
# ==========================================

if __name__ == "__main__":

    initialize_database()

    print(
        "DATABASE INTEGRITY:",
        "OK" if check_database() else "FAILED"
    )

    print(get_database_statistics())

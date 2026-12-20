import sqlite3
from pathlib import Path

# ==========================================
# STAFF-TRACK DATABASE CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_PATH = PROJECT_ROOT / "data" / "staffpulse.db"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ==========================================
# DATABASE TABLE CREATION
# ==========================================

def initialize_database():

    connection = get_connection()

    cursor = connection.cursor()

    # --------------------------------------
    # TABLE 1: STAFF
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS staff (

            staff_id TEXT PRIMARY KEY,

            name TEXT NOT NULL,

            active INTEGER NOT NULL DEFAULT 1
                CHECK(active IN (0, 1)),

            template_id INTEGER UNIQUE,

            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

        )
    """)

    # --------------------------------------
    # TABLE 2: ATTENDANCE EVENTS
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

            received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (staff_id)
                REFERENCES staff(staff_id)

        )
    """)

    # --------------------------------------
    # TABLE 3: ATTENDANCE CORRECTIONS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance_corrections (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            event_id TEXT NOT NULL,

            admin_user TEXT NOT NULL,

            before_value TEXT NOT NULL,

            after_value TEXT NOT NULL,

            reason TEXT NOT NULL,

            corrected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (event_id)
                REFERENCES attendance_events(event_id)

        )
    """)

    # --------------------------------------
    # TABLE 4: CLOCK AUDIT
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clock_audit (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            old_rtc_time TEXT NOT NULL,

            new_rtc_time TEXT NOT NULL,

            admin_user TEXT NOT NULL,

            reason TEXT NOT NULL,

            changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

        )
    """)

    # --------------------------------------
    # DATABASE INDEXES
    # --------------------------------------

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_attendance_staff
        ON attendance_events(staff_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_attendance_timestamp
        ON attendance_events(timestamp_local)
    """)

    connection.commit()

    connection.close()

    print("STAFF-TRACK DATABASE INITIALIZED")
    print(f"Database location: {DATABASE_PATH}")


# ==========================================
# RUN DATABASE INITIALIZATION
# ==========================================

if __name__ == "__main__":

    initialize_database()
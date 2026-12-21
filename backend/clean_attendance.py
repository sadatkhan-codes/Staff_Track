import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "staffpulse.db"

connection = sqlite3.connect(DB_PATH)
connection.execute("PRAGMA foreign_keys = ON")

try:
    connection.execute("BEGIN")

    connection.execute("DELETE FROM attendance_corrections")
    connection.execute("DELETE FROM attendance_events")

    connection.execute("""
        DELETE FROM sqlite_sequence
        WHERE name IN (
            'attendance_events',
            'attendance_corrections'
        )
    """)

    connection.commit()

    teachers = connection.execute(
        "SELECT COUNT(*) FROM staff"
    ).fetchone()[0]

    attendance = connection.execute(
        "SELECT COUNT(*) FROM attendance_events"
    ).fetchone()[0]

    print("\nDATABASE CLEANED SUCCESSFULLY")
    print("Remaining teachers:", teachers)
    print("Remaining attendance:", attendance)

except Exception as error:
    connection.rollback()
    print("CLEANUP FAILED:", error)

finally:
    connection.close()
import sqlite3
from pathlib import Path

DATABASE_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "staffpulse.db"
)

connection = sqlite3.connect(DATABASE_PATH)

cursor = connection.cursor()

cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""")

tables = cursor.fetchall()

print("\n========== STAFF-TRACK DATABASE ==========\n")

for table in tables:
    print("TABLE:", table[0])

print("\n========== TABLE VERIFICATION ==========\n")

expected_tables = [
    "staff",
    "attendance_events",
    "attendance_corrections",
    "clock_audit"
]

actual_tables = [table[0] for table in tables]

for table in expected_tables:
    if table in actual_tables:
        print(f"{table}: VERIFIED")
    else:
        print(f"{table}: MISSING")

connection.close()

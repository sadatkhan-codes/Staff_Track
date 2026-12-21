import sqlite3

connection = sqlite3.connect("data/staffpulse.db")

print("\nATTENDANCE TABLES")

tables = connection.execute("""
    SELECT name, sql
    FROM sqlite_master
    WHERE type = 'table'
    AND name IN ('attendance_events', 'attendance_corrections')
""").fetchall()

for table in tables:
    print("\n", table)

print("\nCORRECTION TABLE FOREIGN KEYS")

foreign_keys = connection.execute(
    "PRAGMA foreign_key_list(attendance_corrections)"
).fetchall()

for key in foreign_keys:
    print(key)

connection.close()
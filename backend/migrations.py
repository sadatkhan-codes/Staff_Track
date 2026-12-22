
import sqlite3
import shutil

from datetime import datetime
from pathlib import Path

from database import (
    DATABASE_PATH,
    initialize_database,
    check_database
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent

BACKUP_FOLDER = PROJECT_ROOT / "backups"


# ==========================================
# CREATE SAFE DATABASE BACKUP
# ==========================================

def create_database_backup():

    if not DATABASE_PATH.exists():

        print("No existing database found.")
        print("A new database will be created.")

        return None

    BACKUP_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    backup_path = (
        BACKUP_FOLDER /
        f"staffpulse_pre_migration_{timestamp}.db"
    )

    source = sqlite3.connect(
        str(DATABASE_PATH)
    )

    destination = sqlite3.connect(
        str(backup_path)
    )

    try:

        source.backup(destination)

        destination.commit()

    finally:

        destination.close()
        source.close()

    if not backup_path.exists():

        raise RuntimeError(
            "Database backup creation failed."
        )

    if backup_path.stat().st_size == 0:

        raise RuntimeError(
            "Database backup is empty."
        )

    print("DATABASE BACKUP CREATED")
    print(backup_path)

    return backup_path


# ==========================================
# RUN MIGRATIONS
# ==========================================

def run_migrations():

    print("================================")
    print("STAFF_TRACK DATABASE MIGRATION")
    print("================================")

    backup_path = create_database_backup()

    try:

        initialize_database()

        if not check_database():

            raise RuntimeError(
                "Database integrity check failed."
            )

        print("MIGRATION SUCCESSFUL")

        return {

            "success": True,

            "backup": (
                str(backup_path)
                if backup_path else None
            )

        }

    except Exception:

        print("MIGRATION FAILED")

        raise


# ==========================================
# MAIN
# ==========================================

if __name__ == "__main__":

    result = run_migrations()

    print(result)

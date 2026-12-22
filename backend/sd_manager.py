
import json
import os
import shutil
import tempfile

from datetime import datetime
from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MIRROR_FOLDER = PROJECT_ROOT / "data" / "sd_mirror"

QUEUE_FILE = MIRROR_FOLDER / "attendance_queue.jsonl"

REGISTRY_FILE = MIRROR_FOLDER / "staff_registry.json"

BACKUP_FOLDER = PROJECT_ROOT / "backups"


# ==========================================
# DIRECTORY INITIALIZATION
# ==========================================

def initialize_sd_mirror():

    MIRROR_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    BACKUP_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    if not QUEUE_FILE.exists():

        QUEUE_FILE.write_text(
            "",
            encoding="utf-8"
        )

    if not REGISTRY_FILE.exists():

        atomic_write_json(
            REGISTRY_FILE,
            {}
        )


# ==========================================
# JSON VALIDATION
# ==========================================

def validate_event(event):

    if not isinstance(event, dict):

        return False

    required = [
        "event_id",
        "staff_id",
        "event_type",
        "timestamp_local",
        "device_id"
    ]

    if not all(
        key in event
        for key in required
    ):

        return False

    if event["event_type"] not in ("IN", "OUT"):

        return False

    if not all(
        isinstance(event[key], str) and event[key].strip()
        for key in required
    ):

        return False

    if len(event["event_id"]) > 128:

        return False

    if len(event["staff_id"]) > 40:

        return False

    try:

        timestamp = datetime.fromisoformat(
            event["timestamp_local"]
        )

        if timestamp.tzinfo is None:

            return False

    except ValueError:

        return False

    return True


# ==========================================
# READ JSONL WITH CORRUPT-LINE RECOVERY
# ==========================================

def read_queue():

    initialize_sd_mirror()

    valid_events = []

    corrupt_lines = []

    with QUEUE_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        for line_number, line in enumerate(
            file,
            start=1
        ):

            line = line.strip()

            if not line:
                continue

            try:

                event = json.loads(line)

                if not validate_event(event):

                    raise ValueError(
                        "Invalid event structure."
                    )

                valid_events.append(event)

            except (
                json.JSONDecodeError,
                ValueError
            ):

                corrupt_lines.append({

                    "line": line_number,

                    "content": line

                })

    return {

        "events": valid_events,

        "valid_count": len(valid_events),

        "corrupt_count": len(corrupt_lines),

        "corrupt_lines": corrupt_lines

    }


# ==========================================
# SAFE BACKUP
# ==========================================

def backup_file(path):

    path = Path(path)

    if not path.exists():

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
        f"{path.stem}_{timestamp}{path.suffix}.bak"
    )

    shutil.copy2(
        path,
        backup_path
    )

    if not backup_path.exists():

        raise RuntimeError(
            "File backup failed."
        )

    if backup_path.stat().st_size != path.stat().st_size:

        raise RuntimeError(
            "Backup verification failed."
        )

    return backup_path


# ==========================================
# ATOMIC FILE REPLACEMENT
# ==========================================

def atomic_write_text(path, content):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fd, temporary_path = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent)
    )

    try:

        with os.fdopen(
            fd,
            "w",
            encoding="utf-8",
            newline="\n"
        ) as file:

            file.write(content)

            file.flush()

            os.fsync(file.fileno())

        # Verify temporary file before replacement.

        with open(
            temporary_path,
            "r",
            encoding="utf-8"
        ) as file:

            verification = file.read()

        if verification != content:

            raise RuntimeError(
                "Temporary file verification failed."
            )

        # Replace only after verification.

        os.replace(
            temporary_path,
            path
        )

    finally:

        if os.path.exists(temporary_path):

            os.remove(temporary_path)


# ==========================================
# ATOMIC JSON WRITE
# ==========================================

def atomic_write_json(path, data):

    content = json.dumps(
        data,
        indent=4,
        ensure_ascii=False
    )

    atomic_write_text(
        path,
        content + "\n"
    )


# ==========================================
# REWRITE ATTENDANCE QUEUE
# ==========================================

def rewrite_queue(events):

    for event in events:

        if not validate_event(event):

            raise ValueError(
                "Queue contains an invalid event."
            )

    # Verify unique event IDs.

    event_ids = [
        event["event_id"]
        for event in events
    ]

    if len(event_ids) != len(set(event_ids)):

        raise ValueError(
            "Duplicate event IDs detected."
        )

    content = "".join(
        json.dumps(
            event,
            separators=(",", ":"),
            ensure_ascii=False
        ) + "\n"
        for event in events
    )

    backup = backup_file(
        QUEUE_FILE
    )

    atomic_write_text(
        QUEUE_FILE,
        content
    )

    return {

        "success": True,

        "event_count": len(events),

        "backup": (
            str(backup) if backup else None
        )

    }


# ==========================================
# APPEND EVENT TO MIRROR
# ==========================================

def append_event(event):

    if not validate_event(event):

        raise ValueError(
            "Invalid attendance event."
        )

    current = read_queue()

    existing_ids = {
        item["event_id"]
        for item in current["events"]
    }

    if event["event_id"] in existing_ids:

        return {

            "success": True,

            "duplicate": True,

            "message": "Event already exists."

        }

    events = current["events"]

    events.append(event)

    return rewrite_queue(events)


# ==========================================
# STAFF REGISTRY
# ==========================================

def read_registry():

    initialize_sd_mirror()

    try:

        with REGISTRY_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:

            registry = json.load(file)

        if not isinstance(registry, dict):

            raise ValueError(
                "Registry must be a JSON object."
            )

        return registry

    except (
        json.JSONDecodeError,
        ValueError
    ) as error:

        raise RuntimeError(
            f"Staff registry is corrupt: {error}"
        ) from error


# ==========================================
# UPDATE REGISTRY ENTRY
# ==========================================

def update_registry(staff_id, name, template_id=None):

    if not staff_id or not name:

        raise ValueError(
            "Staff ID and name are required."
        )

    registry = read_registry()

    if template_id is not None:

        if (
            isinstance(template_id, bool) or
            not isinstance(template_id, int) or
            not 1 <= template_id <= 20
        ):

            raise ValueError(
                "Invalid fingerprint template ID."
            )

        for existing_id, item in registry.items():

            if (
                existing_id != staff_id and
                item.get("template_id") == template_id
            ):

                raise ValueError(
                    "Fingerprint slot already assigned."
                )

    registry[staff_id] = {

        "staff_id": staff_id,

        "name": name,

        "template_id": template_id,

        "updated_at": datetime.now().astimezone().isoformat()

    }

    backup_file(REGISTRY_FILE)

    atomic_write_json(
        REGISTRY_FILE,
        registry
    )

    return registry[staff_id]


# ==========================================
# STORAGE INFORMATION
# ==========================================

def get_storage_information():

    initialize_sd_mirror()

    usage = shutil.disk_usage(
        MIRROR_FOLDER
    )

    total = usage.total

    used = usage.used

    free = usage.free

    percentage = (
        round(free / total * 100, 2)
        if total else 0
    )

    return {

        # This is the laptop's mirror storage,
        # NOT the ESP32 MicroSD card.

        "source": "LOCAL_MIRROR_DISK",

        "device_sd_available": False,

        "total_bytes": total,

        "used_bytes": used,

        "free_bytes": free,

        "total_gb": round(
            total / (1024 ** 3), 2
        ),

        "used_gb": round(
            used / (1024 ** 3), 2
        ),

        "free_gb": round(
            free / (1024 ** 3), 2
        ),

        "free_percentage": percentage

    }


# ==========================================
# QUEUE SUMMARY
# ==========================================

def get_queue_summary():

    result = read_queue()

    return {

        "total_events": result["valid_count"],

        "corrupt_lines": result["corrupt_count"],

        "queue_file": str(QUEUE_FILE),

        "storage": get_storage_information()

    }


# ==========================================
# MAIN TEST
# ==========================================

if __name__ == "__main__":

    initialize_sd_mirror()

    print("STAFF_TRACK SD MIRROR")
    print("=====================")

    print(
        json.dumps(
            get_queue_summary(),
            indent=4
        )
    )

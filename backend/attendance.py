
from datetime import datetime, date, timedelta


# ==========================================
# TIMESTAMP VALIDATION
# ==========================================

def parse_timestamp(value):

    if not isinstance(value, str):
        return None

    try:

        result = datetime.fromisoformat(
            value.strip()
        )

        if result.tzinfo is None:
            return None

        return result

    except (ValueError, TypeError):

        return None


# ==========================================
# ATTENDANCE STATE
# ==========================================

def get_last_state(events):

    if not events:
        return None

    ordered = sorted(
        events,
        key=lambda event: (
            event["timestamp_local"],
            event.get("id", 0)
        )
    )

    return ordered[-1]["event_type"]


# ==========================================
# VALIDATE NEXT PUNCH
# ==========================================

def validate_punch(events, event_type, timestamp):

    event_type = event_type.upper()

    if event_type not in ("IN", "OUT"):

        return False, "INVALID EVENT TYPE"

    event_time = parse_timestamp(timestamp)

    if event_time is None:

        return False, "INVALID TIMESTAMP"

    if not events:

        if event_type == "OUT":

            return False, "NOT CHECKED IN"

        return True, "CHECK IN ALLOWED"

    ordered = sorted(
        events,
        key=lambda event: (
            event["timestamp_local"],
            event.get("id", 0)
        )
    )

    previous = ordered[-1]

    previous_time = parse_timestamp(
        previous["timestamp_local"]
    )

    if previous_time is None:

        return False, "PREVIOUS TIMESTAMP INVALID"

    if event_time < previous_time:

        return False, "EVENT TIME IS EARLIER THAN LAST EVENT"

    previous_type = previous["event_type"]

    if previous_type == event_type:

        if event_type == "IN":

            return False, "ALREADY IN"

        return False, "NOT CHECKED IN"

    return True, "PUNCH ALLOWED"


# ==========================================
# BUILD ATTENDANCE SESSIONS
# ==========================================

def build_sessions(events):

    ordered = sorted(
        events,
        key=lambda event: (
            event["timestamp_local"],
            event.get("id", 0)
        )
    )

    sessions = []

    current = {}

    for event in ordered:

        event_time = parse_timestamp(
            event["timestamp_local"]
        )

        if event_time is None:
            continue

        staff_id = event["staff_id"]

        if event["event_type"] == "IN":

            if staff_id in current:

                previous = current.pop(staff_id)

                previous["status"] = "Missed OUT"

                sessions.append(previous)

            current[staff_id] = {

                "staff_id": staff_id,

                "in_time": event["timestamp_local"],

                "out_time": None,

                "status": "Inside",

                "worked_minutes": 0

            }

        elif event["event_type"] == "OUT":

            if staff_id not in current:
                continue

            session = current.pop(staff_id)

            in_time = parse_timestamp(
                session["in_time"]
            )

            if event_time < in_time:
                continue

            session["out_time"] = event["timestamp_local"]

            session["worked_minutes"] = int(
                (event_time - in_time).total_seconds() / 60
            )

            session["status"] = "Completed"

            sessions.append(session)

    for session in current.values():

        sessions.append(session)

    return sessions


# ==========================================
# MONTH RANGE
# ==========================================

def get_month_range(year, month):

    start = date(
        int(year),
        int(month),
        1
    )

    if month == 12:

        next_month = date(
            year + 1,
            1,
            1
        )

    else:

        next_month = date(
            year,
            month + 1,
            1
        )

    end = next_month - timedelta(days=1)

    return start, end


# ==========================================
# ELAPSED DAYS
# ==========================================

def get_elapsed_days(year, month, today=None):

    today = today or date.today()

    start, end = get_month_range(
        year,
        month
    )

    if start > today:

        return 0

    return (
        min(today, end) - start
    ).days + 1


# ==========================================
# MONTHLY ATTENDANCE
# ==========================================

def calculate_monthly_attendance(
    teachers,
    events,
    year,
    month,
    today=None
):

    today = today or date.today()

    start, end = get_month_range(
        year,
        month
    )

    elapsed_days = get_elapsed_days(
        year,
        month,
        today
    )

    present_days = {}

    for event in events:

        if event["event_type"] != "IN":
            continue

        event_time = parse_timestamp(
            event["timestamp_local"]
        )

        if event_time is None:
            continue

        event_date = event_time.date()

        if start <= event_date <= min(end, today):

            present_days.setdefault(
                event["staff_id"],
                set()
            ).add(event_date)

    results = []

    for teacher in teachers:

        staff_id = teacher["staff_id"]

        days = len(
            present_days.get(staff_id, set())
        )

        results.append({

            "staff_id": staff_id,

            "teacher_code": teacher.get(
                "teacher_code",
                staff_id
            ),

            "name": teacher["name"],

            "present_days": days,

            "elapsed_days": elapsed_days,

            "percentage": (
                round(days / elapsed_days * 100, 1)
                if elapsed_days else 0
            )

        })

    return {

        "year": year,

        "month": month,

        "elapsed_days": elapsed_days,

        "teachers": results,

        "total_teachers": len(results),

        "total_present_days": sum(
            item["present_days"]
            for item in results
        )

    }

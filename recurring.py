from database import get_recurring_tasks, add_task, get_connection
from datetime import date, timedelta


def generate_recurring_tasks_for_today():
    """Check all active recurring tasks and create today's instances if needed"""
    today = date.today()
    today_str = today.isoformat()
    day_name = today.strftime("%A").lower()  # e.g., "monday"
    day_of_month = today.day

    recurring = get_recurring_tasks()

    for task in recurring:
        should_create = False

        if task["recurrence_type"] == "daily":
            should_create = True

        elif task["recurrence_type"] == "weekly":
            days = task["recurrence_days"]
            if days:
                active_days = [d.strip().lower() for d in days.split(",")]
                should_create = day_name in active_days

        elif task["recurrence_type"] == "monthly":
            if task["recurrence_date"] == day_of_month:
                should_create = True

        if should_create and not _already_created_today(task["id"], today_str):
            add_task(
                title=task["title"],
                due_date=today_str,
                category=task["category"],
                recurring_task_id=task["id"]
            )


def get_recurring_previews(start_date, end_date, filter_category=None):
    """Generate preview entries for recurring tasks within a date range.
    These are NOT stored in the database — just computed on the fly."""
    recurring = get_recurring_tasks()
    previews = []

    for task in recurring:
        # Apply category filter if specified
        if filter_category and task["category"] != filter_category:
            continue

        current = start_date
        while current <= end_date:
            day_name = current.strftime("%A").lower()
            day_of_month = current.day
            should_show = False

            if task["recurrence_type"] == "daily":
                should_show = True

            elif task["recurrence_type"] == "weekly":
                days = task["recurrence_days"]
                if days:
                    active_days = [d.strip().lower() for d in days.split(",")]
                    should_show = day_name in active_days

            elif task["recurrence_type"] == "monthly":
                if task["recurrence_date"] == day_of_month:
                    should_show = True

            if should_show:
                previews.append({
                    "title": task["title"],
                    "due_date": current.isoformat(),
                    "category": task["category"],
                    "is_preview": True
                })

            current += timedelta(days=1)

    return previews


def _already_created_today(recurring_task_id, today_str):
    """Check if a recurring task has already been created for today"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) as count FROM tasks WHERE recurring_task_id = ? AND due_date = ?",
        (recurring_task_id, today_str)
    )
    result = cursor.fetchone()
    conn.close()
    return result["count"] > 0
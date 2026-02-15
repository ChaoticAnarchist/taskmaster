from database import get_recurring_tasks, add_task, get_connection
from datetime import date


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

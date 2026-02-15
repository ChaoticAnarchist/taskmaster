import sqlite3
from config import DB_PATH
from datetime import date


def get_connection():
    """Get a database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Access columns by name
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables if they don't exist"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            due_date TEXT,
            category TEXT NOT NULL DEFAULT 'personal',
            status TEXT NOT NULL DEFAULT 'pending',
            recurring_task_id INTEGER,
            created_at TEXT NOT NULL DEFAULT (date('now')),
            FOREIGN KEY (recurring_task_id) REFERENCES recurring_tasks(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recurring_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'personal',
            recurrence_type TEXT NOT NULL,
            recurrence_days TEXT,
            recurrence_date INTEGER,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (date('now'))
        )
    """)

    conn.commit()
    conn.close()


def add_task(title, due_date=None, category="personal", recurring_task_id=None):
    """Add a one-time task"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tasks (title, due_date, category, recurring_task_id) VALUES (?, ?, ?, ?)",
        (title, due_date, category, recurring_task_id)
    )
    task_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return task_id


def add_recurring_task(title, recurrence_type, category="personal", recurrence_days=None, recurrence_date=None):
    """Add a recurring task definition"""
    conn = get_connection()
    cursor = conn.cursor()

    # Store recurrence_days as comma-separated string
    days_str = ",".join(recurrence_days) if recurrence_days else None

    cursor.execute(
        "INSERT INTO recurring_tasks (title, category, recurrence_type, recurrence_days, recurrence_date) VALUES (?, ?, ?, ?, ?)",
        (title, category, recurrence_type, days_str, recurrence_date)
    )
    recurring_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return recurring_id


def complete_task(task_id):
    """Mark a task as done"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE tasks SET status = 'done' WHERE id = ? AND status = 'pending'", (task_id,))
    updated = cursor.rowcount
    conn.commit()
    conn.close()
    return updated > 0


def delete_task(task_id):
    """Delete a task"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted > 0


def get_tasks(filter_type, filter_days=None, filter_category=None):
    """Get tasks based on filter"""
    conn = get_connection()
    cursor = conn.cursor()

    today = date.today().isoformat()

    base_query = "SELECT * FROM tasks WHERE status = 'pending'"
    params = []

    # Apply date filter
    if filter_type == "today":
        base_query += " AND due_date = ?"
        params.append(today)

    elif filter_type == "tomorrow":
        from datetime import timedelta
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        base_query += " AND due_date = ?"
        params.append(tomorrow)

    elif filter_type == "this_week":
        from datetime import timedelta
        # Get end of this week (Sunday)
        today_date = date.today()
        days_until_sunday = 6 - today_date.weekday()
        end_of_week = (today_date + timedelta(days=days_until_sunday)).isoformat()
        base_query += " AND due_date >= ? AND due_date <= ?"
        params.extend([today, end_of_week])

    elif filter_type == "next_week":
        from datetime import timedelta
        today_date = date.today()
        days_until_next_monday = 7 - today_date.weekday()
        next_monday = (today_date + timedelta(days=days_until_next_monday)).isoformat()
        next_sunday = (today_date + timedelta(days=days_until_next_monday + 6)).isoformat()
        base_query += " AND due_date >= ? AND due_date <= ?"
        params.extend([next_monday, next_sunday])

    elif filter_type == "next_n_days" and filter_days:
        from datetime import timedelta
        end_date = (date.today() + timedelta(days=filter_days)).isoformat()
        base_query += " AND due_date >= ? AND due_date <= ?"
        params.extend([today, end_date])

    elif filter_type == "overdue":
        base_query += " AND due_date < ?"
        params.append(today)

    # Apply category filter
    if filter_category:
        base_query += " AND category = ?"
        params.append(filter_category)

    base_query += " ORDER BY due_date ASC"

    cursor.execute(base_query, params)
    tasks = cursor.fetchall()
    conn.close()
    return tasks


def get_recurring_tasks():
    """Get all active recurring tasks"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM recurring_tasks WHERE active = 1")
    tasks = cursor.fetchall()
    conn.close()
    return tasks


# Initialize database when this module is imported
init_db()

from database import add_task, add_recurring_task, complete_task, delete_task, get_tasks
from datetime import datetime, date


def handle_action(parsed: dict) -> str:
    """Take parsed JSON and execute the appropriate action, return a reply string"""
    action = parsed.get("action", "unknown")

    if action == "add_task":
        return _handle_add(parsed)
    elif action == "list_tasks":
        return _handle_list(parsed)
    elif action == "complete_task":
        return _handle_complete(parsed)
    elif action == "delete_task":
        return _handle_delete(parsed)
    else:
        return "🤔 Sorry, I didn't understand that. Try something like:\n• \"add buy groceries tomorrow\"\n• \"show today's tasks\"\n• \"done 3\"\n• \"delete 5\""


def _handle_add(parsed: dict) -> str:
    """Handle adding a task"""
    title = parsed.get("title")
    if not title:
        return "❌ I couldn't figure out what task to add. Can you try again?"

    due_date = parsed.get("due_date")
    category = parsed.get("category", "personal")
    recurrence = parsed.get("recurrence")

    # If it's a recurring task
    if recurrence:
        recurrence_days = parsed.get("recurrence_days")
        recurrence_date = parsed.get("recurrence_date")

        recurring_id = add_recurring_task(
            title=title,
            recurrence_type=recurrence,
            category=category,
            recurrence_days=recurrence_days,
            recurrence_date=recurrence_date
        )

        # Build a friendly recurrence description
        if recurrence == "daily":
            schedule = "every day"
        elif recurrence == "weekly" and recurrence_days:
            days_str = ", ".join(day.capitalize() for day in recurrence_days)
            schedule = f"every {days_str}"
        elif recurrence == "monthly" and recurrence_date:
            schedule = f"every month on the {_ordinal(recurrence_date)}"
        else:
            schedule = recurrence

        return f"🔁 Recurring task added!\n📝 {title}\n🗓 {schedule}\n📂 {category.capitalize()}\n🆔 Recurring #{recurring_id}"

    # One-time task
    else:
        task_id = add_task(title=title, due_date=due_date, category=category)

        due_str = ""
        if due_date:
            due_date_obj = datetime.strptime(due_date, "%Y-%m-%d")
            due_str = f"\n🗓 Due: {due_date_obj.strftime('%A, %d %B %Y')}"

        return f"✅ Task added!\n📝 {title}{due_str}\n📂 {category.capitalize()}\n🆔 #{task_id}"


def _handle_list(parsed: dict) -> str:
    """Handle listing tasks"""
    list_filter = parsed.get("list_filter", "today")
    filter_days = parsed.get("list_filter_days")
    filter_category = parsed.get("list_filter_category")

    tasks = get_tasks(
        filter_type=list_filter,
        filter_days=filter_days,
        filter_category=filter_category
    )

    # Get recurring previews for the date range
    start_date, end_date = _get_date_range(list_filter, filter_days)
    previews = []
    if start_date and end_date:
        from recurring import get_recurring_previews
        previews = get_recurring_previews(start_date, end_date, filter_category)

        # Remove previews that already exist as real tasks — pending OR completed (avoid duplicates)
        real_task_keys = set()
        for task in tasks:
            if task["due_date"]:
                real_task_keys.add((task["title"], task["due_date"]))

        # Also check completed tasks for today's date range
        from database import get_connection
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT title, due_date FROM tasks WHERE status = 'done' AND due_date >= ? AND due_date <= ?",
            (start_date.isoformat(), end_date.isoformat())
        )
        for row in cursor.fetchall():
            real_task_keys.add((row["title"], row["due_date"]))
        conn.close()

        previews = [p for p in previews if (p["title"], p["due_date"]) not in real_task_keys]

    if not tasks and not previews:
        filter_label = _get_filter_label(list_filter, filter_days, filter_category)
        return f"📭 No pending tasks {filter_label}."

    # Build task list
    filter_label = _get_filter_label(list_filter, filter_days, filter_category)
    lines = [f"📋 Tasks {filter_label}:\n"]

    # Real tasks first
    for task in tasks:
        due_str = ""
        if task["due_date"]:
            due_date_obj = datetime.strptime(task["due_date"], "%Y-%m-%d")
            due_str = f" — {due_date_obj.strftime('%d %b')}"

        category_emoji = _category_emoji(task["category"])
        lines.append(f"  {category_emoji} #{task['id']} {task['title']}{due_str}")

    # Recurring previews
    for preview in previews:
        due_date_obj = datetime.strptime(preview["due_date"], "%Y-%m-%d")
        due_str = due_date_obj.strftime('%a %d %b')
        category_emoji = _category_emoji(preview["category"])
        lines.append(f"  {category_emoji} 🔁 {preview['title']} — {due_str} (recurring)")

    return "\n".join(lines)


def _handle_complete(parsed: dict) -> str:
    """Handle completing a task"""
    task_id = parsed.get("task_id")
    if not task_id:
        return "❌ Which task? Give me the task number, like \"done 3\"."

    if complete_task(task_id):
        return f"✅ Task #{task_id} marked as done! Nice work! 💪"
    else:
        return f"❌ Couldn't find pending task #{task_id}. Check your list with \"show tasks\"."


def _handle_delete(parsed: dict) -> str:
    """Handle deleting a task"""
    task_id = parsed.get("task_id")
    if not task_id:
        return "❌ Which task? Give me the task number, like \"delete 5\"."

    if delete_task(task_id):
        return f"🗑 Task #{task_id} deleted."
    else:
        return f"❌ Couldn't find task #{task_id}. Check your list with \"show tasks\"."


def _get_filter_label(filter_type, filter_days=None, filter_category=None):
    """Build a human-readable filter description"""
    labels = {
        "today": "for today",
        "tomorrow": "for tomorrow",
        "this_week": "for this week",
        "next_week": "for next week",
        "overdue": "that are overdue",
        "next_n_days": f"for the next {filter_days} days" if filter_days else "",
    }
    label = labels.get(filter_type, "")

    if filter_category:
        label += f" [{filter_category}]"

    return label


def _get_date_range(filter_type, filter_days=None):
    """Convert a filter type into a start_date and end_date for recurring previews"""
    from datetime import timedelta
    today = date.today()

    if filter_type == "today":
        return today, today

    elif filter_type == "tomorrow":
        tomorrow = today + timedelta(days=1)
        return tomorrow, tomorrow

    elif filter_type == "this_week":
        days_until_sunday = 6 - today.weekday()
        end_of_week = today + timedelta(days=days_until_sunday)
        return today, end_of_week

    elif filter_type == "next_week":
        days_until_next_monday = 7 - today.weekday()
        next_monday = today + timedelta(days=days_until_next_monday)
        next_sunday = next_monday + timedelta(days=6)
        return next_monday, next_sunday

    elif filter_type == "next_n_days" and filter_days:
        end_date = today + timedelta(days=filter_days)
        return today, end_date

    elif filter_type == "overdue":
        return None, None  # No previews for overdue

    return None, None


def _category_emoji(category):
    """Get emoji for category"""
    emojis = {
        "personal": "🏠",
        "work": "💼",
        "flat": "🏢"
    }
    return emojis.get(category, "📌")


def _ordinal(n):
    """Convert number to ordinal (1 -> 1st, 2 -> 2nd, etc.)"""
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

import json
from datetime import date
from config import LLM_PROVIDER

SYSTEM_PROMPT = """You are a task bot parser. Your job is to convert the user's natural language message into a structured JSON object.

Today is {day_name}, {today}.

You MUST respond with ONLY a valid JSON object — no extra text, no markdown, no explanation.

Here is the JSON schema you must follow:

{{
  "action": "add_task | list_tasks | complete_task | delete_task | unknown",
  "title": "string or null — the task description (only for add_task)",
  "due_date": "YYYY-MM-DD or null — the date the task is due",
  "category": "personal | work | flat — defaults to personal unless the user specifies otherwise",
  "recurrence": "daily | weekly | monthly | null",
  "recurrence_days": ["monday", "wednesday"] or null — only for weekly recurrence,
  "recurrence_date": integer or null — day of month, only for monthly recurrence,
  "task_id": integer or null — used for complete_task and delete_task,
  "list_filter": "today | tomorrow | this_week | next_week | overdue | next_n_days | null",
  "list_filter_days": integer or null — only when list_filter is next_n_days,
  "list_filter_category": "personal | work | flat | null"
}}

Rules:
- For add_task: extract the title, due_date, category, and recurrence info.
- If no date is mentioned for a non-recurring task, default due_date to today ({today}).
- When the user says a day name like "friday" or "monday", calculate the NEXT occurrence of that day from today. Today is {day_name}. Be very careful with date math.
- If the user says "tomorrow", calculate the actual date.
- Category defaults to "personal" unless the user explicitly mentions "work" or "flat".
- For list_tasks: determine the appropriate filter from context. If no filter specified, default to "today".
  - "next week", "for next week", "due next week" → list_filter: "next_week"
  - "this week", "for this week", "due this week" → list_filter: "this_week"
  - "today", "for today", "due today" → list_filter: "today"
  - "tomorrow", "for tomorrow", "due tomorrow" → list_filter: "tomorrow"
  - "overdue", "late", "missed" → list_filter: "overdue"
  - "next 3 days", "next N days" → list_filter: "next_n_days", list_filter_days: N
  - Be very careful to distinguish between "this week" and "next week". They are different filters.
- For complete_task / delete_task: extract the task_id number.
- If you cannot understand the message, use action "unknown".
- Do NOT include any text outside the JSON object.
"""


def _build_prompt(user_message: str) -> str:
    """Build the full prompt with today's date info"""
    today = date.today().isoformat()
    day_name = date.today().strftime("%A")
    prompt = SYSTEM_PROMPT.format(today=today, day_name=day_name)
    return prompt, today, day_name


def _parse_with_gemini(user_message: str) -> dict:
    """Parse using Google Gemini"""
    import google.generativeai as genai
    from config import GEMINI_API_KEY, GEMINI_MODEL

    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(GEMINI_MODEL)

    prompt, _, _ = _build_prompt(user_message)

    response = model.generate_content(
        contents=[
            {"role": "user", "parts": [{"text": prompt + "\n\nUser message: " + user_message}]}
        ],
        generation_config=genai.types.GenerationConfig(
            temperature=0.1,
            response_mime_type="application/json"
        )
    )
    return json.loads(response.text)


def _parse_with_groq(user_message: str) -> dict:
    """Parse using Groq"""
    from groq import Groq
    from config import GROQ_API_KEY, GROQ_MODEL

    client = Groq(api_key=GROQ_API_KEY)

    prompt, _, _ = _build_prompt(user_message)

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_message}
        ],
        temperature=0.1,
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)


def parse_message(user_message: str) -> dict:
    """Parse user message using the configured LLM provider"""
    try:
        if LLM_PROVIDER == "gemini":
            return _parse_with_gemini(user_message)
        elif LLM_PROVIDER == "groq":
            return _parse_with_groq(user_message)
        else:
            print(f"Unknown LLM provider: {LLM_PROVIDER}")
            return {"action": "unknown"}

    except json.JSONDecodeError:
        return {"action": "unknown"}
    except Exception as e:
        print(f"LLM API error ({LLM_PROVIDER}): {e}")
        return {"action": "unknown"}

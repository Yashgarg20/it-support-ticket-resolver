"""
priority.py
-----------
Decides a ticket's priority and SLA deadline using simple, explainable rules.
No machine learning here — this is deterministic business logic, which is
easier to trust and defend than a model for something like SLA timing.
"""

from datetime import datetime, timedelta

# Words that signal an urgent ticket, regardless of category.
URGENT_KEYWORDS = [
    "down", "outage", "cannot access", "production", "urgent",
    "critical", "payment failing", "data loss", "breach", "locked out",
    # hardware failures that stop work entirely
    "won't turn on", "wont turn on", "will not turn on", "won't start",
    "dead", "no power", "not working", "completely dead",
]

# How many HOURS each category is allowed before it breaches its SLA.
# Lower number = must be handled faster.
SLA_HOURS_BY_CATEGORY = {
    "network": 4,
    "database": 4,
    "access": 8,
    "hardware": 24,
    "app-bug": 12,
}

# How much to tighten the SLA for each priority level (a multiplier).
PRIORITY_SLA_FACTOR = {
    "High": 0.5,    # high priority gets HALF the normal time
    "Medium": 1.0,  # normal time
    "Low": 1.5,     # low priority gets extra time
}


def decide_priority(subject: str, body: str, category: str) -> str:
    """
    Decide priority (High / Medium / Low) from urgent keywords and category.
    """
    text = f"{subject} {body}".lower()

    # 1. Any urgent keyword -> High, no matter the category.
    #    (A dead or non-booting device stops the user working, so it's High.)
    if any(keyword in text for keyword in URGENT_KEYWORDS):
        return "High"

    # 2. Some categories are inherently more time-sensitive.
    if category in ("network", "database"):
        return "High"
    if category in ("access", "app-bug", "hardware"):
        return "Medium"

    # 3. Anything else defaults to Low.
    return "Low"


def sla_due_time(category: str, priority: str, created_at: datetime = None) -> datetime:
    """
    Work out the SLA deadline: created time + the allowed hours for this
    category, adjusted by priority.
    """
    if created_at is None:
        created_at = datetime.now()

    base_hours = SLA_HOURS_BY_CATEGORY.get(category, 24)
    factor = PRIORITY_SLA_FACTOR.get(priority, 1.0)
    allowed_hours = base_hours * factor

    return created_at + timedelta(hours=allowed_hours)


def enrich_ticket(subject: str, body: str, category: str) -> dict:
    """
    Combine priority and SLA into one result the API can return.
    """
    created_at = datetime.now()
    priority = decide_priority(subject, body, category)
    due = sla_due_time(category, priority, created_at)

    return {
        "priority": priority,
        "sla_due_at": due.isoformat(timespec="minutes"),
        "sla_hours_allowed": round(
            (due - created_at).total_seconds() / 3600, 1
        ),
    }


# --- Quick manual test ---
if __name__ == "__main__":
    tests = [
        ("Production database is down", "All queries failing", "database"),
        ("Laptop won't turn on", "Completely dead, no lights", "hardware"),
        ("Need a RAM upgrade", "Machine is slow with big files", "hardware"),
        ("Forgot my password", "Reset email never arrives", "access"),
    ]
    for subj, bod, cat in tests:
        print(f"{subj!r:35} [{cat}] -> {enrich_ticket(subj, bod, cat)}")
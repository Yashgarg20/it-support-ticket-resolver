"""
crud.py
-------
Functions that read from and write to the database.
Keeping DB logic here keeps the API endpoints thin and testable.
"""

from datetime import datetime
from collections import Counter

from sqlalchemy.orm import Session

from app import models


def save_ticket(db: Session, subject: str, body: str, result: dict, user_id: int = None):
    # 1. Create the ticket row — WITH user_id
    ticket = models.Ticket(subject=subject, body=body, status="To Do", user_id=user_id)
    db.add(ticket)
    db.flush()   # get ticket.id

    # 2. Create the linked prediction row
    prediction = models.Prediction(
        ticket_id=ticket.id,
        category=result["category"],
        confidence=result["confidence"],
        priority=result["priority"],
        sla_due_at=datetime.fromisoformat(result["sla_due_at"]),
    )
    db.add(prediction)

    # 3. Commit both together
    db.commit()
    db.refresh(ticket)
    return ticket


def get_tickets(db: Session, limit: int = 50) -> list[models.Ticket]:
    """Return the most recent tickets, newest first."""
    return (
        db.query(models.Ticket)
        .order_by(models.Ticket.created_at.desc())
        .limit(limit)
        .all()
    )
def update_status(db: Session, ticket_id: int, status: str):
    """Change a ticket's status (To Do / In Progress / Resolved)."""
    ticket = db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
    if ticket is None:
        return None
    ticket.status = status
    db.commit()
    db.refresh(ticket)
    return ticket


def get_open_queue(db: Session, limit: int = 100) -> list[models.Ticket]:
    """
    Non-resolved tickets, soonest SLA deadline first.
    This is the 'breach queue' — the most urgent tickets float to the top.
    """
    return (
        db.query(models.Ticket)
        .join(models.Prediction)
        .filter(models.Ticket.status != "Resolved")
        .order_by(models.Prediction.sla_due_at.asc())
        .limit(limit)
        .all()
    )


def get_stats(db: Session) -> dict:
    """Count tickets by status, priority and category, and count overdue ones."""
    tickets = db.query(models.Ticket).all()
    now = datetime.now()

    status_counts = Counter()
    priority_counts = Counter()
    category_counts = Counter()
    overdue = 0

    for t in tickets:
        status_counts[t.status] += 1
        if t.prediction:
            priority_counts[t.prediction.priority] += 1
            category_counts[t.prediction.category] += 1
            # Overdue = not resolved AND its deadline has already passed.
            if (
                t.status != "Resolved"
                and t.prediction.sla_due_at
                and t.prediction.sla_due_at < now
            ):
                overdue += 1

    return {
        "total": len(tickets),
        "by_status": dict(status_counts),
        "by_priority": dict(priority_counts),
        "by_category": dict(category_counts),
        "overdue": overdue,
    }

def resolve_ticket(db: Session, ticket_id: int, resolution_text: str):
    """Save the final resolution for a ticket and mark it Resolved."""
    ticket = db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
    if ticket is None:
        return None
    ticket.resolution = resolution_text
    ticket.resolved_at = datetime.now()
    ticket.status = "Resolved"
    db.commit()
    db.refresh(ticket)
    return ticket


def get_ticket(db: Session, ticket_id: int):
    """Fetch a single ticket by id (with its prediction)."""
    return db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()

# ---------- User functions ----------

def create_user(db: Session, username: str, password: str):
    """Register a new user. Returns None if the username is already taken."""
    existing = db.query(models.User).filter(models.User.username == username).first()
    if existing:
        return None   # username taken
    user = models.User(username=username, password=password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def check_login(db: Session, username: str, password: str):
    """Return the user if username + password match, else None."""
    user = db.query(models.User).filter(models.User.username == username).first()
    if user and user.password == password:
        return user
    return None


def get_user_tickets(db: Session, user_id: int):
    """Return all tickets raised by one user, newest first."""
    return (
        db.query(models.Ticket)
        .filter(models.Ticket.user_id == user_id)
        .order_by(models.Ticket.created_at.desc())
        .all()
    )


def list_users(db: Session):
    """Return all registered users (for the admin view)."""
    return db.query(models.User).order_by(models.User.created_at.desc()).all()
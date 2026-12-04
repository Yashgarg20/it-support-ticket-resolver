"""
main.py
-------
FastAPI backend: users, tickets, classification, AI resolutions, dashboard.

Run with:  uvicorn app.main:app --reload
"""
from datetime import datetime

from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.classifier import predict
from app.priority import enrich_ticket
from app.database import get_db
from app import crud
from app.rag import suggest_resolution, summarize_ticket
from app.pdf_export import build_ticket_pdf

app = FastAPI(title="IT Support Ticket Resolver", version="0.6.0")

ALLOWED_STATUSES = {"To Do", "In Progress", "Resolved"}


# --- Schemas ---

class UserIn(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class UserOut(BaseModel):
    id: int
    username: str
    created_at: datetime
    model_config = {"from_attributes": True}


class SummaryOut(BaseModel):
    summary: str


class ResolveIn(BaseModel):
    resolution: str = Field(..., min_length=1)


class TicketIn(BaseModel):
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    user_id: int | None = None


class PredictionOut(BaseModel):
    ticket_id: int
    category: str
    confidence: float
    priority: str
    sla_due_at: str
    sla_hours_allowed: float


class TicketOut(BaseModel):
    id: int
    subject: str
    body: str | None = None
    status: str
    created_at: datetime
    category: str | None = None
    priority: str | None = None
    sla_due_at: datetime | None = None
    resolution: str | None = None
    model_config = {"from_attributes": True}


class StatusIn(BaseModel):
    status: str


class SuggestIn(BaseModel):
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)


class SourceOut(BaseModel):
    id: str
    subject: str
    resolution: str
    similarity: float


class SuggestOut(BaseModel):
    draft: str
    sources: list[SourceOut]


def _flatten(t) -> TicketOut:
    return TicketOut(
        id=t.id,
        subject=t.subject,
        body=t.body,
        status=t.status,
        created_at=t.created_at,
        category=t.prediction.category if t.prediction else None,
        priority=t.prediction.priority if t.prediction else None,
        sla_due_at=t.prediction.sla_due_at if t.prediction else None,
        resolution=t.resolution,
    )


# --- Endpoints ---

@app.get("/")
def health_check():
    return {"status": "ok", "message": "Ticket Resolver API is running"}


# ---------- User / auth ----------

@app.post("/register", response_model=UserOut)
def register(user: UserIn, db: Session = Depends(get_db)):
    """Create a new user account."""
    created = crud.create_user(db, user.username, user.password)
    if created is None:
        raise HTTPException(status_code=400, detail="Username already taken")
    return created


@app.post("/login", response_model=UserOut)
def login(user: UserIn, db: Session = Depends(get_db)):
    """Check credentials and return the user."""
    matched = crud.check_login(db, user.username, user.password)
    if matched is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return matched


@app.get("/my-tickets", response_model=list[TicketOut])
def my_tickets(user_id: int, db: Session = Depends(get_db)):
    """Return all tickets raised by one user."""
    return [_flatten(t) for t in crud.get_user_tickets(db, user_id)]


@app.get("/users", response_model=list[UserOut])
def all_users(db: Session = Depends(get_db)):
    """Return all registered users (admin view)."""
    return crud.list_users(db)


# ---------- Tickets ----------

@app.post("/classify", response_model=PredictionOut)
def classify_ticket(ticket: TicketIn, db: Session = Depends(get_db)):
    prediction = predict(ticket.subject, ticket.body)
    enrichment = enrich_ticket(ticket.subject, ticket.body, prediction["category"])
    result = {**prediction, **enrichment}
    saved = crud.save_ticket(db, ticket.subject, ticket.body, result, ticket.user_id)
    return {"ticket_id": saved.id, **result}


@app.post("/summarize", response_model=SummaryOut)
def summarize(ticket: SuggestIn):
    """Condense a ticket into a one-line summary using the local LLM."""
    summary = summarize_ticket(ticket.subject, ticket.body)
    return {"summary": summary}


@app.get("/tickets", response_model=list[TicketOut])
def list_tickets(db: Session = Depends(get_db)):
    return [_flatten(t) for t in crud.get_tickets(db)]


@app.get("/queue", response_model=list[TicketOut])
def breach_queue(db: Session = Depends(get_db)):
    """Open tickets, soonest SLA deadline first."""
    return [_flatten(t) for t in crud.get_open_queue(db)]


@app.get("/stats")
def stats(db: Session = Depends(get_db)):
    """Summary counts for the admin dashboard."""
    return crud.get_stats(db)


@app.get("/tickets/{ticket_id}/pdf")
def ticket_pdf(ticket_id: int, db: Session = Depends(get_db)):
    """Generate and return a PDF for one ticket."""
    t = crud.get_ticket(db, ticket_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    ticket_dict = {
        "id": t.id,
        "subject": t.subject,
        "body": t.body,
        "status": t.status,
        "created_at": t.created_at.strftime("%d %b %Y, %H:%M") if t.created_at else None,
        "category": t.prediction.category if t.prediction else None,
        "priority": t.prediction.priority if t.prediction else None,
        "sla_due_at": t.prediction.sla_due_at.strftime("%d %b %Y, %H:%M")
        if (t.prediction and t.prediction.sla_due_at) else None,
        "resolution": t.resolution,
    }
    pdf_bytes = build_ticket_pdf(ticket_dict)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ticket_{ticket_id}.pdf"'},
    )


@app.patch("/tickets/{ticket_id}/status", response_model=TicketOut)
def set_status(ticket_id: int, payload: StatusIn, db: Session = Depends(get_db)):
    """Update a ticket's status."""
    if payload.status not in ALLOWED_STATUSES:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(ALLOWED_STATUSES)}")
    updated = crud.update_status(db, ticket_id, payload.status)
    if updated is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _flatten(updated)


@app.patch("/tickets/{ticket_id}/resolve", response_model=TicketOut)
def resolve(ticket_id: int, payload: ResolveIn, db: Session = Depends(get_db)):
    """Save an admin's resolution, mark Resolved, and add it to the knowledge base."""
    updated = crud.resolve_ticket(db, ticket_id, payload.resolution)
    if updated is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    try:
        from app.rag import add_resolved_to_index
        add_resolved_to_index(
            ticket_id=updated.id,
            subject=updated.subject,
            body=updated.body,
            resolution=payload.resolution,
        )
    except Exception as e:
        print(f"Warning: could not add ticket {ticket_id} to knowledge base: {e}")

    return _flatten(updated)


@app.post("/suggest", response_model=SuggestOut)
def suggest(ticket: SuggestIn):
    """Generate an AI resolution using RAG."""
    return suggest_resolution(ticket.subject, ticket.body)
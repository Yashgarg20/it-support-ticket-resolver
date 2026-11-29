"""
main.py
-------
FastAPI backend: classify + save tickets, list them, show stats,
the SLA breach queue, update ticket status, and suggest AI resolutions.

Run with:  uvicorn app.main:app --reload
"""
from app.rag import suggest_resolution, summarize_ticket

from datetime import datetime
from fastapi.responses import Response
from app.pdf_export import build_ticket_pdf

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.classifier import predict
from app.priority import enrich_ticket
from app.database import get_db
from app import crud
from app.rag import suggest_resolution

app = FastAPI(title="IT Support Ticket Resolver", version="0.5.0")

ALLOWED_STATUSES = {"To Do", "In Progress", "Resolved"}


# --- Schemas ---

class SummaryOut(BaseModel):
    summary: str

class ResolveIn(BaseModel):
    resolution: str = Field(..., min_length=1)

class TicketIn(BaseModel):
    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)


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
    body: str | None = None      # <-- add this line
    status: str
    created_at: datetime
    category: str | None = None
    priority: str | None = None
    sla_due_at: datetime | None = None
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
        body=t.body,              # <-- add this line
        status=t.status,
        created_at=t.created_at,
        category=t.prediction.category if t.prediction else None,
        priority=t.prediction.priority if t.prediction else None,
        sla_due_at=t.prediction.sla_due_at if t.prediction else None,
    )


# --- Endpoints ---

@app.get("/")
def health_check():
    return {"status": "ok", "message": "Ticket Resolver API is running"}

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
        headers={
            "Content-Disposition": f'attachment; filename="ticket_{ticket_id}.pdf"'
        },
    )


@app.post("/classify", response_model=PredictionOut)
def classify_ticket(ticket: TicketIn, db: Session = Depends(get_db)):
    prediction = predict(ticket.subject, ticket.body)
    enrichment = enrich_ticket(ticket.subject, ticket.body, prediction["category"])
    result = {**prediction, **enrichment}
    saved = crud.save_ticket(db, ticket.subject, ticket.body, result)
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


@app.patch("/tickets/{ticket_id}/status", response_model=TicketOut)
def set_status(ticket_id: int, payload: StatusIn, db: Session = Depends(get_db)):
    """Update a ticket's status."""
    if payload.status not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Status must be one of {sorted(ALLOWED_STATUSES)}",
        )
    updated = crud.update_status(db, ticket_id, payload.status)
    if updated is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _flatten(updated)

@app.patch("/tickets/{ticket_id}/resolve", response_model=TicketOut)
def resolve(ticket_id: int, payload: ResolveIn, db: Session = Depends(get_db)):
    """
    Save an admin's final resolution, mark the ticket Resolved, AND add it
    to the RAG knowledge base so future similar tickets can be suggested it.
    """
    updated = crud.resolve_ticket(db, ticket_id, payload.resolution)
    if updated is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Feedback loop: add this resolved ticket into the knowledge base.
    try:
        from app.rag import add_resolved_to_index
        add_resolved_to_index(
            ticket_id=updated.id,
            subject=updated.subject,
            body=updated.body,
            resolution=payload.resolution,
        )
    except Exception as e:
        # Don't fail the whole resolve if indexing hiccups; just log it.
        print(f"Warning: could not add ticket {ticket_id} to knowledge base: {e}")

    return _flatten(updated)

@app.post("/suggest", response_model=SuggestOut)
def suggest(ticket: SuggestIn):
    """
    Generate an AI resolution for a ticket using RAG:
    retrieve similar past tickets, then draft a grounded, cited fix.
    Separate from /classify because local generation takes a few seconds.
    """
    return suggest_resolution(ticket.subject, ticket.body)
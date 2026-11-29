"""
models.py
---------
Defines the database tables as Python classes (SQLAlchemy ORM).

Two tables, kept separate on purpose:
  - tickets:     the incoming ticket and its status
  - predictions: the model/rules output for a ticket

Keeping predictions apart means we can re-run models over history
without touching the original tickets.
"""

from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class Ticket(Base):
    """A support ticket submitted by a user."""
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String(50), default="To Do")   # To Do / In Progress / Resolved
    created_at = Column(DateTime, default=datetime.now)

    # NEW: the final resolution an admin writes, and when it was resolved.
    resolution = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

    prediction = relationship(
        "Prediction", back_populates="ticket", uselist=False
    )


class Prediction(Base):
    """The model and rules output for one ticket."""
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False)

    category = Column(String(50))
    confidence = Column(Float)
    priority = Column(String(20))
    sla_due_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.now)

    # Link back to the ticket this prediction belongs to.
    ticket = relationship("Ticket", back_populates="prediction")
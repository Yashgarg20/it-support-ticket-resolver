"""
models.py
---------
Defines the database tables as Python classes (SQLAlchemy ORM).

Three tables:
  - users:       people who log in and raise tickets
  - tickets:     the incoming ticket, its status, and who raised it
  - predictions: the model/rules output for a ticket

Keeping predictions apart means we can re-run models over history
without touching the original tickets.
"""

from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    """A person who can log in and raise tickets."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)   # no duplicate usernames
    password = Column(String(255), nullable=False)                # demo: plain text
    created_at = Column(DateTime, default=datetime.now)

    # One user can have many tickets.
    tickets = relationship("Ticket", back_populates="user")


class Ticket(Base):
    """A support ticket submitted by a user."""
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String(50), default="To Do")   # To Do / In Progress / Resolved
    created_at = Column(DateTime, default=datetime.now)

    resolution = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

    # NEW: which user raised this ticket.
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user = relationship("User", back_populates="tickets")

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

    ticket = relationship("Ticket", back_populates="prediction")
"""
database.py
-----------
Sets up the database connection using SQLAlchemy.

We start with SQLite (a single local file, zero setup) so development is
easy. Switching to MySQL later is a one-line change to DATABASE_URL.
"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# The project root, so the SQLite file lands in a predictable place.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- The connection string ---
# SQLite (default, no setup): a file called tickets.db in the project root.
DATABASE_URL = f"sqlite:///{os.path.join(ROOT, 'tickets.db')}"

# To switch to MySQL later, comment out the line above and use this instead
# (fill in your own user, password and database name):
# DATABASE_URL = "mysql+pymysql://root:yourpassword@localhost:3306/ticket_resolver"

# --- The engine ---
# The engine is the core connection to the database.
# connect_args is only needed for SQLite (it allows use across threads,
# which the web server needs). MySQL does not need it.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)

# --- The session factory ---
# A "session" is one conversation with the database (a unit of work).
# SessionLocal() gives you a fresh session whenever you need one.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# --- The base class ---
# Every table model (in models.py) will inherit from this Base.
Base = declarative_base()


def get_db():
    """
    Hand out a database session and guarantee it gets closed afterwards.
    FastAPI will use this to give each request its own session.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
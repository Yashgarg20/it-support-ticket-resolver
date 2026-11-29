"""
init_db.py
----------
Creates the database tables. Run once:  python init_db.py
"""

from app.database import Base, engine
from app import models  # noqa: F401  (importing registers the tables)

print("Creating tables...")
Base.metadata.create_all(bind=engine)
print("Done. Database is ready.")
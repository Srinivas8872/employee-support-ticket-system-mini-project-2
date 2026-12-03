
import models  # noqa: F401  # Register SQLAlchemy models on Base.metadata
from database import Base, engine

# Create all database tables
Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")

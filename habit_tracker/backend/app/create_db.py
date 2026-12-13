from app.database.base import Base
from app.database.db import engine

# import ALL models
import app.models  # noqa: F401


Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")

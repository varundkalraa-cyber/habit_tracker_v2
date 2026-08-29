from database.base import Base
from database.db import engine

# import ALL models
import models


Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")
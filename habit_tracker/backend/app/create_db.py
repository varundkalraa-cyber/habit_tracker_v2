from database.base import Base
from database.db import engine

# import ALL models
from models.users import User
from models.domains import Domain
from models.tasks import Task
from models.daily_logs import DailyLog
from models.domain_results import DomainResult


Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")
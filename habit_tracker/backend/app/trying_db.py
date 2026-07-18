# Import models first so Base knows about them
from models.users import User
from models.domains import Domain
from models.tasks import Task
from models.daily_logs import DailyLog
from models.domain_results import DomainResult
from models.secondary import Secondary
from models.secondary_tasks import secondary_tasks

# Now import engine
from database.db import engine
from sqlalchemy import inspect
from database.base import Base
Base.metadata.create_all(bind=engine)

inspector = inspect(engine)
tables = inspector.get_table_names()
print("Tables created:", tables)
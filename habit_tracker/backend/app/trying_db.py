# The purpose of this file is to run CRUD tests to verify if tables are actually working or not.
from database.db import SessionLocal
from models.users import User

## create functions for User tables.

with SessionLocal() as session:
    def create_test_user(session):
        user = User(
            username="domain_test_user",
            password_hash="fake_hash"
        )

        session.add(user)
        session.commit()
        session.refresh(user)

        return user
    create_test_user(session)
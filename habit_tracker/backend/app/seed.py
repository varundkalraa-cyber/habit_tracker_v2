from app.database.db import SessionLocal
from app.models.users import User


def seed_users():
    with SessionLocal() as session:
        users = [
            User(username="varun", password_hash="fake_hash_001"),
            User(username="kishan", password_hash="fake_hash_002"),
            User(username="rahul", password_hash="fake_hash_003"),
            User(username="arjun", password_hash="fake_hash_004"),
            User(username="neha", password_hash="fake_hash_005"),
        ]


        session.add_all(users)
        session.commit()

        print("Fake users created:")

        for user in users:
            print(
                f"ID: {user.user_id} | "
                f"Username: {user.username} | "
                f"Created: {user.created_at}"
            )


if __name__ == "__main__":
    seed_users()

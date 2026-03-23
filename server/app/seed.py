"""Seed script to create a default admin user."""
import sys
import os

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.user import User
from app.auth.service import hash_password
from app.config import get_settings

settings = get_settings()


def seed():
    db = SessionLocal()
    try:
        # Create default admin user
        admin_email = "admin@sbm.internal"
        existing = db.query(User).filter(User.email == admin_email).first()
        if not existing:
            admin = User(
                email=admin_email,
                password_hash=hash_password("admin123"),
                name="Admin",
                role="admin",
            )
            db.add(admin)
            db.commit()
            print(f"Created admin user: {admin_email} / admin123")
        else:
            print(f"Admin user already exists: {admin_email}")

        # Create a test user
        test_email = "user@sbm.internal"
        existing_test = db.query(User).filter(User.email == test_email).first()
        if not existing_test:
            test_user = User(
                email=test_email,
                password_hash=hash_password("user123"),
                name="Test User",
                role="user",
            )
            db.add(test_user)
            db.commit()
            print(f"Created test user: {test_email} / user123")

        print("\nInternal passcode login: email=internal password=" + settings.internal_passcode)

    finally:
        db.close()


if __name__ == "__main__":
    seed()

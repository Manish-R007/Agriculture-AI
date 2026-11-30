"""
AgriConnect AI - CLI Script to Create an Administrator Account
Prevents public self-registration as admin while allowing authorized setup.
Usage:
    python scripts/create_admin.py --name "Admin Name" --email "admin@domain.com" --password "StrongPassword123!"
"""

import argparse
import asyncio
import getpass
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import connect_to_mongodb, close_mongodb_connection
from app.core.security import hash_password
from app.models.user import User


async def create_admin_user(full_name: str, email: str, password: str):
    await connect_to_mongodb()
    try:
        normalized_email = email.strip().lower()
        existing = await User.find_one(User.email == normalized_email)
        if existing:
            print(f"❌ A user with email '{normalized_email}' already exists (role={existing.role}).")
            return

        if len(password) < 8:
            print("❌ Password must be at least 8 characters long.")
            return

        now = datetime.now(timezone.utc)
        admin = User(
            full_name=full_name.strip(),
            email=normalized_email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
            is_verified=True,
            preferred_language="en",
            created_at=now,
            updated_at=now,
        )
        await admin.insert()
        print(f"✅ Administrator account created: {admin.email} (id={admin.id})")
    finally:
        await close_mongodb_connection()


def main():
    parser = argparse.ArgumentParser(description="Create an AgriConnect AI Admin user.")
    parser.add_argument("--name", help="Full name of the administrator")
    parser.add_argument("--email", help="Email address of the administrator")
    parser.add_argument("--password", help="Password (min 8 chars)")
    args = parser.parse_args()

    full_name = args.name or input("Admin Full Name: ").strip()
    email = args.email or input("Admin Email: ").strip()
    password = args.password or getpass.getpass("Admin Password (min 8 chars): ")

    asyncio.run(create_admin_user(full_name, email, password))


if __name__ == "__main__":
    main()

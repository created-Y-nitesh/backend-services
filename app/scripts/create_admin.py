#!/usr/bin/env python3
"""
Bootstrap script: create the first admin user.
Run: python -m app.scripts.create_admin

This endpoint is NOT exposed via the API.
"""
import asyncio
import getpass
import sys

async def create_admin():
    from app.core.database import connect_db, get_db
    from app.core.security import hash_password
    from app.models.user import UserRole
    from datetime import datetime, timezone

    # connect_db() is intentionally non-fatal (the API must boot even with
    # the database down), so verify the connection explicitly here.
    await connect_db()
    db = get_db()
    try:
        await db.client.admin.command("ping")
    except Exception as exc:
        print(f"❌ Cannot reach MongoDB: {exc}")
        print("   Check MONGODB_URI and that this machine's IP is on the")
        print("   Atlas Network Access list.")
        return

    existing = await db["users"].find_one({"role": "ADMIN"})
    if existing:
        print("⚠️  An admin account already exists.")
        print(f"   Email: {existing['email']}")
        confirm = input("Create another admin? (y/N): ")
        if confirm.lower() != "y":
            return

    print("\n=== Create Admin Account ===")
    name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass.getpass("Password (min 8 chars): ")
    confirm = getpass.getpass("Confirm password: ")

    if password != confirm:
        print("❌ Passwords do not match.")
        return
    if len(password) < 8:
        print("❌ Password too short.")
        return
    if not name or not email:
        print("❌ Name and email required.")
        return

    # Check email not taken
    if await db["users"].find_one({"email": email}):
        print(f"❌ Email {email} already registered.")
        return

    doc = {
        "name": name,
        "email": email,
        "password_hash": hash_password(password),
        "role": UserRole.ADMIN.value,
        "is_active": True,
        "is_verified": True,
        "created_at": datetime.now(tz=timezone.utc),
        "updated_at": datetime.now(tz=timezone.utc),
    }
    result = await db["users"].insert_one(doc)
    print(f"\n✅ Admin created successfully!")
    print(f"   ID: {result.inserted_id}")
    print(f"   Email: {email}")


if __name__ == "__main__":
    asyncio.run(create_admin())

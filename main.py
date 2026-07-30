import os
import sys
import json
import tkinter as tk

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    STORAGE_DIR, USERS_JSON_PATH, PROFILE_IMAGES_DIR, LOG_DIR,
    DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD
)
from auth.hashing import hash_password
from gui.app import App


def ensure_directories():
    """Create required directories if they don't exist."""
    for directory in [STORAGE_DIR, PROFILE_IMAGES_DIR, LOG_DIR]:
        os.makedirs(directory, exist_ok=True)


def ensure_users_file():
    """Create users.json if it doesn't exist."""
    if not os.path.exists(USERS_JSON_PATH):
        with open(USERS_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump({}, f, indent=2)


def seed_admin_account():
    """Create default admin account if it doesn't exist."""
    with open(USERS_JSON_PATH, "r", encoding="utf-8") as f:
        users = json.load(f)

    if DEFAULT_ADMIN_USERNAME not in users:
        from datetime import datetime
        users[DEFAULT_ADMIN_USERNAME] = {
            "password_hash": hash_password(DEFAULT_ADMIN_PASSWORD),
            "password_history": [],
            "created_at": datetime.now().isoformat(),
            "last_login": None,
            "is_admin": True,
            "first_name": "Admin",
            "last_name": "User",
            "email": "admin@system.local",
            "contact": "",
            "profile_image": "",
        }
        with open(USERS_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=2)
        print(f"Default admin account created: {DEFAULT_ADMIN_USERNAME} / {DEFAULT_ADMIN_PASSWORD}")


def main():
    ensure_directories()
    ensure_users_file()
    seed_admin_account()

    root = tk.Tk()
    app = App(root)
    root.mainloop()


if __name__ == "__main__":
    main()

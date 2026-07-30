import json
import os
import threading
from datetime import datetime

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

from config import (
    USERS_JSON_PATH,
    PASSWORD_HISTORY_LIMIT,
    MONGODB_URI,
    MONGODB_DB_NAME,
    MONGODB_USERS_COLLECTION,
)


class UserStore:
    """MongoDB-backed user storage.

    The username is used as the document ``_id`` so it is guaranteed unique.
    The public interface is unchanged from the previous JSON implementation so
    the rest of the app (web + GUI) keeps working without modification.
    """

    def __init__(self, path: str = None):
        self._path = path or USERS_JSON_PATH
        self._lock = threading.Lock()
        self._client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        # Fail fast with a clear error if MongoDB is unreachable.
        self._client.admin.command("ping")
        self._db = self._client[MONGODB_DB_NAME]
        self._users = self._db[MONGODB_USERS_COLLECTION]
        self._migrate_from_json_if_empty()

    # ── Internal helpers ──
    def _strip_id(self, doc: dict) -> dict:
        """Remove the Mongo _id field, returning the user data dict."""
        if not doc:
            return doc
        doc = dict(doc)
        doc.pop("_id", None)
        return doc

    def _migrate_from_json_if_empty(self):
        """One-time import of the legacy users.json into MongoDB."""
        if self._users.estimated_document_count() > 0:
            return
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                legacy = json.load(f)
        except (json.JSONDecodeError, IOError):
            return
        if not legacy:
            return
        docs = []
        for username, data in legacy.items():
            data = dict(data)
            data["_id"] = username
            docs.append(data)
        if docs:
            self._users.insert_many(docs)
            print(f"Migrated {len(docs)} user(s) from users.json into MongoDB.")

    def _load(self):
        """Kept for backward compatibility (web_app bootstrap calls it).

        Data lives in MongoDB now, so there is nothing to load into memory.
        """
        pass

    def save(self):
        """Kept for backward compatibility. Writes are persisted immediately."""
        pass

    # ── Public API ──
    def get_user(self, username: str) -> dict:
        """Get user data by username. Returns None if not found."""
        doc = self._users.find_one({"_id": username})
        return self._strip_id(doc) if doc else None

    def create_user(self, username: str, user_data: dict) -> bool:
        """Create a new user. Returns False if username already exists."""
        user_data = dict(user_data)
        user_data.setdefault("password_history", [])
        user_data.setdefault("created_at", datetime.now().isoformat())
        user_data.setdefault("last_login", None)
        user_data.setdefault("is_admin", False)
        user_data["_id"] = username
        try:
            with self._lock:
                self._users.insert_one(user_data)
            return True
        except DuplicateKeyError:
            return False

    def update_user(self, username: str, fields: dict) -> bool:
        """Update user fields. Returns False if user not found."""
        fields = {k: v for k, v in fields.items() if k != "_id"}
        with self._lock:
            result = self._users.update_one({"_id": username}, {"$set": fields})
        return result.matched_count > 0

    def delete_user(self, username: str) -> bool:
        """Delete a user. Returns False if user not found."""
        with self._lock:
            result = self._users.delete_one({"_id": username})
        return result.deleted_count > 0

    def list_users(self) -> dict:
        """Return all users as {username: user_data}."""
        result = {}
        for doc in self._users.find():
            username = doc.get("_id")
            result[username] = self._strip_id(doc)
        return result

    def update_password(self, username: str, new_hash: str) -> bool:
        """Update password and maintain password history."""
        with self._lock:
            user = self._users.find_one({"_id": username})
            if not user:
                return False

            old_hash = user.get("password_hash")
            history = user.get("password_history", [])
            if old_hash:
                history.append(old_hash)
                history = history[-PASSWORD_HISTORY_LIMIT:]

            self._users.update_one(
                {"_id": username},
                {"$set": {"password_hash": new_hash, "password_history": history}},
            )
        return True

    def update_last_login(self, username: str):
        """Update the last login timestamp."""
        with self._lock:
            self._users.update_one(
                {"_id": username},
                {"$set": {"last_login": datetime.now().isoformat()}},
            )

    def user_exists(self, username: str) -> bool:
        """Check if a username exists."""
        return self._users.count_documents({"_id": username}, limit=1) > 0

    def get_token_version(self, username: str) -> int:
        """Return the current token version for a user (0 if unset)."""
        doc = self._users.find_one({"_id": username}, {"token_version": 1})
        if not doc:
            return 0
        return doc.get("token_version", 0)

    def find_by_email(self, plaintext_email: str) -> str | None:
        """Return the username whose decrypted email matches, or None."""
        from auth.encryption import decrypt
        for doc in self._users.find({}, {"_id": 1, "email": 1}):
            stored = doc.get("email", "")
            if decrypt(stored).lower() == plaintext_email.lower():
                return str(doc["_id"])
        return None

    def bump_token_version(self, username: str) -> int:
        """Increment the token version, invalidating all existing JWTs. Returns new version."""
        with self._lock:
            result = self._users.find_one_and_update(
                {"_id": username},
                {"$inc": {"token_version": 1}},
                return_document=True,
                projection={"token_version": 1},
            )
        return result.get("token_version", 1) if result else 1

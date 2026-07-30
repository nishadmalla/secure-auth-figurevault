from datetime import datetime
from bson import ObjectId
from pymongo import MongoClient, DESCENDING

from config import MONGODB_URI, MONGODB_DB_NAME


class OrderStore:
    def __init__(self):
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        db = client[MONGODB_DB_NAME]
        self._col = db["orders"]
        self._col.create_index([("username", 1)])
        self._col.create_index([("created_at", DESCENDING)])

    def _fmt(self, doc) -> dict:
        if not doc:
            return None
        doc = dict(doc)
        doc["id"] = str(doc.pop("_id"))
        return doc

    def create(
        self,
        username: str,
        items: list,
        total: float,
        shipping: dict,
        payment_method: str = "cod",
        transaction_uuid: str = "",
    ) -> str:
        doc = {
            "username":         username,
            "lines":            items,
            "total":            total,
            "shipping":         shipping,
            "status":           "pending",
            "payment_method":   payment_method,
            "transaction_uuid": transaction_uuid,
            "payment_status":   "unpaid",
            "transaction_code": "",
            "created_at":       datetime.now().isoformat(),
        }
        result = self._col.insert_one(doc)
        return str(result.inserted_id)

    def get_by_id(self, order_id: str) -> dict:
        try:
            return self._fmt(self._col.find_one({"_id": ObjectId(order_id)}))
        except Exception:
            return None

    def get_by_user(self, username: str) -> list:
        return [self._fmt(d) for d in
                self._col.find({"username": username}).sort("created_at", DESCENDING)]

    def get_all(self) -> list:
        return [self._fmt(d) for d in self._col.find().sort("created_at", DESCENDING)]

    def update_status(self, order_id: str, status: str) -> bool:
        try:
            r = self._col.update_one(
                {"_id": ObjectId(order_id)}, {"$set": {"status": status}}
            )
            return r.matched_count > 0
        except Exception:
            return False

    def update_payment(
        self,
        order_id: str,
        payment_status: str,
        transaction_code: str = "",
        order_status: str = "",
    ) -> bool:
        """Record eSewa payment result on an order."""
        try:
            fields = {
                "payment_status":   payment_status,
                "transaction_code": transaction_code,
            }
            if order_status:
                fields["status"] = order_status
            r = self._col.update_one({"_id": ObjectId(order_id)}, {"$set": fields})
            return r.matched_count > 0
        except Exception:
            return False

    def get_by_transaction_uuid(self, transaction_uuid: str) -> dict | None:
        return self._fmt(self._col.find_one({"transaction_uuid": transaction_uuid}))

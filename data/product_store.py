from datetime import datetime
from bson import ObjectId
from pymongo import MongoClient, ASCENDING, DESCENDING

from config import MONGODB_URI, MONGODB_DB_NAME


class ProductStore:
    def __init__(self):
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        db = client[MONGODB_DB_NAME]
        self._col = db["products"]
        self._col.create_index([("category", ASCENDING)])
        self._col.create_index([("name", ASCENDING)])

    def _fmt(self, doc) -> dict:
        if not doc:
            return None
        doc = dict(doc)
        doc["id"] = str(doc.pop("_id"))
        return doc

    def get_all(self, category=None, search=None) -> list:
        query = {}
        if category:
            query["category"] = category
        if search:
            query["name"] = {"$regex": search, "$options": "i"}
        return [self._fmt(d) for d in self._col.find(query).sort("created_at", DESCENDING)]

    def get_by_id(self, product_id: str) -> dict:
        try:
            return self._fmt(self._col.find_one({"_id": ObjectId(product_id)}))
        except Exception:
            return None

    def create(self, data: dict) -> str:
        data["created_at"] = datetime.now().isoformat()
        result = self._col.insert_one(data)
        return str(result.inserted_id)

    def update(self, product_id: str, fields: dict) -> bool:
        try:
            r = self._col.update_one({"_id": ObjectId(product_id)}, {"$set": fields})
            return r.matched_count > 0
        except Exception:
            return False

    def delete(self, product_id: str) -> bool:
        try:
            r = self._col.delete_one({"_id": ObjectId(product_id)})
            return r.deleted_count > 0
        except Exception:
            return False

    def decrement_stock(self, product_id: str, qty: int) -> bool:
        try:
            r = self._col.update_one(
                {"_id": ObjectId(product_id), "stock": {"$gte": qty}},
                {"$inc": {"stock": -qty}}
            )
            return r.modified_count > 0
        except Exception:
            return False

    def get_categories(self) -> list:
        return self._col.distinct("category")

    def count(self) -> int:
        return self._col.estimated_document_count()

"""Seeds the MongoDB ``products`` collection with the action figure catalogue.

Usage:
    python seed_products.py            # replace the catalogue (default)
    python seed_products.py --append   # keep existing products, add missing ones
    python seed_products.py --art-only # only re-render the SVG box art

The product documents live in MongoDB — the templates read them from there, so
adding or editing stock is a database operation, not a code change.
"""

import sys
from datetime import datetime

from pymongo import MongoClient, ASCENDING

import product_art
from catalog_data import CATALOG
from config import MONGODB_URI, MONGODB_DB_NAME


def build_documents() -> list:
    """Render the box art and return ready-to-insert product documents."""
    docs = []
    for item in CATALOG:
        item = dict(item)
        art = item.pop("art")
        slug = item.pop("slug")

        image_url = product_art.write(
            slug,
            character=item["character"],
            franchise=item["franchise"],
            scale=item["scale"],
            **art,
        )

        item["image_url"] = image_url
        item["slug"] = slug
        item["created_at"] = datetime.now().isoformat()
        docs.append(item)
    return docs


def main() -> int:
    append   = "--append" in sys.argv
    art_only = "--art-only" in sys.argv

    docs = build_documents()
    print(f"Rendered {len(docs)} SVG images into {product_art.ART_DIR}")

    if art_only:
        return 0

    client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
    col = client[MONGODB_DB_NAME]["products"]
    col.create_index([("category", ASCENDING)])
    col.create_index([("name", ASCENDING)])

    if append:
        added = 0
        for doc in docs:
            if col.find_one({"slug": doc["slug"]}) is None:
                col.insert_one(doc)
                added += 1
        print(f"Appended {added} new products (existing catalogue left untouched).")
    else:
        removed = col.delete_many({}).deleted_count
        col.insert_many(docs)
        print(f"Removed {removed} old products, inserted {len(docs)} action figures.")

    print(f"Catalogue now holds {col.count_documents({})} products "
          f"across categories: {', '.join(sorted(col.distinct('category')))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

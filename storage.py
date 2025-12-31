import json
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

COCKTAILS_FILE = DATA_DIR / "cocktails.json"
ORDERS_FILE = DATA_DIR / "orders.json"


def get_all_cocktails() -> list[dict]:
    with open(COCKTAILS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def get_cocktail_by_id(cocktail_id: int) -> dict | None:
    cocktails = get_all_cocktails()
    for c in cocktails:
        if c["id"] == cocktail_id:
            return c
    return None


def get_orders() -> list[dict]:
    if not ORDERS_FILE.exists():
        return []

    with open(ORDERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_orders(orders: list[dict]) -> None:
    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)


def add_order(cocktail: dict, user: dict) -> dict:
    orders = get_orders()

    order_id = (max([o["id"] for o in orders]) + 1) if orders else 1

    order = {
        "id": order_id,
        "cocktail_id": cocktail["id"],
        "cocktail_name": cocktail["name"],
        "user_id": user["id"],
        "username": user.get("username"),
        "created_at": datetime.utcnow().isoformat()
    }

    orders.append(order)
    save_orders(orders)

    return order

def delete_order(order_id: int) -> dict | None:
    orders = get_orders()
    remaining = []
    deleted = None

    for o in orders:
        if o["id"] == order_id:
            deleted = o
        else:
            remaining.append(o)

    if deleted:
        save_orders(remaining)

    return deleted


def set_cocktail_availability(cocktail_id: int, available: bool) -> bool:
    cocktails = get_all_cocktails()
    updated = False

    for c in cocktails:
        if c["id"] == cocktail_id:
            c["available"] = available
            updated = True
            break

    if updated:
        with open(COCKTAILS_FILE, "w", encoding="utf-8") as f:
            json.dump(cocktails, f, ensure_ascii=False, indent=2)

    return updated

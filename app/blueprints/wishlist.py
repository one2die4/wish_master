from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import text

from app.auth import login_required
from app.extensions import db
from app.models.wishlist_item import (
    MAX_TITLE_LENGTH,
    MAX_URL_LENGTH,
    VALID_PRIORITIES,
    WishlistItem,
)

wishlist_bp = Blueprint("wishlist", __name__)

ALLOWED_FIELDS = {"title", "price", "priority", "url", "notes", "purchased"}

SORT_OPTIONS = {
    "created_at": WishlistItem.created_at.asc(),
    "-created_at": WishlistItem.created_at.desc(),
    "price": WishlistItem.price.asc(),
    "-price": WishlistItem.price.desc(),
    "title": WishlistItem.title.asc(),
    "-title": WishlistItem.title.desc(),
    "priority": WishlistItem.priority.asc(),
}


def _parse_item_id(raw_id: str) -> int | None:
    """Parse a positive integer item_id, returning None if malformed."""
    if not raw_id.isdigit():
        return None
    item_id = int(raw_id)
    return item_id if item_id > 0 else None


def _validate_item_fields(payload: dict, *, is_create: bool) -> tuple[dict | None, str | None]:
    """Validate create/update payload. Returns (cleaned_data, error_message)."""
    unknown_fields = set(payload) - ALLOWED_FIELDS
    if unknown_fields:
        names = ", ".join(sorted(unknown_fields))
        return None, f"Unknown field(s): {names}."

    if not is_create and not payload:
        return None, "At least one updatable field is required."

    cleaned: dict = {}

    if is_create or "title" in payload:
        title = payload.get("title")
        if not isinstance(title, str) or not title.strip():
            return None, "Field 'title' must be a non-empty string."
        title = title.strip()
        if len(title) > MAX_TITLE_LENGTH:
            return None, f"Field 'title' must be {MAX_TITLE_LENGTH} characters or fewer."
        cleaned["title"] = title

    if "price" in payload:
        raw_price = payload["price"]
        if raw_price is None:
            cleaned["price"] = None
        elif isinstance(raw_price, bool) or not isinstance(raw_price, (int, float)):
            return None, "Field 'price' must be a non-negative number or null."
        else:
            try:
                price_dec = Decimal(str(raw_price))
            except InvalidOperation:
                return None, "Field 'price' must be a valid number."
            if not price_dec.is_finite() or price_dec < 0:
                return None, "Field 'price' cannot be negative."
            cleaned["price"] = price_dec.quantize(Decimal("0.01"))

    if "priority" in payload:
        priority = payload["priority"]
        if not isinstance(priority, str) or priority.lower() not in VALID_PRIORITIES:
            allowed = ", ".join(VALID_PRIORITIES)
            return None, f"Field 'priority' must be one of: {allowed}."
        cleaned["priority"] = priority.lower()

    if "url" in payload:
        url = payload["url"]
        if url is None:
            cleaned["url"] = None
        elif not isinstance(url, str) or len(url.strip()) > MAX_URL_LENGTH:
            return None, f"Field 'url' must be a string up to {MAX_URL_LENGTH} characters."
        else:
            cleaned["url"] = url.strip() or None

    if "notes" in payload:
        notes = payload["notes"]
        if notes is None:
            cleaned["notes"] = None
        elif not isinstance(notes, str):
            return None, "Field 'notes' must be a string or null."
        else:
            cleaned["notes"] = notes

    if "purchased" in payload:
        purchased = payload["purchased"]
        if not isinstance(purchased, bool):
            return None, "Field 'purchased' must be a boolean."
        cleaned["purchased"] = purchased

    return cleaned, None


@wishlist_bp.get("/health")
def health_check():
    db.session.execute(text("SELECT 1"))
    return (
        jsonify(
            {
                "status": "ok",
                "environment": current_app.config.get("ENV_NAME"),
                "database": "connected",
            }
        ),
        200,
    )


@wishlist_bp.post("/wishlist-items")
@login_required
def create_wishlist_item():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a valid JSON object."}), 400

    cleaned, error = _validate_item_fields(payload, is_create=True)
    if error:
        return jsonify({"error": error}), 400

    item = WishlistItem(user_id=g.current_user.id, **cleaned)
    db.session.add(item)
    db.session.commit()
    return jsonify(item.to_dict()), 201


@wishlist_bp.get("/wishlist-items")
def list_wishlist_items():
    query = db.select(WishlistItem)

    priority = request.args.get("priority")
    if priority is not None:
        if priority.lower() not in VALID_PRIORITIES:
            allowed = ", ".join(VALID_PRIORITIES)
            return jsonify({"error": f"Invalid 'priority' filter. Use one of: {allowed}."}), 400
        query = query.where(WishlistItem.priority == priority.lower())

    purchased_raw = request.args.get("purchased")
    if purchased_raw is not None:
        if purchased_raw.lower() == "true":
            query = query.where(WishlistItem.purchased.is_(True))
        elif purchased_raw.lower() == "false":
            query = query.where(WishlistItem.purchased.is_(False))
        else:
            return jsonify({"error": "Invalid 'purchased' filter. Use 'true' or 'false'."}), 400

    sort_key = request.args.get("sort", "created_at")
    if sort_key not in SORT_OPTIONS:
        allowed = ", ".join(sorted(SORT_OPTIONS))
        return jsonify({"error": f"Invalid 'sort' parameter. Use one of: {allowed}."}), 400
    query = query.order_by(SORT_OPTIONS[sort_key], WishlistItem.id.asc())

    limit_raw = request.args.get("limit")
    if limit_raw is not None:
        if not limit_raw.isdigit() or int(limit_raw) <= 0:
            return jsonify({"error": "Parameter 'limit' must be a positive integer."}), 400
        query = query.limit(int(limit_raw))

    items = db.session.execute(query).scalars().all()
    return jsonify([item.to_dict() for item in items]), 200


@wishlist_bp.get("/wishlist-items/<raw_item_id>")
def get_wishlist_item(raw_item_id: str):
    item_id = _parse_item_id(raw_item_id)
    if item_id is None:
        return jsonify({"error": "Invalid item_id format. Must be a positive integer."}), 400

    item = db.session.get(WishlistItem, item_id)
    if item is None:
        return jsonify({"error": "Wish list item not found."}), 404

    return jsonify(item.to_dict()), 200


@wishlist_bp.patch("/wishlist-items/<raw_item_id>")
@login_required
def update_wishlist_item(raw_item_id: str):
    # 1. Auth already verified by @login_required (401)
    # 2. Validate item_id format (400) & look up item (404)
    item_id = _parse_item_id(raw_item_id)
    if item_id is None:
        return jsonify({"error": "Invalid item_id format. Must be a positive integer."}), 400

    item = db.session.get(WishlistItem, item_id)
    if item is None:
        return jsonify({"error": "Wish list item not found."}), 404

    # 3. Ownership check BEFORE validating/applying changes (403)
    if item.user_id != g.current_user.id:
        return jsonify({"error": "You do not have permission to modify this item."}), 403

    # 4. Validate and apply update payload (400 / 200)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a valid JSON object."}), 400

    cleaned, error = _validate_item_fields(payload, is_create=False)
    if error:
        return jsonify({"error": error}), 400

    for field, value in cleaned.items():
        setattr(item, field, value)

    db.session.commit()
    return jsonify(item.to_dict()), 200


@wishlist_bp.delete("/wishlist-items/<raw_item_id>")
@login_required
def delete_wishlist_item(raw_item_id: str):
    # 1. Auth already verified by @login_required (401)
    # 2. Validate item_id format (400) & look up item (404)
    item_id = _parse_item_id(raw_item_id)
    if item_id is None:
        return jsonify({"error": "Invalid item_id format. Must be a positive integer."}), 400

    item = db.session.get(WishlistItem, item_id)
    if item is None:
        return jsonify({"error": "Wish list item not found."}), 404

    # 3. Ownership check (403)
    if item.user_id != g.current_user.id:
        return jsonify({"error": "You do not have permission to delete this item."}), 403

    db.session.delete(item)
    db.session.commit()
    return "", 204
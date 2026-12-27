from functools import wraps

from flask import g, jsonify, session

from app.extensions import db
from app.models import User


def get_current_user() -> User | None:
    """Return the logged-in User from the signed session, or None."""
    user_id = session.get("user_id")
    if not isinstance(user_id, int):
        return None
    return db.session.get(User, user_id)


def login_required(view_func):
    """Ensure a valid shopper is logged in before running the route (401 otherwise)."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return jsonify({"error": "Authentication required."}), 401
        g.current_user = user
        return view_func(*args, **kwargs)

    return wrapped
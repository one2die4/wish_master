from datetime import datetime, timezone

from app.extensions import db

VALID_PRIORITIES = ("low", "medium", "high")
MAX_TITLE_LENGTH = 200
MAX_URL_LENGTH = 500


class WishlistItem(db.Model):
    """A single wish list item owned by one shopper."""

    __tablename__ = "wishlist_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(MAX_TITLE_LENGTH), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=True)
    priority = db.Column(
        db.String(20),
        nullable=False,
        default="medium",
        server_default="medium",
    )
    url = db.Column(db.String(MAX_URL_LENGTH), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    purchased = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false(),
    )
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    owner = db.relationship("User", back_populates="wishlist_items")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "price": float(self.price) if self.price is not None else None,
            "priority": self.priority,
            "url": self.url,
            "notes": self.notes,
            "purchased": self.purchased,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<WishlistItem id={self.id} user_id={self.user_id} title={self.title!r}>"
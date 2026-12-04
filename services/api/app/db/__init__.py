"""Database ownership and session infrastructure."""

from app.db.base import Base
from app.db.models import OpportunityState

__all__ = ["Base", "OpportunityState"]

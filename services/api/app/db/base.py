from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Single SQLAlchemy metadata owner for the FastAPI control plane."""

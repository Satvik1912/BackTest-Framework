from datetime import datetime

from sqlalchemy import DateTime, LargeBinary, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db import Base


class SwingPrice(Base):
    """The latest 5-year daily chart downloaded for one stock, gzipped."""

    __tablename__ = "swing_prices"

    symbol: Mapped[str] = mapped_column(Text, primary_key=True)
    chart_gz: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SwingScanResult(Base):
    """The latest finished scan of one Nifty list, shared by every user."""

    __tablename__ = "swing_scans"

    index_key: Mapped[str] = mapped_column(Text, primary_key=True)
    result: Mapped[dict] = mapped_column(JSONB, nullable=False)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

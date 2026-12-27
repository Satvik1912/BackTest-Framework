from datetime import datetime
from typing import Optional

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from models import SwingPrice, SwingScanResult


def find_price(db: Session, symbol: str) -> Optional[SwingPrice]:
    return db.get(SwingPrice, symbol)


def upsert_price(db: Session, symbol: str, chart_gz: bytes, fetched_at: datetime) -> None:
    values = {"chart_gz": chart_gz, "fetched_at": fetched_at}
    db.execute(
        insert(SwingPrice)
        .values(symbol=symbol, **values)
        .on_conflict_do_update(index_elements=[SwingPrice.symbol], set_=values)
    )
    db.commit()


def find_scan(db: Session, index_key: str) -> Optional[SwingScanResult]:
    return db.get(SwingScanResult, index_key)


def upsert_scan(db: Session, index_key: str, result: dict, finished_at: datetime) -> None:
    values = {"result": result, "finished_at": finished_at}
    db.execute(
        insert(SwingScanResult)
        .values(index_key=index_key, **values)
        .on_conflict_do_update(index_elements=[SwingScanResult.index_key], set_=values)
    )
    db.commit()

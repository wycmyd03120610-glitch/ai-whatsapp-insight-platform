from datetime import date, datetime, time
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Query, Session

from .models import Message


def get_messages_by_import_and_date_range(
    import_id: int,
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Query:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=400, detail="结束时间不能早于开始时间")

    query = db.query(Message).filter(Message.import_id == import_id)
    if start_date:
        query = query.filter(Message.timestamp >= datetime.combine(start_date, time.min))
    if end_date:
        query = query.filter(Message.timestamp <= datetime.combine(end_date, time.max))
    return query

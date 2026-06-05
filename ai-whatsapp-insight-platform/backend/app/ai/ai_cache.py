import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import AnalysisCache


def get_cache(db: Session, import_id: int, key: str) -> dict[str, Any] | None:
    entry = (
        db.query(AnalysisCache)
        .filter(AnalysisCache.import_id == import_id, AnalysisCache.result_type == key)
        .order_by(AnalysisCache.updated_at.desc())
        .first()
    )
    value = json.loads(entry.cache_json) if entry else None
    db.rollback()
    return value


def set_cache(db: Session, import_id: int, key: str, value: dict[str, Any]) -> None:
    entry = (
        db.query(AnalysisCache)
        .filter(AnalysisCache.import_id == import_id, AnalysisCache.result_type == key)
        .order_by(AnalysisCache.updated_at.desc())
        .first()
    )
    if entry:
        entry.cache_json = json.dumps(value, ensure_ascii=False)
    else:
        db.add(AnalysisCache(import_id=import_id, result_type=key, cache_json=json.dumps(value, ensure_ascii=False)))
    db.commit()

import unittest
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.message_queries import get_messages_by_import_and_date_range
from app.models import ImportRecord, Message


class MessageQueryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        record = ImportRecord(
            original_filename="sample.txt",
            saved_path="sample.txt",
            source_type="txt",
            status="success",
        )
        self.db.add(record)
        self.db.flush()
        self.import_id = record.id
        self.db.add_all(
            [
                _message(self.import_id, datetime(2025, 7, 1, 0, 0, 0), "start"),
                _message(self.import_id, datetime(2025, 7, 31, 23, 59, 59), "end"),
                _message(self.import_id, datetime(2025, 8, 1, 0, 0, 0), "outside"),
            ]
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_date_range_includes_whole_boundary_days(self):
        messages = get_messages_by_import_and_date_range(
            self.import_id,
            self.db,
            date(2025, 7, 1),
            date(2025, 7, 31),
        ).all()

        self.assertEqual([message.content for message in messages], ["start", "end"])

    def test_invalid_range_raises_400(self):
        with self.assertRaises(HTTPException) as context:
            get_messages_by_import_and_date_range(
                self.import_id,
                self.db,
                date(2025, 7, 31),
                date(2025, 7, 1),
            )

        self.assertEqual(context.exception.status_code, 400)


def _message(import_id: int, timestamp: datetime, content: str) -> Message:
    return Message(
        import_id=import_id,
        timestamp=timestamp,
        sender="A",
        content=content,
        message_type="text",
        has_media=False,
        raw_line=content,
    )


if __name__ == "__main__":
    unittest.main()

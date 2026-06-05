import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main
from app.analysis_result import load_analysis_result as load_result_file
from app.analysis_result import save_analysis_result as save_result_file
from app.database import Base


class UploadExportIntegrationTests(unittest.TestCase):
    def test_upload_generates_analysis_result_and_exports_reports(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            engine = create_engine(f"sqlite:///{(temp_path / 'test.db').as_posix()}", connect_args={"check_same_thread": False})
            TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
            Base.metadata.create_all(bind=engine)

            def override_get_db():
                db = TestingSessionLocal()
                try:
                    yield db
                finally:
                    db.close()

            def save_to_temp(analysis_result):
                return save_result_file(analysis_result, output_dir=temp_path / "analysis_results")

            def load_from_temp(chat_id):
                return load_result_file(chat_id, output_dir=temp_path / "analysis_results")

            main.app.dependency_overrides[main.get_db] = override_get_db
            try:
                with patch("app.main.UPLOAD_DIR", temp_path / "uploads"), patch(
                    "app.main.REPORT_EXPORT_DIR", temp_path / "exports"
                ), patch("app.main.save_analysis_result", side_effect=save_to_temp), patch(
                    "app.main.load_analysis_result", side_effect=load_from_temp
                ):
                    (temp_path / "uploads").mkdir()
                    (temp_path / "exports").mkdir()
                    client = TestClient(main.app)
                    sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sample_whatsapp_chat.txt"
                    with sample_path.open("rb") as sample_file:
                        upload_response = client.post(
                            f"{main.API_PREFIX}/uploads",
                            files={"file": ("sample_whatsapp_chat.txt", sample_file, "text/plain")},
                        )

                    self.assertEqual(upload_response.status_code, 200)
                    import_record = upload_response.json()["import_record"]
                    import_id = import_record["id"]
                    self.assertEqual(import_record["status"], "success")
                    self.assertGreater(import_record["message_count"], 0)

                    chat_id = f"chat_{import_id:06d}"
                    analysis_response = client.get(f"{main.API_PREFIX}/analysis-results/{chat_id}")
                    self.assertEqual(analysis_response.status_code, 200)
                    analysis_result = analysis_response.json()
                    self.assertEqual(analysis_result["metadata"]["chat_id"], chat_id)
                    self.assertIn("complaint_analysis", analysis_result)

                    excel_response = client.get(f"{main.API_PREFIX}/imports/{import_id}/export/excel")
                    self.assertEqual(excel_response.status_code, 200)
                    self.assertTrue(zipfile.is_zipfile(_bytes_path(temp_path, "report.xlsx", excel_response.content)))

                    markdown_response = client.get(f"{main.API_PREFIX}/imports/{import_id}/export/markdown")
                    self.assertEqual(markdown_response.status_code, 200)
                    self.assertIn("WhatsApp", markdown_response.text)

                    pdf_response = client.get(f"{main.API_PREFIX}/imports/{import_id}/export/pdf")
                    self.assertEqual(pdf_response.status_code, 200)
                    self.assertEqual(pdf_response.headers["content-type"], "application/pdf")
                    self.assertTrue(pdf_response.content.startswith(b"%PDF-"))
                    self.assertIn(b"%%EOF", pdf_response.content[-64:])
            finally:
                main.app.dependency_overrides.clear()
                engine.dispose()


def _bytes_path(temp_path: Path, filename: str, content: bytes) -> Path:
    output_path = temp_path / filename
    output_path.write_bytes(content)
    return output_path


if __name__ == "__main__":
    unittest.main()

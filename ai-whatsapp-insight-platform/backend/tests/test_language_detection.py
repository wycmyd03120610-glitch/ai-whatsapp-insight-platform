import unittest

from app.ai.language_detector import detect_language, language_distribution
from app.parser import _detect_language as detect_import_language


class LanguageDetectionTests(unittest.TestCase):
    def test_ai_language_detector_supports_added_languages(self):
        samples = {
            "pt": "Olá, preciso de ajuda com este problema, obrigado",
            "es": "Hola, necesito ayuda con este problema, gracias",
            "ar": "مرحبا أحتاج مساعدة في هذه المشكلة",
            "vi": "Xin chào, tôi cần giúp đỡ với vấn đề này",
            "fil": "Kumusta, kailangan ko ng tulong sa problema",
            "th": "สวัสดี ฉันต้องการความช่วยเหลือ",
            "ja": "こんにちは、この問題について助けてください",
        }

        for expected, text in samples.items():
            with self.subTest(language=expected):
                self.assertEqual(detect_language(text), expected)

    def test_import_language_detector_supports_added_languages(self):
        samples = {
            "pt": "Olá, preciso de ajuda com este problema, obrigado",
            "es": "Hola, necesito ayuda con este problema, gracias",
            "ar": "مرحبا أحتاج مساعدة في هذه المشكلة",
            "vi": "Xin chào, tôi cần giúp đỡ với vấn đề này",
            "fil": "Kumusta, kailangan ko ng tulong sa problema",
            "th": "สวัสดี ฉันต้องการความช่วยเหลือ",
            "ja": "こんにちは、この問題について助けてください",
        }

        for expected, text in samples.items():
            with self.subTest(language=expected):
                self.assertEqual(detect_import_language(text), expected)

    def test_language_distribution_counts_added_languages(self):
        distribution = language_distribution(
            [
                "Olá, obrigado pela ajuda",
                "Hola, gracias por la ayuda",
                "مرحبا أحتاج مساعدة",
                "สวัสดี ฉันต้องการความช่วยเหลือ",
            ]
        )

        self.assertEqual(distribution["pt"], 1)
        self.assertEqual(distribution["es"], 1)
        self.assertEqual(distribution["ar"], 1)
        self.assertEqual(distribution["th"], 1)


if __name__ == "__main__":
    unittest.main()

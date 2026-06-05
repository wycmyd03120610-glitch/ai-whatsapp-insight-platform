from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def load_stopwords() -> set[str]:
    words: set[str] = set()
    for path in BASE_DIR.glob("*.txt"):
        words.update(
            line.strip().lower()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    return words

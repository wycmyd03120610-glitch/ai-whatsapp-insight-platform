import os

DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODELS = (
    "deepseek/deepseek-chat-v3-0324:free",
    "meta-llama/llama-3.3-70b-instruct:free",
)


def openrouter_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "")


def openrouter_base_url() -> str:
    return os.getenv("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL)


def openrouter_models() -> list[str]:
    configured = os.getenv("OPENROUTER_MODELS")
    if configured:
        return [item.strip() for item in configured.split(",") if item.strip()]
    return list(DEFAULT_OPENROUTER_MODELS)


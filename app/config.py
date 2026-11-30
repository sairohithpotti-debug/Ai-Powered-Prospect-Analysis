import os
from pydantic import BaseModel


class Settings(BaseModel):
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "gemini-3.1-flash-lite")
    search_api_key: str = os.getenv("SEARCH_API_KEY", "")
    request_timeout_seconds: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "15.0"))
    max_results_per_platform: int = int(os.getenv("MAX_RESULTS_PER_PLATFORM", "10"))


settings = Settings()

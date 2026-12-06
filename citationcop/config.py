"""Environment-only provider settings. Secrets are never returned by the API."""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

def flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes"}

@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("CITATIONCOP_DATA_DIR", "data")))
    llm_base_url: str = field(default_factory=lambda: os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"))
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    llm_enabled: bool = field(default_factory=lambda: flag("LLM_ENABLED"))
    llm_json_mode: bool = field(default_factory=lambda: flag("LLM_JSON_MODE", "true"))
    llm_token_parameter: str = field(default_factory=lambda: os.getenv("LLM_TOKEN_PARAMETER", "max_completion_tokens"))
    llm_max_output: int = field(default_factory=lambda: int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "1400")))
    llm_input_rate: float = field(default_factory=lambda: float(os.getenv("LLM_INPUT_USD_PER_MILLION", "0")))
    llm_output_rate: float = field(default_factory=lambda: float(os.getenv("LLM_OUTPUT_USD_PER_MILLION", "0")))
    llm_local: bool = field(default_factory=lambda: flag("LLM_LOCAL"))
    daily_budget: float = field(default_factory=lambda: float(os.getenv("DAILY_LLM_BUDGET_USD", "2")))
    max_calls: int = field(default_factory=lambda: int(os.getenv("MAX_LLM_CALLS_PER_AUDIT", "80")))
    max_upload_mb: int = 15
    max_text_chars: int = 180000
    max_source_chars: int = 250000
    max_pdf_pages: int = 80
    max_sentences: int = 250
    max_sources: int = 80
    external_search: bool = field(default_factory=lambda: flag("ENABLE_EXTERNAL_SEARCH"))
    openalex_key: str = field(default_factory=lambda: os.getenv("OPENALEX_API_KEY", ""))
    contact_email: str = field(default_factory=lambda: os.getenv("SCHOLARLY_CONTACT_EMAIL", ""))
    log_prompt_text: bool = field(default_factory=lambda: flag("LOG_PROMPT_TEXT"))
    allowed_hosts: list[str] = field(default_factory=lambda: os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,::1,testserver").split(","))

    def __post_init__(self):
        if self.llm_token_parameter not in {"max_tokens", "max_completion_tokens"}:
            raise ValueError("LLM_TOKEN_PARAMETER must be max_tokens or max_completion_tokens")
        if self.daily_budget < 0 or min(self.llm_input_rate, self.llm_output_rate) < 0:
            raise ValueError("Costs cannot be negative")
        if not 64 <= self.llm_max_output <= 16000:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be between 64 and 16000")
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def public(self) -> dict:
        ready = self.llm_enabled and bool(self.llm_model) and (self.llm_local or bool(self.llm_api_key))
        prices_set = self.llm_local or (self.llm_input_rate > 0 and self.llm_output_rate > 0)
        return {"version": "1.0.0", "live_ready": ready and prices_set,
                "llm_enabled": self.llm_enabled, "model": self.llm_model,
                "local_model": self.llm_local, "prices_configured": prices_set,
                "external_search": self.external_search, "daily_budget_usd": self.daily_budget,
                "max_calls_per_audit": self.max_calls, "max_upload_mb": self.max_upload_mb,
                "max_sentences": self.max_sentences, "prompt_text_logging": self.log_prompt_text,
                "privacy": "Local single-user application. Live mode sends selected manuscript text and evidence to your configured provider."}

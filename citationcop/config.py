"""Environment-only provider settings. Secrets are never returned by the API."""
from __future__ import annotations
import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

def flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes"}

# Named OpenAI-compatible profiles selectable per run; each reads <PREFIX>_API_KEY, _MODEL and rates.
PROVIDER_PRESETS = {
    "gemini": {"label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "token_parameter": "max_tokens", "json_mode": "true"},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "token_parameter": "max_completion_tokens", "json_mode": "true"},
    # Anthropic's compatibility layer returns HTTP 400 for response_format={"type":"json_object"}.
    "anthropic": {"label": "Anthropic Claude", "base_url": "https://api.anthropic.com/v1", "token_parameter": "max_tokens", "json_mode": "false"},
}

def load_providers() -> dict[str, dict]:
    out = {}
    for name, preset in PROVIDER_PRESETS.items():
        prefix = name.upper()
        key, model = os.getenv(f"{prefix}_API_KEY", ""), os.getenv(f"{prefix}_MODEL", "")
        if not (key and model): continue
        out[name] = {"label": preset["label"], "base_url": os.getenv(f"{prefix}_BASE_URL", preset["base_url"]),
                     "api_key": key, "model": model,
                     "token_parameter": os.getenv(f"{prefix}_TOKEN_PARAMETER", preset["token_parameter"]),
                     "json_mode": flag(f"{prefix}_JSON_MODE", preset["json_mode"]),
                     "input_rate": float(os.getenv(f"{prefix}_INPUT_USD_PER_MILLION", "0")),
                     "output_rate": float(os.getenv(f"{prefix}_OUTPUT_USD_PER_MILLION", "0"))}
    return out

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
    providers: dict[str, dict] = field(default_factory=load_providers)

    def __post_init__(self):
        if self.llm_token_parameter not in {"max_tokens", "max_completion_tokens"}:
            raise ValueError("LLM_TOKEN_PARAMETER must be max_tokens or max_completion_tokens")
        if self.daily_budget < 0 or min(self.llm_input_rate, self.llm_output_rate) < 0:
            raise ValueError("Costs cannot be negative")
        if not 64 <= self.llm_max_output <= 16000:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be between 64 and 16000")
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def for_provider(self, name: str) -> "Settings":
        """Return settings whose llm_* fields come from a named profile; '' keeps the LLM_* block."""
        if not name: return self
        p = self.providers.get(name)
        if p is None: raise ValueError(f"Provider '{name}' is not configured. Set {name.upper()}_API_KEY and {name.upper()}_MODEL in .env.")
        return replace(self, llm_base_url=p["base_url"], llm_api_key=p["api_key"], llm_model=p["model"],
                       llm_token_parameter=p["token_parameter"], llm_json_mode=p["json_mode"], llm_input_rate=p["input_rate"],
                       llm_output_rate=p["output_rate"], llm_local=False)

    def public(self) -> dict:
        ready = self.llm_enabled and bool(self.llm_model) and (self.llm_local or bool(self.llm_api_key))
        prices_set = self.llm_local or (self.llm_input_rate > 0 and self.llm_output_rate > 0)
        providers = [{"id": "", "label": "Custom (LLM_* settings)", "model": self.llm_model}] if ready and prices_set else []
        for name, p in self.providers.items():
            if self.llm_enabled and p["input_rate"] > 0 and p["output_rate"] > 0:
                providers.append({"id": name, "label": p["label"], "model": p["model"]})
        return {"version": "1.0.0", "live_ready": ready and prices_set, "providers": providers,
                "llm_enabled": self.llm_enabled, "model": self.llm_model,
                "local_model": self.llm_local, "prices_configured": prices_set,
                "external_search": self.external_search, "daily_budget_usd": self.daily_budget,
                "max_calls_per_audit": self.max_calls, "max_upload_mb": self.max_upload_mb,
                "max_sentences": self.max_sentences, "prompt_text_logging": self.log_prompt_text,
                "privacy": "Local single-user application. Live mode sends selected manuscript text and evidence to your configured provider."}

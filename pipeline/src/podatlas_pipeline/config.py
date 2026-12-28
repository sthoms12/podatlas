"""Configuration settings for the PodAtlas pipeline."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class PipelineSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="PODATLAS_", extra="ignore")

    podcast_index_key: str = ""
    podcast_index_secret: str = ""
    nps_api_key: str = ""
    llm_base_url: str = "http://localhost:8000/v1"
    llm_api_key: str = "EMPTY"
    llm_model: str = "Qwen/Qwen2.5-7B-Instruct"
    llm_max_chars: int = 36000
    llm_max_retries: int = 4
    llm_reasoning_effort: str = ""
    llm_triage_enabled: bool = False
    llm_triage_model: str = ""
    llm_triage_reasoning_effort: str = ""
    llm_triage_intro_chars: int = 2000

    transcribe_backend: str = "auto"  # auto | local | groq | cloudflare | skip_audio
    whisper_model: str = "large-v3-turbo"
    whisper_device: str = "cuda"
    whisper_compute_type: str = "float16"
    groq_api_key: str = ""
    groq_whisper_model: str = "whisper-large-v3-turbo"
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_whisper_model: str = "@cf/openai/whisper-large-v3-turbo"

    shows_csv: Path = Path("shows.csv")
    cache_dir: Path = Path("cache")
    output_dir: Path = Path("../web/public")
    site_base_url: str = "https://podatlas.app"
    min_duration_sec: int = 600

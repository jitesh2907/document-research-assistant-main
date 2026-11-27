from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime configuration for the local research assistant backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Local Multi-Document Research Assistant"
    data_dir: Path = BASE_DIR / "data"
    upload_dir: Path = BASE_DIR / "data" / "uploads"
    qdrant_path: Path = BASE_DIR / "data" / "qdrant"
    qdrant_url: str = ""
    metadata_path: Path = BASE_DIR / "data" / "documents.json"
    db_path: Path = BASE_DIR / "data" / "assistant.db"

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    qdrant_collection: str = "research_paragraphs"

    # Inference mode: "auto" | "local" | "cloud"
    inference_mode: str = "auto"
    # LLM provider: "auto" | "ollama" | "groq" | "openai" | "gemini" | "extractive"
    llm_provider: str = "auto"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    auto_load_samples: bool = True

    chunk_max_chars: int = 1200
    chunk_min_chars: int = 30
    top_k_dense: int = 12
    top_k_bm25: int = 12
    top_k_fused: int = 8
    rrf_k: int = 60
    max_rewrites: int = 1
    max_verification_retries: int = 1

    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.qdrant_path.mkdir(parents=True, exist_ok=True)
    return settings

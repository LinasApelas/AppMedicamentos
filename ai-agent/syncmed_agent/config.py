import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    api_key: str = field(default="", repr=False)
    model: str = "openai/gpt-oss-20b"
    pdf_path: Path = ROOT / "knowledge" / "FAQ_SyncMed.pdf"
    index_path: Path = ROOT / "data" / "chroma"
    max_distance: float = 0.25
    ttl_seconds: int = 1800
    max_conversations: int = 200
    requests_per_minute: int = 12
    cors_origins: tuple[str, ...] = ("http://localhost:8081", "http://localhost:19006")

    @classmethod
    def from_env(cls):
        settings = cls(
            api_key=os.getenv("GROQ_API_KEY", "").strip(),
            model=os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b"),
            max_distance=float(os.getenv("FAQ_MAX_DISTANCE", "0.25")),
            ttl_seconds=int(os.getenv("CONVERSATION_TTL_SECONDS", "1800")),
            max_conversations=int(os.getenv("MAX_CONVERSATIONS", "200")),
            requests_per_minute=int(os.getenv("REQUESTS_PER_MINUTE", "12")),
            cors_origins=tuple(s.strip() for s in os.getenv(
                "CORS_ORIGINS", "http://localhost:8081,http://localhost:19006"
            ).split(",") if s.strip()),
        )
        if not 0 < settings.max_distance < 2 or min(
            settings.ttl_seconds, settings.max_conversations, settings.requests_per_minute
        ) < 1:
            raise ValueError("Configuração do assistente inválida.")
        return settings

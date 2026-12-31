import os
from pathlib import Path
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Carrega .env se existir (sem dependência de python-dotenv)
_env_file = BASE_DIR.parent / ".env"
if _env_file.exists():
    for line in _env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

class Settings(BaseModel):
    APP_NAME: str = "Ágora"
    APP_VERSION: str = "0.8.0-E3-dev"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    DATABASE_URL: str = f"sqlite:///{DATA_DIR / 'agora.db'}"

    # Provedor e modelo
    MODEL_PROVIDER: str = os.environ.get("MODEL_PROVIDER", "mock")
    OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    # Modo de operação
    DEMO_MODE: bool = MODEL_PROVIDER == "mock"
    MAX_INACTIVITY_SECONDS: int = int(os.environ.get("MAX_INACTIVITY_SECONDS", "120"))
    PRESENCE_RESPONSE_SECONDS: int = int(os.environ.get("PRESENCE_RESPONSE_SECONDS", "30"))
    WAIT_REQUEST_DEFER_SECONDS: int = int(os.environ.get("WAIT_REQUEST_DEFER_SECONDS", "300"))
    VOICE_DIRECTION: str = "Masculina, serena, sóbria, formal"

    # Reconhecimento vocal local (E6 — SpeechBrain / ECAPA-TDNN)
    SPEAKER_HIGH_THRESHOLD: float = float(os.environ.get("SPEAKER_HIGH_THRESHOLD", "0.62"))
    SPEAKER_LOW_THRESHOLD: float = float(os.environ.get("SPEAKER_LOW_THRESHOLD", "0.42"))
    SPEAKER_MIN_MARGIN: float = float(os.environ.get("SPEAKER_MIN_MARGIN", "0.08"))
    SPEAKER_OVERLAP_SCORE_GAP: float = float(os.environ.get("SPEAKER_OVERLAP_SCORE_GAP", "0.04"))

settings = Settings()

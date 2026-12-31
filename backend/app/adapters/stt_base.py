"""
adapters/stt_base.py — Contrato substituível para transcrição local de fala (STT).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class STTResult:
    text: str
    language: str = "pt"
    duration_seconds: float = 0.0
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None


class SpeechToTextAdapter(ABC):
    """Interface abstrata para transcrição de áudio em texto."""

    model_name: str = "unknown"

    @abstractmethod
    def is_available(self) -> bool:
        """Indica se as dependências do motor STT estão disponíveis."""

    @abstractmethod
    def transcribe(self, audio_bytes: bytes, language: str = "pt") -> STTResult:
        """Transcreve áudio WAV PCM para texto."""

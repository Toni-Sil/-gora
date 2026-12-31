"""
adapters/speaker_base.py — Contrato substituível para reconhecimento vocal (E6 / ID01-ID12).

Isola o motor biométrico (local SpeechBrain/ECAPA-TDNN ou futuro remoto) da lógica
de sessão, persistência e isolamento de perfis.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class SpeakerMatchStatus(str, Enum):
    KNOWN = "known"              # Correspondência acima do limiar alto
    UNCERTAIN = "uncertain"      # Zona cinzenta: exige pergunta única (política híbrida 4-C)
    UNKNOWN = "unknown"          # Abaixo do limiar baixo -> Visitante
    OVERLAP = "overlap"          # Sobreposição de vozes -> suspender atribuição imediatamente
    UNAVAILABLE = "unavailable"  # Motor indisponível ou áudio inválido/insuficiente


@dataclass
class SpeakerEmbeddingResult:
    embedding: Optional[List[float]]
    model_version: str
    quality_score: float = 0.0
    duration_seconds: float = 0.0
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.embedding is not None and self.error is None


@dataclass
class SpeakerMatchResult:
    status: SpeakerMatchStatus
    profile_id: Optional[str] = None
    profile_name: Optional[str] = None
    score: float = 0.0
    second_best_score: float = 0.0
    margin: float = 0.0
    reason: str = ""
    candidates: List[Dict[str, object]] = field(default_factory=list)


class SpeakerRecognizerAdapter(ABC):
    """Interface abstrata para extração de embedding e comparação de locutores."""

    model_version: str = "unknown"

    @abstractmethod
    def is_available(self) -> bool:
        """Indica se o motor e suas dependências estão prontos para uso."""

    @abstractmethod
    def extract_embedding(self, audio_bytes: bytes, sample_rate: int = 16000) -> SpeakerEmbeddingResult:
        """Extrai o vetor biométrico de uma amostra de áudio (WAV PCM recomendado)."""

    @abstractmethod
    def compare_embeddings(self, emb_a: List[float], emb_b: List[float]) -> float:
        """Calcula similaridade entre dois embeddings (ex.: cosseno em [-1, 1])."""


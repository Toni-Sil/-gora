"""
adapters/speechbrain_speaker.py — Reconhecimento vocal local com SpeechBrain ECAPA-TDNN (E6).

Prioriza precisão de identificação 100% local em CPU no Windows, com:
  - Carregamento lazy (só inicializa o modelo quando o usuário cadastra ou verifica voz).
  - Decodificação robusta de WAV PCM para mono 16kHz.
  - Verificação de qualidade mínima (duração e energia RMS).
  - Similaridade de cosseno normalizada.
"""

import io
import logging
import math
import wave
from pathlib import Path
from typing import List, Optional, Tuple

from backend.app.adapters.speaker_base import (
    SpeakerEmbeddingResult,
    SpeakerRecognizerAdapter,
)
from backend.app.core.config import DATA_DIR

logger = logging.getLogger("agora.speechbrain_speaker")

TARGET_SAMPLE_RATE = 16000
MIN_DURATION_SECONDS = 1.2
MIN_RMS_ENERGY = 0.008
DEFAULT_MODEL_SOURCE = "speechbrain/spkrec-ecapa-voxceleb"
DEFAULT_MODEL_VERSION = "speechbrain-ecapa-voxceleb-v1"
MODEL_CACHE_DIR = DATA_DIR / "models" / "ecapa_tdnn"


def _decode_wav_mono_float(audio_bytes: bytes) -> Tuple[List[float], int, float]:
    """
    Decodifica bytes WAV PCM (8, 16 ou 32 bits) para lista float32 em [-1, 1] e mono.
    Evita falhas de backend externo (ffmpeg/sox) no Windows para gravações WAV diretas.
    """
    import struct

    with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_frames = wf.readframes(n_frames)

    if n_frames == 0 or sample_rate <= 0:
        raise ValueError("Áudio WAV vazio ou taxa de amostragem inválida.")

    duration = n_frames / float(sample_rate)

    if sample_width == 2:
        fmt = f"<{n_frames * channels}h"
        ints = struct.unpack(fmt, raw_frames)
        scale = 32768.0
        samples = [s / scale for s in ints]
    elif sample_width == 1:
        samples = [(b - 128) / 128.0 for b in raw_frames]
    elif sample_width == 4:
        fmt = f"<{n_frames * channels}i"
        ints = struct.unpack(fmt, raw_frames)
        scale = 2147483648.0
        samples = [s / scale for s in ints]
    else:
        raise ValueError(f"Largura de amostra WAV não suportada: {sample_width * 8} bits.")

    if channels > 1:
        mono = []
        for i in range(0, len(samples), channels):
            mono.append(sum(samples[i:i + channels]) / channels)
        samples = mono

    return samples, sample_rate, duration


def _compute_rms(samples: List[float]) -> float:
    if not samples:
        return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples))


def _resample_linear(samples: List[float], src_rate: int, dst_rate: int) -> List[float]:
    if src_rate == dst_rate or not samples:
        return samples
    ratio = src_rate / float(dst_rate)
    out_len = max(1, int(len(samples) / ratio))
    out = []
    max_idx = len(samples) - 1
    for i in range(out_len):
        pos = i * ratio
        idx = int(pos)
        frac = pos - idx
        if idx >= max_idx:
            out.append(samples[max_idx])
        else:
            out.append(samples[idx] * (1.0 - frac) + samples[idx + 1] * frac)
    return out


class SpeechBrainSpeakerAdapter(SpeakerRecognizerAdapter):
    """Adaptador local usando SpeechBrain ECAPA-TDNN (VoxCeleb)."""

    model_version = DEFAULT_MODEL_VERSION

    def __init__(self, model_source: str = DEFAULT_MODEL_SOURCE, savedir: Optional[Path] = None):
        self.model_source = model_source
        self.savedir = Path(savedir) if savedir else MODEL_CACHE_DIR
        self._classifier = None
        self._load_error: Optional[str] = None

    def is_available(self) -> bool:
        try:
            import importlib.util
            return (
                importlib.util.find_spec("torch") is not None
                and importlib.util.find_spec("speechbrain") is not None
            )
        except Exception as exc:
            self._load_error = str(exc)
            return False

    def _ensure_loaded(self):
        if self._classifier is not None:
            return self._classifier
        if not self.is_available():
            raise RuntimeError(
                f"Dependências de reconhecimento vocal indisponíveis (torch/speechbrain): {self._load_error}"
            )
        self.savedir.mkdir(parents=True, exist_ok=True)
        try:
            # Compatibilidade com SpeechBrain 1.x e 0.5.x
            try:
                from speechbrain.inference.speaker import EncoderClassifier
            except ImportError:
                from speechbrain.pretrained import EncoderClassifier

            logger.info("Carregando modelo local ECAPA-TDNN em %s ...", self.savedir)
            extra_kwargs = {}
            try:
                from speechbrain.utils.fetching import LocalStrategy
                extra_kwargs["local_strategy"] = LocalStrategy.COPY
            except ImportError:
                pass
            self._classifier = EncoderClassifier.from_hparams(
                source=self.model_source,
                savedir=str(self.savedir),
                run_opts={"device": "cpu"},
                **extra_kwargs,
            )
            logger.info("Modelo ECAPA-TDNN carregado com sucesso (CPU).")
            return self._classifier
        except Exception as exc:
            self._load_error = str(exc)
            logger.error("Falha ao carregar ECAPA-TDNN: %s", exc)
            raise RuntimeError(f"Falha ao carregar modelo ECAPA-TDNN: {exc}") from exc

    def _decode_audio(self, audio_bytes: bytes, sample_rate: int = TARGET_SAMPLE_RATE) -> Tuple[List[float], int, float]:
        if not audio_bytes:
            raise ValueError("Nenhum áudio recebido.")
        try:
            return _decode_wav_mono_float(audio_bytes)
        except Exception:
            # Fallback via soundfile para FLAC/OGG/WAV não-PCM quando instalado
            import soundfile as sf
            import numpy as np

            data, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            samples = data.tolist()
            duration = len(samples) / float(sr) if sr > 0 else 0.0
            return samples, int(sr), duration

    def extract_embedding(self, audio_bytes: bytes, sample_rate: int = TARGET_SAMPLE_RATE) -> SpeakerEmbeddingResult:
        try:
            samples, sr, duration = self._decode_audio(audio_bytes, sample_rate)
        except Exception as exc:
            return SpeakerEmbeddingResult(
                embedding=None,
                model_version=self.model_version,
                error=f"Formato de áudio inválido: {exc}",
            )

        if duration < MIN_DURATION_SECONDS:
            return SpeakerEmbeddingResult(
                embedding=None,
                model_version=self.model_version,
                duration_seconds=round(duration, 2),
                error=f"Amostra muito curta ({duration:.1f}s). Fale por pelo menos {MIN_DURATION_SECONDS:.1f}s.",
            )

        rms = _compute_rms(samples)
        if rms < MIN_RMS_ENERGY:
            return SpeakerEmbeddingResult(
                embedding=None,
                model_version=self.model_version,
                duration_seconds=round(duration, 2),
                quality_score=round(min(1.0, rms / 0.05), 3),
                error="Áudio muito baixo ou silencioso. Aproxime-se do microfone e tente novamente.",
            )

        if sr != TARGET_SAMPLE_RATE:
            samples = _resample_linear(samples, sr, TARGET_SAMPLE_RATE)

        try:
            import torch

            classifier = self._ensure_loaded()
            waveform = torch.tensor(samples, dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                emb_tensor = classifier.encode_batch(waveform)
            vec = emb_tensor.squeeze().cpu().tolist()
            if isinstance(vec, float):
                vec = [vec]

            # Qualidade heurística combinando energia e duração (0.0 a 1.0)
            dur_score = min(1.0, duration / 6.0)
            energy_score = min(1.0, rms / 0.08)
            quality = round(0.5 * dur_score + 0.5 * energy_score, 3)

            return SpeakerEmbeddingResult(
                embedding=[float(x) for x in vec],
                model_version=self.model_version,
                quality_score=quality,
                duration_seconds=round(duration, 2),
            )
        except Exception as exc:
            logger.error("Erro na extração de embedding ECAPA-TDNN: %s", exc)
            return SpeakerEmbeddingResult(
                embedding=None,
                model_version=self.model_version,
                duration_seconds=round(duration, 2),
                error=f"Falha no motor de reconhecimento vocal: {exc}",
            )

    def compare_embeddings(self, emb_a: List[float], emb_b: List[float]) -> float:
        if not emb_a or not emb_b or len(emb_a) != len(emb_b):
            return 0.0
        dot = sum(a * b for a, b in zip(emb_a, emb_b))
        norm_a = math.sqrt(sum(a * a for a in emb_a))
        norm_b = math.sqrt(sum(b * b for b in emb_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)


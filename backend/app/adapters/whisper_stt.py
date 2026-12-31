"""
adapters/whisper_stt.py — Transcrição local de voz (STT) com faster-whisper em CPU.

Roda 100% localmente no Windows (sem depender do serviço de nuvem do Google
nem de webkitSpeechRecognition no Electron).
"""

import importlib.util
import io
import logging
import os
import tempfile
import wave
from pathlib import Path
from typing import Optional

from backend.app.adapters.stt_base import STTResult, SpeechToTextAdapter
from backend.app.core.config import DATA_DIR

logger = logging.getLogger("agora.whisper_stt")

DEFAULT_MODEL_SIZE = os.environ.get("WHISPER_MODEL_SIZE", "base")
WHISPER_CACHE_DIR = DATA_DIR / "models" / "whisper"


def _wav_duration_seconds(audio_bytes: bytes) -> float:
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frames = wf.getnframes()
            sr = wf.getframerate()
            return frames / float(sr) if sr > 0 else 0.0
    except Exception:
        return 0.0


class FasterWhisperAdapter(SpeechToTextAdapter):
    """Adaptador local CPU (compute_type=int8) usando faster-whisper."""

    def __init__(self, model_size: str = DEFAULT_MODEL_SIZE, download_root: Optional[Path] = None):
        self.model_size = model_size
        self.model_name = f"faster-whisper-{model_size}-cpu-int8"
        self.download_root = Path(download_root) if download_root else WHISPER_CACHE_DIR
        self._model = None
        self._load_error: Optional[str] = None

    def is_available(self) -> bool:
        try:
            return importlib.util.find_spec("faster_whisper") is not None
        except Exception as exc:
            self._load_error = str(exc)
            return False

    def _ensure_loaded(self):
        if self._model is not None:
            return self._model
        if not self.is_available():
            raise RuntimeError(
                f"Pacote faster-whisper não instalado: {self._load_error}"
            )
        self.download_root.mkdir(parents=True, exist_ok=True)
        try:
            from faster_whisper import WhisperModel

            logger.info(
                "Carregando modelo local faster-whisper '%s' em %s (CPU int8)...",
                self.model_size,
                self.download_root,
            )
            self._model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type="int8",
                download_root=str(self.download_root),
            )
            logger.info("Modelo faster-whisper '%s' pronto.", self.model_size)
            return self._model
        except Exception as exc:
            self._load_error = str(exc)
            logger.error("Falha ao carregar faster-whisper: %s", exc)
            raise RuntimeError(f"Falha ao carregar modelo STT local: {exc}") from exc

    def transcribe(self, audio_bytes: bytes, language: str = "pt") -> STTResult:
        if not audio_bytes:
            return STTResult(text="", language=language, error="Áudio vazio.")

        duration = _wav_duration_seconds(audio_bytes)
        if duration > 0 and duration < 0.35:
            return STTResult(text="", language=language, duration_seconds=round(duration, 2))

        tmp_path: Optional[str] = None
        try:
            model = self._ensure_loaded()
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name

            segments, info = model.transcribe(
                tmp_path,
                language=language,
                beam_size=1,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 450},
                initial_prompt="Conversa natural em português brasileiro sobre filosofia, política e religião.",
            )
            text = " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip()).strip()
            detected_lang = getattr(info, "language", language) or language
            out_dur = round(float(getattr(info, "duration", duration) or duration), 2)
            return STTResult(text=text, language=detected_lang, duration_seconds=out_dur)
        except Exception as exc:
            logger.error("Erro na transcrição local: %s", exc)
            return STTResult(
                text="",
                language=language,
                duration_seconds=round(duration, 2),
                error=f"Falha na transcrição local: {exc}",
            )
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass


stt_adapter = FasterWhisperAdapter()

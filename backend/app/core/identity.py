"""
core/identity.py — Gerenciador de identidade vocal e política híbrida (E6 / ID01-ID12).

Responsabilidades:
  - Adesão individual fora do diálogo principal (ID08); visitante nunca persiste referência (ID07).
  - Armazenamento de embeddings cifrados em repouso (DPAPI no Windows) no SQLite.
  - Cache em memória invalidado imediatamente em cadastro, atualização ou exclusão (ID11).
  - Política híbrida (4-C):
      * Sobreposição de vozes (overlap) -> suspende atribuição imediatamente (ID09).
      * Incerteza -> pergunta uma única vez; se não confirmar, segue como Visitante (ID04).
      * Baixa confiança / falha técnica -> nunca inventa identidade (ID04).
  - Voz reconhecida NUNCA libera histórico reservado nem substitui o PIN (ID10).
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.adapters.speaker_base import (
    SpeakerMatchResult,
    SpeakerMatchStatus,
    SpeakerRecognizerAdapter,
)
from backend.app.adapters.speechbrain_speaker import SpeechBrainSpeakerAdapter
from backend.app.core.config import settings
from backend.app.core.voice_crypto import (
    decrypt_embedding,
    encrypt_embedding,
    is_dpapi_active,
)
from backend.app.database.connection import SessionLocal
from backend.app.database.models import UserProfileModel, VoiceReferenceModel

logger = logging.getLogger("agora.identity")


def _normalize_profile_name(profile_name: str) -> str:
    return (profile_name or "").strip().title()


def _get_or_create_profile(db: Session, profile_name: str) -> UserProfileModel:
    name = _normalize_profile_name(profile_name)
    profile = db.query(UserProfileModel).filter(UserProfileModel.name == name).first()
    if not profile:
        profile = UserProfileModel(name=name)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


class VoiceIdentityManager:
    def __init__(self, adapter: Optional[SpeakerRecognizerAdapter] = None):
        self.adapter: SpeakerRecognizerAdapter = adapter or SpeechBrainSpeakerAdapter()
        # Cache em memória: profile_id -> dict(profile_id, profile_name, embedding, model_version, quality_score, duration_ms)
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_loaded: bool = False
        # Controle de pergunta única da política híbrida (4-C)
        self._pending_confirmation: Optional[Dict[str, Any]] = None
        self._confirmation_asked: bool = False

    def set_adapter(self, adapter: SpeakerRecognizerAdapter):
        """Permite substituir o motor biométrico (testes ou novo provedor)."""
        self.adapter = adapter

    def invalidate_cache(self):
        """Limpa completamente o cache em memória de referências vocais (ID11)."""
        self._cache.clear()
        self._cache_loaded = False
        self._pending_confirmation = None
        self._confirmation_asked = False

    def _ensure_cache(self):
        if self._cache_loaded:
            return
        db: Session = SessionLocal()
        try:
            refs = db.query(VoiceReferenceModel).all()
            loaded: Dict[str, Dict[str, Any]] = {}
            for ref in refs:
                try:
                    emb = decrypt_embedding(ref.embedding_encrypted)
                    loaded[ref.profile_id] = {
                        "id": ref.id,
                        "profile_id": ref.profile_id,
                        "profile_name": ref.profile_name,
                        "embedding": emb,
                        "model_version": ref.model_version,
                        "quality_score": ref.quality_score,
                        "duration_ms": ref.duration_ms,
                        "created_at": ref.created_at.isoformat() if ref.created_at else None,
                    }
                except Exception as exc:
                    logger.error("Falha ao decifrar referência vocal do perfil %s: %s", ref.profile_name, exc)
            self._cache = loaded
            self._cache_loaded = True
        finally:
            db.close()

    # ──────────────────────────────────────────────
    # Adesão, consulta e exclusão (fora do diálogo — 5-A)
    # ──────────────────────────────────────────────

    def enroll_voice(
        self,
        profile_name: str,
        audio_bytes: bytes,
        consent_confirmed: bool = False,
        sample_rate: int = 16000,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Cadastra ou atualiza a referência vocal de um perfil.
        Recusa Visitante (ID07) e exige consentimento explícito (ID08).
        """
        clean_name = _normalize_profile_name(profile_name)
        if not clean_name or clean_name.casefold() == "visitante":
            return False, "Visitantes não podem gravar referência vocal persistente (ID07).", None
        if not consent_confirmed:
            return False, "O cadastro vocal exige adesão explícita do usuário fora do diálogo principal (ID08).", None

        result = self.adapter.extract_embedding(audio_bytes, sample_rate=sample_rate)
        if not result.ok or not result.embedding:
            return False, result.error or "Não foi possível extrair a assinatura vocal.", None

        try:
            encrypted = encrypt_embedding(result.embedding)
        except Exception as exc:
            logger.error("Falha ao cifrar embedding vocal: %s", exc)
            return False, f"Falha ao proteger referência vocal em repouso: {exc}", None

        db: Session = SessionLocal()
        try:
            profile = _get_or_create_profile(db, clean_name)
            existing = (
                db.query(VoiceReferenceModel)
                .filter(VoiceReferenceModel.profile_id == profile.id)
                .first()
            )
            quality_int = int(round(max(0.0, min(1.0, result.quality_score)) * 100))
            duration_ms = int(round(max(0.0, result.duration_seconds) * 1000))
            now = datetime.now(timezone.utc)

            if existing:
                existing.profile_name = profile.name
                existing.embedding_encrypted = encrypted
                existing.model_version = result.model_version
                existing.quality_score = quality_int
                existing.duration_ms = duration_ms
                existing.consent_confirmed = True
                existing.updated_at = now
                ref = existing
            else:
                ref = VoiceReferenceModel(
                    profile_id=profile.id,
                    profile_name=profile.name,
                    embedding_encrypted=encrypted,
                    model_version=result.model_version,
                    quality_score=quality_int,
                    duration_ms=duration_ms,
                    consent_confirmed=True,
                )
                db.add(ref)

            db.commit()
            db.refresh(ref)

            self.invalidate_cache()
            meta = {
                "id": ref.id,
                "profile_id": ref.profile_id,
                "profile_name": ref.profile_name,
                "model_version": ref.model_version,
                "quality_score": ref.quality_score,
                "duration_seconds": round(duration_ms / 1000.0, 2),
                "encrypted_with": "dpapi" if is_dpapi_active() else "local_fallback",
                "created_at": ref.created_at.isoformat() if ref.created_at else None,
            }
            logger.info("Referência vocal salva para '%s' (qualidade=%d%%).", ref.profile_name, quality_int)
            return True, "Referência vocal cadastrada com segurança local.", meta
        finally:
            db.close()

    def delete_voice(self, profile_name: str) -> bool:
        """Remove a referência vocal do SQLite e invalida o cache em memória imediatamente (ID11)."""
        clean_name = _normalize_profile_name(profile_name)
        if not clean_name:
            return False

        db: Session = SessionLocal()
        try:
            ref = (
                db.query(VoiceReferenceModel)
                .filter(VoiceReferenceModel.profile_name == clean_name)
                .first()
            )
            if not ref:
                return False
            db.delete(ref)
            db.commit()
            self.invalidate_cache()
            logger.info("Referência vocal excluída e cache invalidado para '%s'.", clean_name)
            return True
        finally:
            db.close()

    def list_enrolled_profiles(self) -> List[Dict[str, Any]]:
        """Retorna metadados das referências vocais cadastradas (nunca expõe o embedding)."""
        db: Session = SessionLocal()
        try:
            refs = db.query(VoiceReferenceModel).order_by(VoiceReferenceModel.profile_name.asc()).all()
            return [
                {
                    "id": r.id,
                    "profile_id": r.profile_id,
                    "profile_name": r.profile_name,
                    "model_version": r.model_version,
                    "quality_score": r.quality_score,
                    "duration_seconds": round((r.duration_ms or 0) / 1000.0, 2),
                    "encrypted_with": "dpapi" if r.embedding_encrypted.startswith("dpapi:") else "local_fallback",
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                    "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                }
                for r in refs
            ]
        finally:
            db.close()

    def get_status(self) -> Dict[str, Any]:
        return {
            "engine": self.adapter.model_version,
            "available": self.adapter.is_available(),
            "encryption": "dpapi" if is_dpapi_active() else "local_fallback",
            "enrolled_count": len(self.list_enrolled_profiles()),
            "thresholds": {
                "high": settings.SPEAKER_HIGH_THRESHOLD,
                "low": settings.SPEAKER_LOW_THRESHOLD,
                "min_margin": settings.SPEAKER_MIN_MARGIN,
                "overlap_gap": settings.SPEAKER_OVERLAP_SCORE_GAP,
            },
            "pending_confirmation": self._pending_confirmation,
            "confirmation_asked": self._confirmation_asked,
        }

    # ──────────────────────────────────────────────
    # Identificação e política híbrida (4-C)
    # ──────────────────────────────────────────────

    def identify_speaker(
        self,
        audio_bytes: bytes,
        sample_rate: int = 16000,
        overlap_detected: bool = False,
    ) -> SpeakerMatchResult:
        """
        Identifica o locutor com base nas referências cifradas locais.
        Aplica política híbrida (4-C):
          - Sobreposição (overlap_detected ou dois candidatos muito próximos acima do limiar) -> OVERLAP.
          - Score >= high e margem >= min_margin -> KNOWN.
          - Score entre [low, high) ou margem estreita -> UNCERTAIN (pergunta única).
          - Score < low ou sem cadastros -> UNKNOWN (Visitante).
        """
        if overlap_detected:
            self._pending_confirmation = None
            self._confirmation_asked = False
            return SpeakerMatchResult(
                status=SpeakerMatchStatus.OVERLAP,
                reason="Fala sobreposta detectada; atribuição de perfil suspensa imediatamente.",
            )

        self._ensure_cache()
        if not self._cache:
            return SpeakerMatchResult(
                status=SpeakerMatchStatus.UNKNOWN,
                reason="Nenhuma referência vocal cadastrada localmente.",
            )

        emb_result = self.adapter.extract_embedding(audio_bytes, sample_rate=sample_rate)
        if not emb_result.ok or not emb_result.embedding:
            return SpeakerMatchResult(
                status=SpeakerMatchStatus.UNAVAILABLE,
                reason=emb_result.error or "Motor de reconhecimento vocal indisponível.",
            )

        scored: List[Dict[str, Any]] = []
        for entry in self._cache.values():
            score = self.adapter.compare_embeddings(emb_result.embedding, entry["embedding"])
            scored.append({
                "profile_id": entry["profile_id"],
                "profile_name": entry["profile_name"],
                "score": round(float(score), 4),
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        best = scored[0]
        second_score = scored[1]["score"] if len(scored) > 1 else 0.0
        margin = round(best["score"] - second_score, 4)

        high = settings.SPEAKER_HIGH_THRESHOLD
        low = settings.SPEAKER_LOW_THRESHOLD
        min_margin = settings.SPEAKER_MIN_MARGIN
        overlap_gap = settings.SPEAKER_OVERLAP_SCORE_GAP

        # Dois perfis simultaneamente altos e muito próximos -> ambiguidade forte/sobreposição
        if len(scored) > 1 and second_score >= low and margin < overlap_gap:
            self._pending_confirmation = None
            self._confirmation_asked = False
            return SpeakerMatchResult(
                status=SpeakerMatchStatus.OVERLAP,
                score=best["score"],
                second_best_score=second_score,
                margin=margin,
                candidates=scored[:3],
                reason="Dois perfis com pontuação muito próxima; atribuição suspensa para evitar mistura.",
            )

        if best["score"] >= high and (len(scored) == 1 or margin >= min_margin):
            self._pending_confirmation = None
            self._confirmation_asked = False
            return SpeakerMatchResult(
                status=SpeakerMatchStatus.KNOWN,
                profile_id=best["profile_id"],
                profile_name=best["profile_name"],
                score=best["score"],
                second_best_score=second_score,
                margin=margin,
                candidates=scored[:3],
                reason="Correspondência vocal acima do limiar configurado.",
            )

        if best["score"] >= low:
            # Política híbrida (4-C): pergunta uma única vez; sem confirmação segue como Visitante
            if not self._confirmation_asked:
                self._confirmation_asked = True
                self._pending_confirmation = {
                    "profile_id": best["profile_id"],
                    "profile_name": best["profile_name"],
                    "score": best["score"],
                }
                return SpeakerMatchResult(
                    status=SpeakerMatchStatus.UNCERTAIN,
                    profile_id=best["profile_id"],
                    profile_name=best["profile_name"],
                    score=best["score"],
                    second_best_score=second_score,
                    margin=margin,
                    candidates=scored[:3],
                    reason=f"Confiança moderada. Confirmar uma vez: é {best['profile_name']} quem está falando?",
                )
            else:
                self._pending_confirmation = None
                return SpeakerMatchResult(
                    status=SpeakerMatchStatus.UNKNOWN,
                    score=best["score"],
                    second_best_score=second_score,
                    margin=margin,
                    candidates=scored[:3],
                    reason="Incerteza persistente após pergunta única; seguindo como Visitante.",
                )

        self._pending_confirmation = None
        self._confirmation_asked = False
        return SpeakerMatchResult(
            status=SpeakerMatchStatus.UNKNOWN,
            score=best["score"],
            second_best_score=second_score,
            margin=margin,
            candidates=scored[:3],
            reason="Voz abaixo do limiar de correspondência; seguindo como Visitante.",
        )

    def resolve_pending_confirmation(self, confirmed: bool) -> Optional[str]:
        """Resolve a pergunta única de incerteza (4-C). Retorna o nome confirmado ou None (Visitante)."""
        pending = self._pending_confirmation
        self._pending_confirmation = None
        self._confirmation_asked = False
        if confirmed and pending:
            return pending["profile_name"]
        return None

    def update_thresholds(
        self,
        high: Optional[float] = None,
        low: Optional[float] = None,
        min_margin: Optional[float] = None,
        overlap_gap: Optional[float] = None,
    ) -> Tuple[bool, str, Dict[str, float]]:
        """Permite calibrar limiares do reconhecimento vocal em tempo de teste (ID12)."""
        new_high = settings.SPEAKER_HIGH_THRESHOLD if high is None else float(high)
        new_low = settings.SPEAKER_LOW_THRESHOLD if low is None else float(low)
        new_margin = settings.SPEAKER_MIN_MARGIN if min_margin is None else float(min_margin)
        new_gap = settings.SPEAKER_OVERLAP_SCORE_GAP if overlap_gap is None else float(overlap_gap)

        if not (0.0 < new_low < new_high <= 1.0):
            return False, "Os limiares devem obedecer 0 < low < high <= 1.0.", self.get_status()["thresholds"]
        if new_margin < 0.0 or new_gap < 0.0 or new_gap > new_high:
            return False, "Margem e gap de sobreposição devem ser não negativos (e gap <= high).", self.get_status()["thresholds"]

        settings.SPEAKER_HIGH_THRESHOLD = round(new_high, 4)
        settings.SPEAKER_LOW_THRESHOLD = round(new_low, 4)
        settings.SPEAKER_MIN_MARGIN = round(new_margin, 4)
        settings.SPEAKER_OVERLAP_SCORE_GAP = round(new_gap, 4)
        return True, "Limiares calibrados com sucesso.", self.get_status()["thresholds"]


voice_identity_manager = VoiceIdentityManager()


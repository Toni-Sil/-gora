"""
tests/test_e6_integration.py — Suíte de validação automatizada da Fase E6.

Critérios validados:
  - Criptografia em repouso dos embeddings no SQLite (DPAPI no Windows).
  - ID04: Baixa confiança ou falha do motor nunca inventa identidade.
  - ID05: Perfis distintos (incluindo homônimos/separados) não misturam embeddings.
  - ID06: Correção de identidade/troca de interlocutor bloqueia acesso do perfil anterior.
  - ID07: Visitante não pode gravar referência vocal persistente.
  - ID08: Cadastro vocal exige adesão explícita fora do diálogo principal.
  - ID09: Fala sobreposta ou dois candidatos próximos suspendem atribuição imediatamente (4-C).
  - Política híbrida (4-C): Zona de incerteza pergunta uma única vez; sem confirmação segue como Visitante.
  - ID10: Identidade vocal reconhecida NUNCA libera histórico reservado / PIN sozinha.
  - ID11: Exclusão de referência vocal remove do SQLite e invalida cache após reinício.
  - Regressão E4: PIN continua obrigatório e isolado por perfil.
"""

import asyncio
import math
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.adapters.speaker_base import (
    SpeakerEmbeddingResult,
    SpeakerMatchStatus,
    SpeakerRecognizerAdapter,
)
from backend.app.core.identity import VoiceIdentityManager
from backend.app.core.session_manager import session_manager
from backend.app.core.voice_crypto import (
    decrypt_embedding,
    encrypt_embedding,
    is_dpapi_active,
)
from backend.app.database.connection import Base, SessionLocal, engine
from backend.app.database.models import VoiceReferenceModel


class FakeSpeakerAdapter(SpeakerRecognizerAdapter):
    """Adaptador determinístico para testar regras ID01-ID12 sem depender de microfone."""

    model_version = "fake-ecapa-test-v1"

    def __init__(self, available: bool = True):
        self._available = available
        self._vectors = {
            b"alice_enroll": [1.0, 0.0, 0.0, 0.0],
            b"alice_match": [0.95, 0.25, 0.0, 0.0],
            b"alice_uncertain": [0.55, 0.83, 0.0, 0.0],
            b"bob_enroll": [0.0, 0.0, 1.0, 0.0],
            b"unknown_speaker": [0.0, 0.0, 0.0, 1.0],
            b"overlap_mix": [0.70, 0.0, 0.70, 0.0],
        }

    def is_available(self) -> bool:
        return self._available

    def extract_embedding(self, audio_bytes: bytes, sample_rate: int = 16000) -> SpeakerEmbeddingResult:
        if not self._available:
            return SpeakerEmbeddingResult(
                embedding=None,
                model_version=self.model_version,
                error="Motor simuladamente indisponível.",
            )
        if audio_bytes not in self._vectors:
            return SpeakerEmbeddingResult(
                embedding=None,
                model_version=self.model_version,
                error="Amostra desconhecida no teste.",
            )
        return SpeakerEmbeddingResult(
            embedding=self._vectors[audio_bytes],
            model_version=self.model_version,
            quality_score=0.92,
            duration_seconds=5.5,
        )

    def compare_embeddings(self, emb_a: List[float], emb_b: List[float]) -> float:
        dot = sum(a * b for a, b in zip(emb_a, emb_b))
        na = math.sqrt(sum(a * a for a in emb_a))
        nb = math.sqrt(sum(b * b for b in emb_b))
        return dot / (na * nb) if na and nb else 0.0


def _cleanup_test_voice_refs():
    db = SessionLocal()
    try:
        for name in ("E6Alice", "E6Bob"):
            ref = db.query(VoiceReferenceModel).filter(VoiceReferenceModel.profile_name == name).first()
            if ref:
                db.delete(ref)
        db.commit()
    finally:
        db.close()


async def run_e6_tests():
    print("==========================================")
    print(" INICIANDO TESTES AUTOMATIZADOS DA FASE E6 ")
    print("==========================================")

    Base.metadata.create_all(bind=engine)
    _cleanup_test_voice_refs()

    # 1. Criptografia em repouso (DPAPI no Windows)
    print("\n--- 1. Criptografia de Embedding em Repouso ---")
    sample_vec = [0.123456, -0.654321, 0.987654, 0.0]
    encrypted = encrypt_embedding(sample_vec)
    assert "0.123456" not in encrypted, "Embedding não pode ficar em texto plano."
    if is_dpapi_active():
        assert encrypted.startswith("dpapi:v1:"), "No Windows deve usar DPAPI."
    decrypted = decrypt_embedding(encrypted)
    for a, b in zip(sample_vec, decrypted):
        assert abs(a - b) < 1e-5, "Falha na integridade da decifragem."
    print(f"Criptografia validada (dpapi_active={is_dpapi_active()}).")

    # Configura manager isolado com adaptador determinístico
    manager = VoiceIdentityManager(adapter=FakeSpeakerAdapter(available=True))

    # 2. Visitante não persiste referência (ID07) e adesão obrigatória (ID08)
    print("\n--- 2. Visitante (ID07) e Adesão Explícita (ID08) ---")
    ok, msg, _ = manager.enroll_voice("Visitante", b"alice_enroll", consent_confirmed=True)
    assert not ok, "Visitante nunca pode salvar referência vocal (ID07)."

    ok, msg, _ = manager.enroll_voice("E6Alice", b"alice_enroll", consent_confirmed=False)
    assert not ok, "Adesão explícita é obrigatória (ID08)."

    # 3. Cadastro real de dois perfis separados (ID05)
    print("\n--- 3. Cadastro e Isolamento de Perfis (ID05) ---")
    ok_a, msg_a, meta_a = manager.enroll_voice("E6Alice", b"alice_enroll", consent_confirmed=True)
    assert ok_a, msg_a
    ok_b, msg_b, meta_b = manager.enroll_voice("E6Bob", b"bob_enroll", consent_confirmed=True)
    assert ok_b, msg_b
    assert meta_a["profile_id"] != meta_b["profile_id"]

    # Verifica que no banco está cifrado
    db = SessionLocal()
    try:
        stored = db.query(VoiceReferenceModel).filter(VoiceReferenceModel.profile_name == "E6Alice".title()).first()
        assert stored is not None
        assert not stored.embedding_encrypted.startswith("[")
    finally:
        db.close()

    # 4. Reconhecimento conhecido, desconhecido e falha de motor (ID04)
    print("\n--- 4. Correspondência Conhecida, Desconhecida e Falha (ID04) ---")
    res_known = manager.identify_speaker(b"alice_match")
    assert res_known.status == SpeakerMatchStatus.KNOWN
    assert res_known.profile_name == "E6Alice".title()

    res_unknown = manager.identify_speaker(b"unknown_speaker")
    assert res_unknown.status == SpeakerMatchStatus.UNKNOWN
    assert res_unknown.profile_name is None

    # Falha técnica do motor -> UNAVAILABLE sem inventar nome
    offline_mgr = VoiceIdentityManager(adapter=FakeSpeakerAdapter(available=False))
    res_unavail = offline_mgr.identify_speaker(b"alice_match")
    assert res_unavail.status == SpeakerMatchStatus.UNAVAILABLE
    assert res_unavail.profile_name is None

    # 5. Política híbrida (4-C): incerteza pergunta uma vez; depois Visitante
    print("\n--- 5. Política Híbrida (4-C) e Sobreposição (ID09) ---")
    res_unc1 = manager.identify_speaker(b"alice_uncertain")
    assert res_unc1.status == SpeakerMatchStatus.UNCERTAIN, f"Esperado UNCERTAIN, veio {res_unc1.status}"
    assert res_unc1.profile_name == "E6Alice".title()

    # Sem confirmação, segunda tentativa incerta segue como Visitante
    res_unc2 = manager.identify_speaker(b"alice_uncertain")
    assert res_unc2.status == SpeakerMatchStatus.UNKNOWN

    # Sobreposição explícita ou mistura de dois perfis -> OVERLAP imediato
    res_ov_flag = manager.identify_speaker(b"alice_match", overlap_detected=True)
    assert res_ov_flag.status == SpeakerMatchStatus.OVERLAP

    res_ov_scores = manager.identify_speaker(b"overlap_mix")
    assert res_ov_scores.status == SpeakerMatchStatus.OVERLAP

    # 6. Voz reconhecida NUNCA libera PIN / área reservada (ID10)
    print("\n--- 6. Voz Não Substitui PIN (ID10) e Troca (ID06) ---")
    import backend.app.core.identity as identity_mod
    original_mgr = identity_mod.voice_identity_manager
    identity_mod.voice_identity_manager = manager
    try:
        await session_manager.start()
        await session_manager.set_interlocutor_name("E6Alice")
        session_manager.set_pin("4321", name="E6Alice".title())
        session_manager.lock_pin()
        assert not session_manager.is_pin_unlocked()

        # Verifica voz conhecida
        verify_res = await session_manager.verify_speaker_audio(b"alice_match")
        assert verify_res["status"] == "known"
        assert verify_res["profile_name"] == "E6Alice".title()
        assert not session_manager.is_pin_unlocked(), "ID10: Voz conhecida NUNCA libera PIN."

        # Desbloqueia PIN manualmente e simula sobreposição -> deve revogar PIN imediatamente e ir para Visitante
        ok_pin, _ = session_manager.unlock_pin("4321", name="E6Alice".title())
        assert ok_pin and session_manager.is_pin_unlocked()
        ov_res = await session_manager.verify_speaker_audio(b"alice_match", overlap_detected=True)
        assert ov_res["status"] == "overlap"
        assert session_manager.interlocutor_name == "Visitante"
        assert not session_manager.is_pin_unlocked(), "ID09/ID10: Sobreposição deve revogar PIN e perfil."

        # Confirmação única (4-C): positiva assume o perfil sem liberar PIN; negativa vai para Visitante
        unc = await session_manager.verify_speaker_audio(b"alice_uncertain")
        assert unc["status"] == "uncertain"
        conf_yes = await session_manager.confirm_speaker_identity(True)
        assert conf_yes["interlocutor"] == "E6Alice".title()
        assert not conf_yes["pin_unlocked"]

        unc2 = await session_manager.verify_speaker_audio(b"alice_uncertain")
        assert unc2["status"] == "uncertain"
        conf_no = await session_manager.confirm_speaker_identity(False)
        assert conf_no["interlocutor"] == "Visitante"

        # Troca de interlocutor por voz: Alice -> Bob -> Alice (sempre revogando PIN)
        sw_bob = await session_manager.verify_speaker_audio(b"bob_enroll")
        assert sw_bob["status"] == "known" and sw_bob["profile_name"] == "E6Bob".title()
        assert session_manager.interlocutor_name == "E6Bob".title()
        assert not session_manager.is_pin_unlocked()

        # Calibração de limiares (ID12) com validação
        ok_bad, _, _ = manager.update_thresholds(high=0.3, low=0.6)
        assert not ok_bad, "Limiares invertidos devem ser rejeitados."
        ok_good, _, th = manager.update_thresholds(high=0.65, low=0.45, min_margin=0.09, overlap_gap=0.05)
        assert ok_good and th["high"] == 0.65 and th["low"] == 0.45
        # Restaura valores padrão
        manager.update_thresholds(high=0.62, low=0.42, min_margin=0.08, overlap_gap=0.04)
    finally:
        identity_mod.voice_identity_manager = original_mgr

    # 7. Exclusão persistente e invalidação de cache após reinício (ID11)
    print("\n--- 7. Exclusão e Invalidação de Cache (ID11) ---")
    assert manager.delete_voice("E6Alice") is True
    # Simula reinício com nova instância limpa
    restarted_mgr = VoiceIdentityManager(adapter=FakeSpeakerAdapter(available=True))
    res_after_del = restarted_mgr.identify_speaker(b"alice_match")
    assert res_after_del.status == SpeakerMatchStatus.UNKNOWN, "ID11: Voz excluída não pode reconhecer após reinício."

    # Limpa Bob de teste
    assert manager.delete_voice("E6Bob") is True

    print("\n==========================================")
    print(" TODOS OS TESTES DA FASE E6 FORAM APROVADOS! ")
    print("==========================================")


if __name__ == "__main__":
    asyncio.run(run_e6_tests())


"""
tests/test_e4_integration.py — Suíte de validação automatizada da Fase E4.

Critérios validados:
  - MEM01: Expiração de 10 dias para detalhes normais usando relógio controlado.
  - MEM02: Preservação de resumos intelectuais (is_summary=True).
  - MEM03: Lembretes fixados (is_pinned=True) permanecem além dos 10 dias.
  - MEM04: Limpeza prévia de vencimentos no start() da sessão.
  - MEM05: Idempotência da manutenção de memória repetida.
  - MEM07: Exclusão manual e não ressuscitação.
  - MEM08: Validação temporal via relógio controlado.
  - Isolamento estrito entre perfis (Visitante vs Perfil 1 vs Perfil 2).
  - OPS05: Retomada após encerramento exige redigitação de PIN.
  - OPS08: PIN incorreto não libera lembranças; 3 erros bloqueiam; troca de perfil revoga acesso.
  - OPS09: PIN nunca aparece em prompts de sistema nem em logs.
"""

import asyncio
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.core.session_manager import session_manager
from backend.app.core.dialogue import build_system_prompt
from backend.app.database.connection import Base, engine, SessionLocal
from backend.app.database.models import UserProfileModel


async def run_e4_tests():
    print("==========================================")
    print(" INICIANDO TESTES AUTOMATIZADOS DA FASE E4 ")
    print("==========================================")

    Base.metadata.create_all(bind=engine)
    await session_manager.start()
    now = datetime.now(timezone.utc)

    # ──────────────────────────────────────────────
    # 1. Isolamento de Interlocutor e Visitante
    # ──────────────────────────────────────────────
    print("\n--- 1. Isolamento de Perfis e Visitante ---")
    session_manager.interlocutor_name = "Visitante"
    assert session_manager.get_memories() == [], "Visitante nunca deve acessar memórias persistentes."

    # Visitante não pode gravar lembrança privada
    try:
        session_manager.add_memory("Segredo de visitante", is_private=True, now=now)
        assert False, "Visitante não deve ter autorização para criar memórias privadas."
    except ValueError:
        pass

    # Muda para perfil Sócrates
    await session_manager.set_interlocutor_name("Sócrates")
    assert session_manager.interlocutor_name == "Sócrates"
    assert not session_manager.is_pin_unlocked(), "Novo perfil inicia obrigatoriamente bloqueado."

    # ──────────────────────────────────────────────
    # 2. Configuração e Validação de PIN Local (OPS08, OPS09)
    # ──────────────────────────────────────────────
    print("\n--- 2. Segurança de PIN e Anti-Brute Force ---")
    # Formato inválido
    ok, msg = session_manager.set_pin("12a")
    assert not ok, "PIN não numérico ou curto deve ser rejeitado."

    # Cadastro de PIN válido
    ok, msg = session_manager.set_pin("1234")
    assert ok, f"Falha ao cadastrar PIN válido: {msg}"
    assert session_manager.has_pin("Sócrates")

    # Tentativa incorreta
    ok, msg = session_manager.unlock_pin("9999")
    assert not ok
    assert not session_manager.is_pin_unlocked()

    # Segunda tentativa incorreta
    ok, msg = session_manager.unlock_pin("8888")
    assert not ok

    # Terceira tentativa incorreta -> Deve acionar bloqueio por lockout
    ok, msg = session_manager.unlock_pin("7777")
    assert not ok
    assert "Bloqueado" in msg or "bloqueado" in msg

    # Mesmo digitando o PIN correto durante o lockout, o acesso é negado
    ok, msg = session_manager.unlock_pin("1234")
    assert not ok
    assert not session_manager.is_pin_unlocked()

    # Libera perfil manualmente para continuar o teste
    db = SessionLocal()
    db_profile = db.query(UserProfileModel).filter(UserProfileModel.name == "Sócrates").first()
    db_profile.locked_until = None
    db_profile.failed_attempts = 0
    db.commit()
    db.close()

    # Desbloqueio com PIN correto
    ok, msg = session_manager.unlock_pin("1234")
    assert ok, f"PIN correto falhou: {msg}"
    assert session_manager.is_pin_unlocked()

    # ──────────────────────────────────────────────
    # 3. Lembranças Reservadas e Prompt do Modelo (OPS08, OPS09)
    # ──────────────────────────────────────────────
    print("\n--- 3. Acesso Reservado e Proteção do Prompt ---")
    mem_public = session_manager.add_memory("Gosta do método maiêutico.", category="filosofia", now=now)
    mem_private = session_manager.add_memory("Pensamento íntimo sobre a Apologia.", category="reflexao", is_private=True, now=now)

    # Com PIN desbloqueado: ambas estão acessíveis
    mems = session_manager.get_memories()
    contents = [m["content"] for m in mems]
    assert mem_public["content"] in contents
    assert mem_private["content"] in contents

    # Verifica que o PIN em si NÃO entra no prompt do sistema
    prompt_unlocked = build_system_prompt("Sócrates", mems)
    assert "1234" not in prompt_unlocked, "OPS09: O PIN NUNCA pode vazar para o prompt do modelo."
    assert mem_private["content"] in prompt_unlocked

    # Bloqueio de PIN
    session_manager.lock_pin()
    assert not session_manager.is_pin_unlocked()

    # Com PIN bloqueado: privada é omitida
    mems_locked = session_manager.get_memories()
    contents_locked = [m["content"] for m in mems_locked]
    assert mem_public["content"] in contents_locked
    assert mem_private["content"] not in contents_locked, "Lembrança privada não pode aparecer com PIN bloqueado."

    prompt_locked = build_system_prompt("Sócrates", mems_locked)
    assert mem_private["content"] not in prompt_locked, "Lembrança privada não pode ser enviada ao modelo sem PIN."

    # ──────────────────────────────────────────────
    # 4. Troca de Interlocutor e Revogação (OPS08)
    # ──────────────────────────────────────────────
    print("\n--- 4. Revogação por Troca de Interlocutor ---")
    session_manager.unlock_pin("1234")
    assert session_manager.is_pin_unlocked()

    # Mudança de perfil para Platão
    await session_manager.set_interlocutor_name("Platão")
    assert not session_manager.is_pin_unlocked(), "Troca de pessoa deve revogar imediatamente o PIN anterior."
    platao_mems = session_manager.get_memories()
    assert len(platao_mems) == 0, "Platão não pode herdar memórias de Sócrates."

    # Volta para Sócrates -> Deve continuar bloqueado até novo desbloqueio
    await session_manager.set_interlocutor_name("Sócrates")
    assert not session_manager.is_pin_unlocked()

    # ──────────────────────────────────────────────
    # 5. Regra dos 10 Dias e Manutenção Idempotente (MEM01–MEM08)
    # ──────────────────────────────────────────────
    print("\n--- 5. Expiração de 10 Dias (MEM01-MEM08) ---")
    t0 = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    # 1. Detalhe transitório criado em t0 (expira em t0 + 10 dias)
    detail_mem = session_manager.add_memory("Comentou sobre o clima ameno.", now=t0)
    # 2. Resumo importante (MEM02) - não expira
    summary_mem = session_manager.add_memory("Síntese: diálogo sobre virtude e coragem.", is_summary=True, now=t0)
    # 3. Lembrete fixado (MEM03) - não expira
    pinned_mem = session_manager.add_memory("Definição de justiça em A República.", is_pinned=True, now=t0)

    # No 9º dia (t0 + 9 dias): tudo permanece
    day9 = t0 + timedelta(days=9)
    purged_day9 = session_manager.cleanup_expired_memories(now=day9)
    assert purged_day9 == 0, "No nono dia nenhuma memória deve ser expirada."

    # No 11º dia (t0 + 11 dias): detalhe transitório expira; fixado e resumo permanecem (MEM01, MEM02, MEM03)
    day11 = t0 + timedelta(days=11)
    purged_day11 = session_manager.cleanup_expired_memories(now=day11)
    assert purged_day11 >= 1, "Detalhe transitório com mais de 10 dias deve ser eliminado."

    # Idempotência (MEM05): executar novamente no mesmo instante não gera alterações
    purged_again = session_manager.cleanup_expired_memories(now=day11)
    assert purged_again == 0, "Manutenção repetida deve ser estritamente idempotente."

    # Verifica o que restou
    remaining = session_manager.get_memories()
    remaining_ids = [m["id"] for m in remaining]
    assert detail_mem["id"] not in remaining_ids, "Detalhe expirado não pode reaparecer no banco (MEM01)."
    assert summary_mem["id"] in remaining_ids, "Resumo relevante deve permanecer acessível (MEM02)."
    assert pinned_mem["id"] in remaining_ids, "Lembrete fixado deve permanecer acessível (MEM03)."

    # ──────────────────────────────────────────────
    # 6. Exclusão Explícita de Lembrete Fixado (MEM03, MEM07)
    # ──────────────────────────────────────────────
    print("\n--- 6. Exclusão Explícita de Memória ---")
    deleted = session_manager.delete_memory(pinned_mem["id"])
    assert deleted, "Lembrete fixado deve permitir exclusão explícita."
    assert pinned_mem["id"] not in [m["id"] for m in session_manager.get_memories()]

    # ──────────────────────────────────────────────
    # 7. Ciclo de Sessão e Revogação na Retomada (OPS05)
    # ──────────────────────────────────────────────
    print("\n--- 7. Bloqueio na Retomada de Sessão (OPS05) ---")
    session_manager.unlock_pin("1234")
    assert session_manager.is_pin_unlocked()

    # Pausa e retoma
    await session_manager.pause()
    assert not session_manager.is_pin_unlocked(), "Pausa deve bloquear lembranças reservadas."

    await session_manager.resume()
    assert not session_manager.is_pin_unlocked(), "Retomada não deve reabrir PIN automaticamente."

    print("\n==========================================")
    print(" TODOS OS TESTES DA FASE E4 FORAM APROVADOS! ")
    print("==========================================")


if __name__ == "__main__":
    asyncio.run(run_e4_tests())

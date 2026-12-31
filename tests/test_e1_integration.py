import asyncio
import sys
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.core.state_machine import StateMachine, AgoraState
from backend.app.core.session_manager import session_manager
from backend.app.database.connection import engine, Base

async def run_tests():
    print("--- [TESTE E1] 1. Inicializando Banco SQLite e Sessão ---")
    Base.metadata.create_all(bind=engine)
    session_id = session_manager.initialize_session()
    print(f"Sessão ativa criada/recuperada: {session_id}")
    assert session_id is not None, "Falha ao criar ID de sessão."

    print("--- [TESTE E1] 2. Máquina de Estados do SDD (Seção 8) ---")
    sm = session_manager.state_machine
    assert sm.current_state == AgoraState.INICIANDO
    
    # Transição para Pronta
    ok = await sm.transition_to(AgoraState.PRONTA, reason="Teste pronto")
    assert ok and sm.current_state == AgoraState.PRONTA

    # Transição para Ouvindo
    ok = await sm.transition_to(AgoraState.OUVINDO, reason="Captura iniciada")
    assert ok and sm.current_state == AgoraState.OUVINDO

    # Transição para Processando
    ok = await sm.transition_to(AgoraState.PROCESSANDO, reason="Fim de fala detectado")
    assert ok and sm.current_state == AgoraState.PROCESSANDO

    # Transição para Falando
    ok = await sm.transition_to(AgoraState.FALANDO, reason="Emitindo resposta")
    assert ok and sm.current_state == AgoraState.FALANDO

    # Interrupção imediata (RF08)
    ok = await sm.transition_to(AgoraState.INTERROMPIDA, reason="Interrompido pelo interlocutor")
    assert ok and sm.current_state == AgoraState.INTERROMPIDA

    # Retorno a Pronta
    ok = await sm.transition_to(AgoraState.PRONTA, reason="Estabilizado")
    assert ok and sm.current_state == AgoraState.PRONTA

    # Pausa e retomada
    ok = await sm.transition_to(AgoraState.PAUSADA, reason="Pausado na bandeja")
    assert ok and sm.current_state == AgoraState.PAUSADA
    ok = await sm.transition_to(AgoraState.PRONTA, reason="Retomado da bandeja")
    assert ok and sm.current_state == AgoraState.PRONTA

    print("--- [TESTE E1] 3. Processamento de Turno e Mensagens ---")
    events = []

    async def broadcaster(event_type, data):
        events.append((event_type, data))

    session_manager.set_broadcaster(broadcaster)
    await session_manager.handle_user_message("O que é liberdade individual?", is_voice=False)
    if session_manager._current_task:
        await session_manager._current_task
    
    history = session_manager.get_history()
    print(f"Total de mensagens registradas no histórico: {len(history)}")
    assert len(history) >= 2, "Deveria conter mensagem do usuário e resposta do assistente."
    completed = [data for event, data in events if event == "turn_completed"]
    assert completed, "O turno criado pelo teste deve ser concluído."
    print(f"Resposta do turno: {completed[-1]['content']}")
    assert "[Modo Demonstração E1]" in completed[-1]['content'], "Resposta deve estar explicitamente marcada como demonstração."

    print("--- [TESTE E1] 4. Persistência de Memória no SQLite ---")
    mem = session_manager.add_memory("Premissa: Liberdade requer responsabilidade ética.", category="filosofia")
    print(f"Memória criada: {mem['id']} - {mem['content']}")
    assert mem['id'] is not None

    mems = session_manager.get_memories()
    assert len(mems) >= 1
    
    # Teste de exclusão de memória
    deleted = session_manager.delete_memory(mem['id'])
    assert deleted is True
    print("Memória excluída com sucesso.")

    print("\n==========================================")
    print(" TODOS OS TESTES DA FASE E1 FORAM APROVADOS! ")
    print("==========================================")

if __name__ == "__main__":
    asyncio.run(run_tests())

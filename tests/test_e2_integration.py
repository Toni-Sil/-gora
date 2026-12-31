import asyncio
import sys
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.core.state_machine import StateMachine, AgoraState
from backend.app.core.session_manager import session_manager
from backend.app.core.dialogue import (
    build_system_prompt,
    build_greeting,
    build_messages_for_api,
    extract_name_from_message,
)
from backend.app.core.consumption import TurnUsage, SessionConsumption, session_consumption
from backend.app.database.connection import engine, Base

async def run_e2_tests():
    print("==========================================")
    print(" INICIANDO BATERIA DE TESTES DA FASE E2   ")
    print("==========================================")

    # 1. Banco e Sessão
    print("\n--- [TESTE E2] 1. Inicializando Sessão e Saudação Contextual ---")
    Base.metadata.create_all(bind=engine)
    await session_manager.start()
    assert session_manager.active_session_id is not None, "Sessão deve ser inicializada."
    assert session_manager.state_machine.current_state == AgoraState.PRONTA, "Estado deve ser PRONTA após start."

    greeting_anon = build_greeting()
    print(f"Saudação anônima gerada: {greeting_anon}")
    assert any(h in greeting_anon for h in ["Bom dia", "Boa tarde", "Boa noite"]), "Saudação deve conter período correto."
    assert "como você se chama" in greeting_anon or "não nos conhecemos" in greeting_anon

    greeting_named = build_greeting("Sócrates")
    print(f"Saudação com nome: {greeting_named}")
    assert "Sócrates" in greeting_named

    # 2. Detecção de Apresentação Natural de Nome (SDD 14.2, ID01, RF15)
    print("\n--- [TESTE E2] 2. Apresentação Natural de Nome ---")
    detected = extract_name_from_message("Olá, meu nome é Platão e gostaria de debater ética.")
    assert detected == "Platão", f"Esperado 'Platão', obteve '{detected}'"

    detected2 = extract_name_from_message("Muito prazer, me chamo Maria Clara.")
    assert detected2 == "Maria Clara", f"Esperado 'Maria Clara', obteve '{detected2}'"

    detected_false = extract_name_from_message("Estive lendo sobre Friedrich Nietzsche ontem à noite.")
    assert detected_false is None, f"Menção a terceiros não deve ser extraída como interlocutor: {detected_false}"
    print("Detecção e distinção de terceiros validadas com sucesso.")

    # 3. Formatação de Mensagens e System Prompt para API
    print("\n--- [TESTE E2] 3. Construção do Contexto e Prompt de Sistema ---")
    sys_prompt = build_system_prompt(interlocutor_name="Platão", memories=[{"category": "ética", "content": "Valoriza o bem comum"}])
    assert "Platão" in sys_prompt
    assert "Valoriza o bem comum" in sys_prompt
    assert "Ágora" in sys_prompt

    history_dummy = [
        {"role": "user", "content": "O que é justiça?"},
        {"role": "assistant", "content": "Justiça é dar a cada um o que lhe é devido."}
    ]
    api_messages = build_messages_for_api(sys_prompt, history_dummy, "E como isso se aplica à pólis?")
    assert len(api_messages) == 4
    assert api_messages[0]["role"] == "system"
    assert api_messages[-1]["content"] == "E como isso se aplica à pólis?"
    print("Contexto para API estruturado corretamente.")

    # 4. Processamento de Turno e Streaming com Eventos
    print("\n--- [TESTE E2] 4. Processamento de Turno e Atualização de Nome ---")
    events_captured = []
    async def mock_broadcaster(event_type, data):
        events_captured.append((event_type, data))

    session_manager.set_broadcaster(mock_broadcaster)

    # Mensagem onde o usuário se apresenta
    await session_manager.handle_user_message("Olá Ágora, me chamo Aristóteles.", is_voice=False)
    if session_manager._current_task:
        await session_manager._current_task

    assert session_manager.interlocutor_name == "Aristóteles", f"Nome deveria ter sido atualizado para Aristóteles, está {session_manager.interlocutor_name}"

    event_types = [e[0] for e in events_captured]
    assert "interlocutor_update" in event_types, "Evento interlocutor_update deve ser emitido."
    assert "state_change" in event_types
    assert "response_stream" in event_types
    assert "turn_completed" in event_types
    print(f"Turno completado com sucesso. Eventos emitidos: {set(event_types)}")

    # 5. Cancelamento Imediato de Turno (RF08)
    print("\n--- [TESTE E2] 5. Cancelamento de Turno e Limpeza de Tarefas ---")
    await session_manager.handle_user_message("Explique em detalhes toda a Metafísica.", is_voice=False)
    # Interrompe imediatamente durante o processamento/geração
    await session_manager.interrupt()
    assert session_manager.state_machine.current_state == AgoraState.PRONTA, "Estado deve retornar a PRONTA após interrupção."
    print("Interrupção imediata validada com sucesso.")

    # 6. Rastreamento de Consumo de Tokens (OPS10)
    print("\n--- [TESTE E2] 6. Rastreamento e Cálculo de Consumo ---")
    test_usage = TurnUsage(
        turn_id="turn-test-1",
        model="gpt-4o-mini",
        prompt_tokens=150,
        completion_tokens=50
    )
    assert test_usage.total_tokens == 200
    assert test_usage.estimated_cost_usd > 0
    session_consumption.record_turn(test_usage)

    consumption_dict = session_manager.get_consumption()
    assert consumption_dict["total_tokens"] >= 200
    assert consumption_dict["total_turns"] >= 1
    print(f"Consumo acumulado registrado: {consumption_dict}")

    print("\n==========================================")
    print(" TODOS OS TESTES DA FASE E2 FORAM APROVADOS! ")
    print("==========================================")

if __name__ == "__main__":
    asyncio.run(run_e2_tests())

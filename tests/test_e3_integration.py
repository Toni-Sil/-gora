import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.core.session_manager import session_manager
from backend.app.core.config import settings
from backend.app.core.state_machine import AgoraState
from backend.app.database.connection import Base, engine


class LateAdapter:
    async def generate_response(self, **_kwargs):
        yield "inicio "
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            # Simula fornecedor que ainda entrega conteúdo após o cancelamento.
            yield "evento-atrasado"


async def run_e3_tests():
    print("==========================================")
    print(" TESTES AUTOMATIZADOS DO PRIMEIRO RECORTE E3 ")
    print("==========================================")

    Base.metadata.create_all(bind=engine)
    events = []

    async def broadcaster(event_type, data):
        events.append((event_type, data))

    session_manager.set_broadcaster(broadcaster)
    await session_manager.start()

    print("\n--- 1. Captura contínua e cinco turnos de voz ---")
    await session_manager.capture_started()
    assert session_manager.state_machine.current_state == AgoraState.OUVINDO

    for number in range(1, 6):
        await session_manager.handle_user_message(
            f"Turno automático de voz número {number}.", is_voice=True
        )
        task = session_manager._current_task
        assert task is not None
        await task
        assert session_manager.state_machine.current_state == AgoraState.FALANDO
        await session_manager.playback_ended(capture_active=True)
        assert session_manager.state_machine.current_state == AgoraState.OUVINDO

    completed = [data for event, data in events if event == "turn_completed"]
    voice_messages = [data for event, data in events if event == "message_received" and data["is_voice"]]
    assert len(completed) == 5
    assert len(voice_messages) == 5

    print("\n--- 2. Pausa encerra o estado de captura e retomada é explícita ---")
    await session_manager.pause()
    assert session_manager.state_machine.current_state == AgoraState.PAUSADA
    await session_manager.resume()
    assert session_manager.state_machine.current_state == AgoraState.PRONTA
    await session_manager.capture_started()
    assert session_manager.state_machine.current_state == AgoraState.OUVINDO

    print("\n--- 3. Evento tardio de turno cancelado é descartado ---")
    original_adapter = session_manager.model_adapter
    session_manager.model_adapter = LateAdapter()
    try:
        events.clear()
        await session_manager.handle_user_message("Interrompa esta resposta.", is_voice=True)
        await asyncio.sleep(0.05)
        await session_manager.interrupt()
        assert session_manager.state_machine.current_state == AgoraState.PRONTA
        assert not any(
            event == "turn_completed" or data.get("chunk") == "evento-atrasado"
            for event, data in events
        )
    finally:
        session_manager.model_adapter = original_adapter

    print("\n--- 4. Presença, espera e encerramento com relógio controlado ---")
    events.clear()
    session_manager.record_user_activity(now=100)
    await session_manager.check_presence(now=100 + settings.MAX_INACTIVITY_SECONDS - 1)
    assert not any(event == "presence_check" for event, _data in events)

    await session_manager.check_presence(now=100 + settings.MAX_INACTIVITY_SECONDS)
    await session_manager.check_presence(now=100 + settings.MAX_INACTIVITY_SECONDS + 10)
    checks = [data for event, data in events if event == "presence_check"]
    assert len(checks) == 1, "A checagem de presença deve ocorrer uma única vez."

    await session_manager.presence_prompt_started()
    assert session_manager.state_machine.current_state == AgoraState.FALANDO
    await session_manager.check_presence(now=1000)
    assert session_manager._session_active, "Fala da Ágora não conta como inatividade."

    response_start = 100 + settings.MAX_INACTIVITY_SECONDS + 15
    await session_manager.presence_prompt_ended(now=response_start)
    await session_manager.check_presence(now=response_start + settings.PRESENCE_RESPONSE_SECONDS - 1)
    assert session_manager._session_active
    old_session_id = session_manager.active_session_id
    await session_manager.check_presence(now=response_start + settings.PRESENCE_RESPONSE_SECONDS)
    assert not session_manager._session_active
    assert session_manager.state_machine.current_state == AgoraState.PAUSADA

    await session_manager.resume()
    assert session_manager._session_active
    assert session_manager.active_session_id != old_session_id
    assert session_manager.state_machine.current_state == AgoraState.PRONTA

    events.clear()
    session_manager.record_user_activity("Aguarde, estou pensando.", now=500)
    await session_manager.check_presence(now=500 + settings.MAX_INACTIVITY_SECONDS + 1)
    assert not any(event == "presence_check" for event, _data in events)

    print("\nTestes automatizados do recorte E3 aprovados.")
    print("Pendente: revalidar presença, latência e sessão prolongada no Windows.")


if __name__ == "__main__":
    asyncio.run(run_e3_tests())

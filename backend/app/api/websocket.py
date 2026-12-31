import json
import logging
from typing import Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.app.core.session_manager import session_manager
from backend.app.core.dialogue import build_greeting

logger = logging.getLogger("agora.websocket")
ws_router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"Cliente conectado. Total de conexões ativas: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        logger.info(f"Cliente desconectado. Total de conexões ativas: {len(self.active_connections)}")

    async def broadcast(self, event_type: str, data: dict):
        message = json.dumps({"event": event_type, "data": data})
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Erro ao transmitir evento WebSocket: {e}")
                self.disconnect(connection)

manager = ConnectionManager()

# Conecta o broadcaster ao session_manager
session_manager.set_broadcaster(manager.broadcast)

@ws_router.websocket("/ws/session")
async def websocket_session_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Envia estado inicial ao conectar
        await websocket.send_text(json.dumps({
            "event": "state_change",
            "data": {
                "state": session_manager.state_machine.current_state.value,
                "session_id": session_manager.active_session_id,
                "interlocutor": session_manager.interlocutor_name,
                "provider": session_manager.model_adapter.__class__.__name__.replace("ModelAdapter", "").lower(),
                "pin_unlocked": session_manager.is_pin_unlocked(),
            }
        }))

        # Envia saudação contextual ao conectar para evitar tela parada em "Iniciando..."
        greeting_name = (
            session_manager.interlocutor_name
            if session_manager.interlocutor_name and session_manager.interlocutor_name != "Visitante"
            else None
        )
        await websocket.send_text(json.dumps({
            "event": "greeting",
            "data": {"text": build_greeting(greeting_name)},
        }))

        while True:
            raw_data = await websocket.receive_text()
            try:
                payload = json.loads(raw_data)
                action = payload.get("action")
                data = payload.get("data", {})

                if action == "message":
                    text = data.get("text", "")
                    is_voice = data.get("is_voice", False)
                    await session_manager.handle_user_message(text, is_voice)

                elif action == "pause":
                    await session_manager.pause()

                elif action == "resume":
                    await session_manager.resume()

                elif action == "interrupt":
                    await session_manager.interrupt()

                elif action == "capture_started":
                    await session_manager.capture_started()

                elif action == "capture_stopped":
                    await session_manager.capture_stopped()

                elif action == "playback_ended":
                    await session_manager.playback_ended(bool(data.get("capture_active", False)))

                elif action == "presence_prompt_started":
                    await session_manager.presence_prompt_started()

                elif action == "presence_prompt_ended":
                    await session_manager.presence_prompt_ended()

                elif action == "set_name":
                    name = data.get("name", "").strip()
                    if name:
                        await session_manager.set_interlocutor_name(name)

            except json.JSONDecodeError:
                logger.warning(f"Payload JSON inválido recebido via WebSocket: {raw_data}")
            except Exception as e:
                logger.error(f"Erro ao processar mensagem WebSocket: {e}")

    except WebSocketDisconnect:
        manager.disconnect(websocket)

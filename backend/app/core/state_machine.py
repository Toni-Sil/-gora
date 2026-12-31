import asyncio
from enum import Enum
from typing import Callable, List, Optional
import logging

logger = logging.getLogger("agora.state_machine")

class AgoraState(str, Enum):
    INICIANDO = "Iniciando"
    PRONTA = "Pronta"
    OUVINDO = "Ouvindo"
    PROCESSANDO = "Processando"
    FALANDO = "Falando"
    INTERROMPIDA = "Interrompida"
    PAUSADA = "Pausada"
    FALHA = "Falha"

# Matriz de transições permitidas segundo a Seção 8 do SDD
ALLOWED_TRANSITIONS = {
    AgoraState.INICIANDO: [AgoraState.PRONTA, AgoraState.FALHA],
    AgoraState.PRONTA: [AgoraState.OUVINDO, AgoraState.PROCESSANDO, AgoraState.PAUSADA, AgoraState.FALHA],
    AgoraState.OUVINDO: [AgoraState.PROCESSANDO, AgoraState.PAUSADA, AgoraState.INTERROMPIDA, AgoraState.PRONTA, AgoraState.FALHA],
    AgoraState.PROCESSANDO: [AgoraState.FALANDO, AgoraState.INTERROMPIDA, AgoraState.PAUSADA, AgoraState.FALHA],
    AgoraState.FALANDO: [AgoraState.OUVINDO, AgoraState.PRONTA, AgoraState.INTERROMPIDA, AgoraState.PAUSADA, AgoraState.FALHA],
    AgoraState.INTERROMPIDA: [AgoraState.OUVINDO, AgoraState.PRONTA, AgoraState.PAUSADA, AgoraState.FALHA],
    AgoraState.PAUSADA: [AgoraState.PRONTA, AgoraState.OUVINDO, AgoraState.FALHA],
    AgoraState.FALHA: [AgoraState.PRONTA, AgoraState.INICIANDO],
}

class StateMachine:
    def __init__(self, initial_state: AgoraState = AgoraState.INICIANDO):
        self._current_state: AgoraState = initial_state
        self._listeners: List[Callable[[AgoraState, AgoraState, Optional[str]], None]] = []
        self._lock = asyncio.Lock()
        self._last_error: Optional[str] = None

    @property
    def current_state(self) -> AgoraState:
        return self._current_state

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    def add_listener(self, callback: Callable[[AgoraState, AgoraState, Optional[str]], None]):
        self._listeners.append(callback)

    async def transition_to(self, new_state: AgoraState, reason: Optional[str] = None) -> bool:
        async with self._lock:
            allowed = ALLOWED_TRANSITIONS.get(self._current_state, [])
            if new_state not in allowed:
                logger.warning(
                    f"Transição inválida rejeitada: de {self._current_state.value} para {new_state.value}. Razão: {reason}"
                )
                return False

            old_state = self._current_state
            self._current_state = new_state
            if new_state == AgoraState.FALHA:
                self._last_error = reason
            elif new_state == AgoraState.PRONTA:
                self._last_error = None

            logger.info(f"Estado alterado: {old_state.value} -> {new_state.value} ({reason or 'normal'})")

            # Notificar listeners (como o WebSocket broadcaster)
            for listener in self._listeners:
                try:
                    if asyncio.iscoroutinefunction(listener):
                        await listener(old_state, new_state, reason)
                    else:
                        listener(old_state, new_state, reason)
                except Exception as ex:
                    logger.error(f"Erro em callback de listener de estado: {ex}")

            return True

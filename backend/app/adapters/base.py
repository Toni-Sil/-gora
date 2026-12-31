from abc import ABC, abstractmethod
from typing import AsyncGenerator, Dict, Any, Optional

class BaseModelAdapter(ABC):
    @abstractmethod
    async def generate_response(
        self,
        prompt: str,
        history: list,
        interlocutor_name: str = "Visitante",
        system_prompt: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """Gera resposta em stream de tokens com suporte a cancelamento."""
        pass

class BaseAudioAdapter(ABC):
    @abstractmethod
    async def synthesize_speech(self, text: str) -> bytes:
        """Sintetiza texto em áudio PCM/WAV."""
        pass

    @abstractmethod
    async def start_listening(self) -> AsyncGenerator[Dict[str, Any], None]:
        """Captura áudio e emite transcrições parciais e finais."""
        pass

    @abstractmethod
    async def stop_listening(self) -> None:
        """Pausa ou cancela a captura de áudio imediatamente."""
        pass

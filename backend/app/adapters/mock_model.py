import asyncio
from typing import AsyncGenerator, Optional
from backend.app.adapters.base import BaseModelAdapter

class MockModelAdapter(BaseModelAdapter):
    """
    Adaptador demonstrativo para a Fase E1.
    Nunca finge ser IA real: cada emissão é explicitamente identificada como demonstração arquitetural.
    """

    DEMO_RESPONSES = [
        "[Modo Demonstração E1]: A arquitetura modular do Ágora está pronta e respondendo por turnos.",
        "[Modo Demonstração E1]: A máquina de estados está sincronizada e a escuta pode ser pausada a qualquer momento.",
        "[Modo Demonstração E1]: O histórico da sessão e memórias estão sendo persistidos localmente em SQLite.",
        "[Modo Demonstração E1]: Reconheço sua mensagem de texto. Na fase E2, conectaremos o modelo de linguagem real."
    ]

    def __init__(self):
        self._counter = 0

    async def generate_response(
        self,
        prompt: str,
        history: list,
        interlocutor_name: str = "Visitante",
        system_prompt: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        # Resposta demonstrativa dividida em pedaços (streaming simulado)
        text = self.DEMO_RESPONSES[self._counter % len(self.DEMO_RESPONSES)]
        self._counter += 1

        words = text.split(" ")
        for word in words:
            await asyncio.sleep(0.08)  # Simula latência de streaming
            yield word + " "

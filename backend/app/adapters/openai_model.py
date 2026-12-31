"""
adapters/openai_model.py — Adaptador OpenAI com streaming real para E2.

Características:
  - Streaming via openai.AsyncOpenAI com async for chunk.
  - Suporte a cancelamento via asyncio.CancelledError (RF08).
  - Tratamento estruturado de: AuthenticationError, RateLimitError,
    APIConnectionError, APIStatusError e timeout.
  - Medição de tokens via usage do chunk final (stream_options).
  - Nunca expõe a chave em logs ou exceções propagadas.
"""

import asyncio
import logging
from typing import AsyncGenerator, Optional, Tuple

from backend.app.adapters.base import BaseModelAdapter
from backend.app.core.config import settings

logger = logging.getLogger("agora.openai_adapter")

# Importação lazy — falha graciosamente se openai não estiver instalado
try:
    from openai import AsyncOpenAI, AuthenticationError, RateLimitError, APIConnectionError, APIStatusError
    _OPENAI_AVAILABLE = True
except ImportError:
    _OPENAI_AVAILABLE = False
    logger.warning("Biblioteca 'openai' não instalada. Instale com: pip install openai")


class OpenAIModelAdapter(BaseModelAdapter):
    """
    Adaptador OpenAI para diálogo real por turnos.
    Usado a partir de E2; substitui o MockModelAdapter.
    """

    def __init__(self):
        if not _OPENAI_AVAILABLE:
            raise RuntimeError(
                "openai não está instalado. Execute: pip install openai>=1.0.0"
            )
        if not settings.OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY não configurada. Copie .env.example para .env e preencha."
            )
        self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self._model = settings.OPENAI_MODEL
        logger.info(f"OpenAIModelAdapter inicializado com modelo: {self._model}")

    async def generate_response(
        self,
        prompt: str,
        history: list,
        interlocutor_name: str = "Visitante",
        system_prompt: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """
        Gera resposta em streaming.
        Yieds chunks de texto conforme chegam da API.
        Lança asyncio.CancelledError se o task for cancelado (RF08).
        """
        messages = history  # Espera já formatados pelo session_manager

        try:
            stream = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                stream=True,
                stream_options={"include_usage": True},
                temperature=0.8,
                max_tokens=800,
            )

            prompt_tokens = 0
            completion_tokens = 0

            async for chunk in stream:
                # Cancela se o task pai foi cancelado
                if asyncio.current_task() and asyncio.current_task().cancelled():
                    await stream.close()
                    raise asyncio.CancelledError()

                # Chunk de uso (último chunk da stream)
                if chunk.usage:
                    prompt_tokens = chunk.usage.prompt_tokens
                    completion_tokens = chunk.usage.completion_tokens

                delta = chunk.choices[0].delta if chunk.choices else None
                if delta and delta.content:
                    yield delta.content

            # Retorna metadados de uso como último yield especial (prefixo __USAGE__)
            yield f"__USAGE__ {prompt_tokens} {completion_tokens}"

        except asyncio.CancelledError:
            logger.info("Streaming OpenAI cancelado por interrupção do usuário.")
            raise

        except AuthenticationError:
            logger.error("Chave OpenAI inválida ou expirada.")
            yield "Desculpe, há um problema com a autenticação do serviço. Verifique as configurações."

        except RateLimitError:
            logger.warning("Cota OpenAI atingida.")
            yield "O limite de uso do serviço foi atingido momentaneamente. Tente novamente em instantes."

        except APIConnectionError as e:
            logger.error(f"Falha de conexão com OpenAI: {e}")
            yield "Não consegui alcançar o serviço de diálogo. Verifique sua conexão com a internet."

        except APIStatusError as e:
            logger.error(f"Erro de status OpenAI ({e.status_code}): {e.message}")
            yield f"O serviço retornou um erro temporário (código {e.status_code}). Tente novamente."

        except Exception as e:
            logger.exception(f"Erro inesperado no adaptador OpenAI: {e}")
            yield "Ocorreu um erro inesperado ao processar sua mensagem."

"""
core/session_manager.py — Coordenador de sessão da Ágora (E4).

Responsabilidades:
  - Ciclo de vida de sessão, turnos e máquina de estados determinística (SDD Seção 8).
  - Isolamento estrito por perfil e visitante (SDD Seção 14, ID01-ID12).
  - PIN local seguro para lembranças reservadas com bloqueio anti-brute force (SDD Seção 18, OPS08, OPS09).
  - Manutenção seletiva e idempotente de 10 dias para memórias passageiras (SDD Seção 15, MEM01-MEM08).
  - Descarte de eventos tardios em cancelamentos e interrupções imediatas (RF08).
  - Medição de consumo de tokens por turno (OPS10).
"""

import asyncio
import logging
import re
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Tuple

from sqlalchemy.orm import Session
from backend.app.database.connection import SessionLocal
from backend.app.database.models import (
    SessionModel,
    TurnModel,
    MessageModel,
    MemoryModel,
    UserProfileModel,
)
from backend.app.core.state_machine import StateMachine, AgoraState
from backend.app.core.config import settings
from backend.app.core.dialogue import (
    build_system_prompt,
    build_greeting,
    build_messages_for_api,
    extract_name_from_message,
)
from backend.app.core.consumption import session_consumption, TurnUsage
from backend.app.core.security import (
    validate_pin_format,
    hash_pin,
    verify_pin,
    MAX_PIN_ATTEMPTS,
    LOCKOUT_MINUTES,
)
from backend.app.adapters.search import search_adapter, should_trigger_search
from backend.app.core.library import library_manager

logger = logging.getLogger("agora.session_manager")


def as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def as_naive(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _load_model_adapter():
    """Seleciona o adaptador de modelo com base em MODEL_PROVIDER."""
    provider = settings.MODEL_PROVIDER.lower()
    if provider == "openai":
        try:
            from backend.app.adapters.openai_model import OpenAIModelAdapter
            adapter = OpenAIModelAdapter()
            logger.info("Usando adaptador OpenAI (modo real).")
            return adapter
        except Exception as e:
            logger.error(f"Falha ao inicializar adaptador OpenAI: {e}. Caindo para mock.")
    from backend.app.adapters.mock_model import MockModelAdapter
    logger.warning("Usando MockModelAdapter. Configure MODEL_PROVIDER=openai no .env.")
    return MockModelAdapter()


class SessionManager:
    def __init__(self):
        self.state_machine = StateMachine(AgoraState.INICIANDO)
        self.model_adapter = _load_model_adapter()
        self.active_session_id: Optional[str] = None
        self.interlocutor_name: str = "Visitante"
        self._current_task: Optional[asyncio.Task] = None
        self._active_turn_id: Optional[str] = None
        self._turn_epoch: int = 0
        self._websocket_broadcast_func = None
        self._greeting_sent: bool = False
        self._session_active: bool = True
        self._last_user_activity: float = time.monotonic()
        self._presence_check_sent: bool = False
        self._presence_response_started: Optional[float] = None
        self._defer_presence_until: float = 0
        self._presence_task: Optional[asyncio.Task] = None
        self._pin_unlocked: bool = False  # Estado efêmero de desbloqueio da sessão ativa
        self._turn_sources: Dict[str, List[Dict[str, Any]]] = {}
        self._turn_book_excerpts: Dict[str, List[Dict[str, Any]]] = {}

    def set_broadcaster(self, broadcast_func):
        self._websocket_broadcast_func = broadcast_func

    async def broadcast_event(self, event_type: str, data: Dict[str, Any]):
        if self._websocket_broadcast_func:
            await self._websocket_broadcast_func(event_type, data)

    async def _broadcast_turn_event(
        self, event_type: str, data: Dict[str, Any], turn_id: str, epoch: int
    ) -> bool:
        """Emite somente eventos que ainda pertencem ao turno ativo."""
        if epoch != self._turn_epoch or turn_id != self._active_turn_id:
            logger.info("Evento obsoleto descartado: %s do turno %s", event_type, turn_id)
            return False
        await self.broadcast_event(event_type, data)
        return True

    # ──────────────────────────────────────────────
    # Inicialização e Manutenção de Sessão
    # ──────────────────────────────────────────────

    def initialize_session(self, force_new: bool = False) -> str:
        """Cria ou recupera a sessão ativa no SQLite."""
        db: Session = SessionLocal()
        try:
            session_record = None
            if not force_new:
                session_record = (
                    db.query(SessionModel)
                    .filter(SessionModel.ended_at == None)
                    .order_by(SessionModel.started_at.desc())
                    .first()
                )
            if not session_record:
                session_record = SessionModel(
                    interlocutor_name=self.interlocutor_name,
                    status=AgoraState.PRONTA.value,
                    is_demo=settings.DEMO_MODE,
                )
                db.add(session_record)
                db.commit()
                db.refresh(session_record)

            self.active_session_id = session_record.id
            self.interlocutor_name = session_record.interlocutor_name
            self._session_active = True
            self._pin_unlocked = False  # Retomada/início sempre inicia bloqueado (OPS05, OPS08)
            self._reset_presence()
            return self.active_session_id
        finally:
            db.close()

    async def start(self):
        """Inicia recursos, executa limpeza idempotente de 10 dias e emite saudação contextual."""
        self.cleanup_expired_memories()  # MEM04: processa vencimentos antes de atender
        self.initialize_session()
        await self.state_machine.transition_to(AgoraState.PRONTA, reason="Inicialização concluída")
        await self.broadcast_event(
            "state_change",
            {
                "state": self.state_machine.current_state.value,
                "session_id": self.active_session_id,
                "interlocutor": self.interlocutor_name,
                "provider": settings.MODEL_PROVIDER,
                "pin_unlocked": self.is_pin_unlocked(),
            },
        )

        if not self._greeting_sent:
            greeting = build_greeting(
                self.interlocutor_name if self.interlocutor_name != "Visitante" else None
            )
            await self.broadcast_event("greeting", {"text": greeting})
            self._greeting_sent = True

        if not self._presence_task or self._presence_task.done():
            self._presence_task = asyncio.create_task(self._presence_loop())

    # ──────────────────────────────────────────────
    # Controles de Sessão e Presença
    # ──────────────────────────────────────────────

    async def pause(self):
        self.lock_pin()  # Bloqueia lembranças reservadas ao pausar (OPS08)
        if self.state_machine.current_state in [
            AgoraState.OUVINDO, AgoraState.PRONTA,
            AgoraState.FALANDO, AgoraState.PROCESSANDO,
        ]:
            await self.interrupt()
            await self.state_machine.transition_to(AgoraState.PAUSADA, reason="Pausado pelo usuário")
            await self.broadcast_event("state_change", {"state": AgoraState.PAUSADA.value})

    async def resume(self):
        if self.state_machine.current_state == AgoraState.PAUSADA:
            if not self._session_active:
                self.interlocutor_name = "Visitante"
                self._greeting_sent = False
                self.initialize_session(force_new=True)
            self.lock_pin()  # Retomada exige reautenticação (OPS05)
            await self.state_machine.transition_to(AgoraState.PRONTA, reason="Retomado pelo usuário")
            await self.broadcast_event(
                "state_change",
                {
                    "state": AgoraState.PRONTA.value,
                    "session_id": self.active_session_id,
                    "interlocutor": self.interlocutor_name,
                    "pin_unlocked": False,
                },
            )

    async def capture_started(self):
        if self.state_machine.current_state in [AgoraState.PRONTA, AgoraState.INTERROMPIDA]:
            if await self.state_machine.transition_to(AgoraState.OUVINDO, reason="Microfone ativo"):
                await self.broadcast_event("state_change", {"state": AgoraState.OUVINDO.value})

    async def capture_stopped(self):
        if self.state_machine.current_state == AgoraState.OUVINDO:
            if await self.state_machine.transition_to(AgoraState.PRONTA, reason="Microfone inativo"):
                await self.broadcast_event("state_change", {"state": AgoraState.PRONTA.value})

    async def playback_ended(self, capture_active: bool = False):
        if self.state_machine.current_state == AgoraState.FALANDO:
            next_state = AgoraState.OUVINDO if capture_active else AgoraState.PRONTA
            if await self.state_machine.transition_to(next_state, reason="Reprodução concluída"):
                await self.broadcast_event("state_change", {"state": next_state.value})

    def _reset_presence(self, now: Optional[float] = None):
        self._last_user_activity = time.monotonic() if now is None else now
        self._presence_check_sent = False
        self._presence_response_started = None

    def record_user_activity(self, text: str = "", now: Optional[float] = None):
        current = time.monotonic() if now is None else now
        self._reset_presence(current)
        normalized = text.casefold()
        wait_phrases = ("aguarde", "estou pensando", "um momento", "só um minuto", "so um minuto")
        if any(phrase in normalized for phrase in wait_phrases):
            self._defer_presence_until = current + settings.WAIT_REQUEST_DEFER_SECONDS

    async def presence_prompt_started(self):
        if self.state_machine.current_state in [AgoraState.PRONTA, AgoraState.OUVINDO]:
            await self.state_machine.transition_to(AgoraState.PROCESSANDO, reason="Checagem de presença")
            await self.state_machine.transition_to(AgoraState.FALANDO, reason="Perguntando pela presença")
            await self.broadcast_event("state_change", {"state": AgoraState.FALANDO.value})

    async def presence_prompt_ended(self, now: Optional[float] = None):
        if not self._presence_check_sent:
            return
        self._presence_response_started = time.monotonic() if now is None else now
        if self.state_machine.current_state == AgoraState.FALANDO:
            await self.state_machine.transition_to(AgoraState.OUVINDO, reason="Aguardando resposta de presença")
            await self.broadcast_event("state_change", {"state": AgoraState.OUVINDO.value})

    async def check_presence(self, now: Optional[float] = None):
        current = time.monotonic() if now is None else now
        if not self._session_active or self.state_machine.current_state not in [AgoraState.PRONTA, AgoraState.OUVINDO]:
            return
        if current < self._defer_presence_until:
            return

        if not self._presence_check_sent:
            if current - self._last_user_activity >= settings.MAX_INACTIVITY_SECONDS:
                self._presence_check_sent = True
                await self.broadcast_event("presence_check", {"text": "Você ainda está por aí?"})
            return

        if (
            self._presence_response_started is not None
            and current - self._presence_response_started >= settings.PRESENCE_RESPONSE_SECONDS
        ):
            await self.end_session(reason="Sem resposta à checagem de presença")

    async def _presence_loop(self):
        try:
            while True:
                await asyncio.sleep(1)
                await self.check_presence()
        except asyncio.CancelledError:
            pass

    async def end_session(self, reason: str = "Encerrada pelo usuário"):
        if not self._session_active:
            return
        self._session_active = False
        self.lock_pin()  # Bloqueio estrito no encerramento (OPS05, OPS08)

        if self._current_task and not self._current_task.done():
            await self.interrupt()

        db: Session = SessionLocal()
        try:
            record = db.query(SessionModel).filter(SessionModel.id == self.active_session_id).first()
            if record and record.ended_at is None:
                record.ended_at = datetime.now(timezone.utc)
                record.status = "Encerrada"
                db.commit()
        finally:
            db.close()

        if self.state_machine.current_state != AgoraState.PAUSADA:
            if self.state_machine.current_state in [
                AgoraState.PRONTA, AgoraState.OUVINDO, AgoraState.FALANDO, AgoraState.PROCESSANDO
            ]:
                await self.state_machine.transition_to(AgoraState.PAUSADA, reason=reason)
        await self.broadcast_event(
            "session_ended",
            {"reason": reason, "farewell": "Até logo. Encerrando esta conversa por enquanto."},
        )
        await self.broadcast_event("state_change", {"state": AgoraState.PAUSADA.value})

    async def interrupt(self):
        """Cancela geração ou fala ativa imediatamente (RF08)."""
        self._turn_epoch += 1
        self._active_turn_id = None
        if self._current_task and not self._current_task.done():
            self._current_task.cancel()
            try:
                await self._current_task
            except (asyncio.CancelledError, Exception):
                pass
            self._current_task = None

        if self.state_machine.current_state in [
            AgoraState.PROCESSANDO, AgoraState.FALANDO, AgoraState.OUVINDO,
        ]:
            await self.state_machine.transition_to(AgoraState.INTERROMPIDA, reason="Interrupção solicitada")
            await self.broadcast_event("state_change", {"state": AgoraState.INTERROMPIDA.value})
            await asyncio.sleep(0.2)
            await self.state_machine.transition_to(AgoraState.PRONTA, reason="Pronto após interrupção")
            await self.broadcast_event("state_change", {"state": AgoraState.PRONTA.value})

    # ──────────────────────────────────────────────
    # Processamento de Turno
    # ──────────────────────────────────────────────

    async def handle_user_message(self, text: str, is_voice: bool = False):
        if not text.strip():
            return

        self.record_user_activity(text)

        if self.state_machine.current_state == AgoraState.PAUSADA:
            return

        if (
            self.state_machine.current_state == AgoraState.FALANDO
            or (self._current_task and not self._current_task.done())
        ):
            await self.interrupt()

        detected_name = extract_name_from_message(text)
        if detected_name:
            await self._update_interlocutor_name(detected_name)

        db: Session = SessionLocal()
        try:
            await self.state_machine.transition_to(AgoraState.PROCESSANDO, reason="Mensagem recebida")
            await self.broadcast_event("state_change", {"state": AgoraState.PROCESSANDO.value})

            turn_count = db.query(TurnModel).filter(TurnModel.session_id == self.active_session_id).count()
            turn = TurnModel(
                session_id=self.active_session_id,
                turn_number=turn_count + 1,
            )
            db.add(turn)
            db.commit()
            db.refresh(turn)

            user_msg = MessageModel(
                turn_id=turn.id,
                role="user",
                content=text,
                is_voice=is_voice,
                is_partial=False,
            )
            db.add(user_msg)
            db.commit()

            await self.broadcast_event(
                "message_received",
                {
                    "id": user_msg.id,
                    "turn_id": turn.id,
                    "role": "user",
                    "content": text,
                    "is_voice": is_voice,
                },
            )

            history = self.get_history_for_context()
            # Contexto do modelo só recebe memórias privadas se PIN estiver desbloqueado na sessão (OPS08)
            memories = self.get_memories(include_private=self.is_pin_unlocked())

            # Consulta seletiva no acervo documental e na web (E5 / WEB01, LIB01)
            book_excerpts = library_manager.search_excerpts(text, interlocutor_name=self.interlocutor_name)
            sources = []

            if should_trigger_search(text):
                await self.broadcast_event("knowledge_search_started", {"type": "web", "turn_id": turn.id})
                url_match = re.search(r"https?://[^\s]+", text)
                if url_match and ("youtube.com" in url_match.group(0) or "youtu.be" in url_match.group(0)):
                    video_res = await search_adapter.resolve_video(url_match.group(0))
                    if video_res:
                        sources.append(video_res.to_dict())
                else:
                    found_sources = await search_adapter.search(text)
                    sources.extend([s.to_dict() for s in found_sources])
                await self.broadcast_event("knowledge_search_ended", {"type": "web", "turn_id": turn.id, "count": len(sources)})
            elif book_excerpts:
                await self.broadcast_event("knowledge_search_started", {"type": "acervo", "turn_id": turn.id, "count": len(book_excerpts)})

            self._turn_sources[turn.id] = sources
            self._turn_book_excerpts[turn.id] = book_excerpts

            self._turn_epoch += 1
            epoch = self._turn_epoch
            self._active_turn_id = turn.id
            self._current_task = asyncio.create_task(
                self._generate_and_stream_response(turn.id, text, history, memories, sources, book_excerpts, epoch)
            )
        finally:
            db.close()

    async def _generate_and_stream_response(
        self,
        turn_id: str,
        prompt: str,
        history: list,
        memories: list,
        sources: list,
        book_excerpts: list,
        epoch: int,
    ):
        full_response = ""
        prompt_tokens = 0
        completion_tokens = 0
        db: Session = SessionLocal()

        try:
            system_prompt = build_system_prompt(
                self.interlocutor_name,
                memories=memories,
                sources=sources,
                book_excerpts=book_excerpts,
            )
            api_messages = build_messages_for_api(system_prompt, history, prompt)

            async for chunk in self.model_adapter.generate_response(
                prompt=prompt,
                history=api_messages,
                interlocutor_name=self.interlocutor_name,
                system_prompt=system_prompt,
            ):
                if chunk.startswith("__USAGE__ "):
                    parts = chunk.split()
                    if len(parts) == 3:
                        prompt_tokens = int(parts[1])
                        completion_tokens = int(parts[2])
                    continue

                if epoch != self._turn_epoch or turn_id != self._active_turn_id:
                    return

                full_response += chunk
                await self._broadcast_turn_event(
                    "response_stream",
                    {"turn_id": turn_id, "chunk": chunk, "accumulated": full_response},
                    turn_id,
                    epoch,
                )

            if epoch != self._turn_epoch or turn_id != self._active_turn_id:
                return

            asst_msg = MessageModel(
                turn_id=turn_id,
                role="assistant",
                content=full_response.strip(),
                is_voice=False,
                is_partial=False,
            )
            db.add(asst_msg)
            db.commit()

            usage = TurnUsage(
                turn_id=turn_id,
                model=settings.OPENAI_MODEL,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
            session_consumption.record_turn(usage)

            await self.state_machine.transition_to(AgoraState.FALANDO, reason="Resposta pronta para reprodução")
            await self.broadcast_event("state_change", {"state": AgoraState.FALANDO.value})

            await self._broadcast_turn_event(
                "turn_completed",
                {
                    "turn_id": turn_id,
                    "content": full_response.strip(),
                    "usage": {
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                    },
                },
                turn_id,
                epoch,
            )

        except asyncio.CancelledError:
            logger.info(f"Geração do turno {turn_id} cancelada por interrupção.")
            if full_response.strip():
                partial_msg = MessageModel(
                    turn_id=turn_id,
                    role="assistant",
                    content=full_response.strip(),
                    is_voice=False,
                    is_partial=True,
                )
                db.add(partial_msg)
                db.commit()

        except Exception as e:
            logger.error(f"Erro ao gerar resposta: {e}")
            await self.state_machine.transition_to(AgoraState.FALHA, reason=str(e))
            await self.broadcast_event(
                "state_change",
                {"state": AgoraState.FALHA.value, "error": "Falha no processamento da resposta."},
            )
            await asyncio.sleep(2)
            if self.state_machine.current_state == AgoraState.FALHA:
                await self.state_machine.transition_to(AgoraState.PRONTA, reason="Recuperação de falha")
                await self.broadcast_event("state_change", {"state": AgoraState.PRONTA.value})
        finally:
            if self._active_turn_id == turn_id and epoch == self._turn_epoch:
                self._current_task = None
            db.close()

    # ──────────────────────────────────────────────
    # Identidade, Perfis e Controle de PIN Local (E4)
    # ──────────────────────────────────────────────

    def get_or_create_profile(self, name: str, db: Optional[Session] = None) -> UserProfileModel:
        """Garante a existência de registro de perfil persistente no SQLite."""
        should_close = False
        if db is None:
            db = SessionLocal()
            should_close = True
        try:
            profile = db.query(UserProfileModel).filter(UserProfileModel.name == name).first()
            if not profile:
                profile = UserProfileModel(name=name)
                db.add(profile)
                db.commit()
                db.refresh(profile)
            return profile
        finally:
            if should_close:
                db.close()

    def has_pin(self, name: Optional[str] = None) -> bool:
        """Indica se o interlocutor possui PIN configurado localmente."""
        target_name = name or self.interlocutor_name
        if not target_name or target_name == "Visitante":
            return False
        db: Session = SessionLocal()
        try:
            profile = db.query(UserProfileModel).filter(UserProfileModel.name == target_name).first()
            return bool(profile and profile.pin_hash and profile.pin_salt)
        finally:
            db.close()

    def is_pin_unlocked(self) -> bool:
        """Lembranças reservadas só são acessíveis com PIN liberado na sessão e não para Visitantes."""
        return self._pin_unlocked and self.interlocutor_name != "Visitante"

    def lock_pin(self):
        """Revoga autorização de memórias privadas na sessão ativa (OPS05, OPS08)."""
        self._pin_unlocked = False

    def set_pin(self, pin: str, name: Optional[str] = None) -> Tuple[bool, str]:
        """Cadastra ou altera o PIN local usando hash seguro com salt (OPS08, OPS09)."""
        target_name = name or self.interlocutor_name
        if not target_name or target_name == "Visitante":
            return False, "Visitantes não possuem perfil persistente para configuração de PIN."
        if not validate_pin_format(pin):
            return False, "O PIN deve conter entre 4 e 8 dígitos estritamente numéricos."

        salt, p_hash = hash_pin(pin)
        db: Session = SessionLocal()
        try:
            profile = self.get_or_create_profile(target_name, db=db)
            profile.pin_salt = salt
            profile.pin_hash = p_hash
            profile.failed_attempts = 0
            profile.locked_until = None
            db.commit()
            return True, "PIN local cadastrado com sucesso."
        finally:
            db.close()

    def unlock_pin(self, pin: str, name: Optional[str] = None) -> Tuple[bool, str]:
        """
        Valida o PIN com mitigação contra brute force e timing attacks.
        Desbloqueia memórias reservadas exclusivamente para a sessão em curso (OPS08).
        """
        target_name = name or self.interlocutor_name
        if not target_name or target_name == "Visitante":
            return False, "Acesso reservado indisponível para visitantes."

        db: Session = SessionLocal()
        try:
            profile = db.query(UserProfileModel).filter(UserProfileModel.name == target_name).first()
            if not profile or not profile.pin_hash or not profile.pin_salt:
                return False, "Nenhum PIN configurado para este perfil."

            now = datetime.now(timezone.utc)
            if profile.locked_until:
                locked_until_utc = as_utc(profile.locked_until)
                if locked_until_utc > now:
                    remaining = int((locked_until_utc - now).total_seconds())
                    return False, f"PIN temporariamente bloqueado. Aguarde {remaining} segundos."

            if verify_pin(pin, profile.pin_salt, profile.pin_hash):
                profile.failed_attempts = 0
                profile.locked_until = None
                db.commit()
                self._pin_unlocked = True
                return True, "PIN verificado com sucesso. Lembranças reservadas liberadas."
            else:
                profile.failed_attempts += 1
                if profile.failed_attempts >= MAX_PIN_ATTEMPTS:
                    profile.locked_until = as_naive(now + timedelta(minutes=LOCKOUT_MINUTES))
                    db.commit()
                    return False, f"Limite de {MAX_PIN_ATTEMPTS} tentativas atingido. Bloqueado por {LOCKOUT_MINUTES} minutos."
                db.commit()
                remaining = MAX_PIN_ATTEMPTS - profile.failed_attempts
                return False, f"PIN incorreto. Restam {remaining} tentativa(s)."
        finally:
            db.close()

    async def _update_interlocutor_name(self, name: str):
        """Atualiza interlocutor e revoga autorizações anteriores (ID01, OPS08)."""
        old_name = self.interlocutor_name
        self.interlocutor_name = name
        self.lock_pin()  # Troca de interlocutor bloqueia acesso reservado imediatamente

        db: Session = SessionLocal()
        try:
            if name != "Visitante":
                self.get_or_create_profile(name, db=db)
            record = db.query(SessionModel).filter(SessionModel.id == self.active_session_id).first()
            if record:
                record.interlocutor_name = name
                db.commit()
        finally:
            db.close()

        await self.broadcast_event(
            "interlocutor_update",
            {
                "name": name,
                "has_pin": self.has_pin(name),
                "pin_unlocked": False,
            },
        )
        logger.info(f"Interlocutor atualizado: {old_name} -> {name} (PIN bloqueado por segurança)")

    async def set_interlocutor_name(self, name: str):
        if name and name.strip():
            await self._update_interlocutor_name(name.strip().title())

    async def verify_speaker_audio(self, audio_bytes: bytes, overlap_detected: bool = False) -> Dict[str, Any]:
        """
        Identifica locutor por voz local (E6 / ID04, ID09, ID10) e aplica política híbrida (4-C).
        Reconhecimento vocal NUNCA desbloqueia o PIN local (ID10).
        """
        from backend.app.core.identity import voice_identity_manager
        from backend.app.adapters.speaker_base import SpeakerMatchStatus

        result = voice_identity_manager.identify_speaker(audio_bytes, overlap_detected=overlap_detected)

        if result.status == SpeakerMatchStatus.KNOWN and result.profile_name:
            if self.interlocutor_name != result.profile_name:
                await self._update_interlocutor_name(result.profile_name)
            else:
                # Garante que reconhecimento sozinho nunca reabra PIN (ID10)
                self.lock_pin()
            await self.broadcast_event(
                "speaker_identity",
                {
                    "status": result.status.value,
                    "profile_name": result.profile_name,
                    "score": result.score,
                    "pin_unlocked": False,
                    "reason": result.reason,
                },
            )
        elif result.status == SpeakerMatchStatus.OVERLAP:
            # Sobreposição suspende atribuição imediatamente para Visitante (4-C, ID09)
            self.lock_pin()
            if self.interlocutor_name != "Visitante":
                await self._update_interlocutor_name("Visitante")
            await self.broadcast_event(
                "speaker_identity",
                {
                    "status": result.status.value,
                    "profile_name": "Visitante",
                    "score": result.score,
                    "pin_unlocked": False,
                    "reason": result.reason,
                },
            )
        elif result.status == SpeakerMatchStatus.UNCERTAIN:
            # Incerteza: mantém bloqueado e pede confirmação única (4-C)
            self.lock_pin()
            await self.broadcast_event(
                "speaker_confirmation_needed",
                {
                    "suggested_name": result.profile_name,
                    "score": result.score,
                    "prompt": result.reason,
                },
            )
        elif result.status == SpeakerMatchStatus.UNKNOWN:
            self.lock_pin()
            if self.interlocutor_name != "Visitante":
                await self._update_interlocutor_name("Visitante")
            await self.broadcast_event(
                "speaker_identity",
                {
                    "status": result.status.value,
                    "profile_name": "Visitante",
                    "score": result.score,
                    "pin_unlocked": False,
                    "reason": result.reason,
                },
            )

        return {
            "status": result.status.value,
            "profile_id": result.profile_id,
            "profile_name": result.profile_name,
            "score": result.score,
            "second_best_score": result.second_best_score,
            "margin": result.margin,
            "reason": result.reason,
            "candidates": result.candidates,
            "pin_unlocked": self.is_pin_unlocked(),
        }

    async def confirm_speaker_identity(self, confirmed: bool) -> Dict[str, Any]:
        """Resolve pergunta única de identidade incerta (política híbrida 4-C)."""
        from backend.app.core.identity import voice_identity_manager

        name = voice_identity_manager.resolve_pending_confirmation(confirmed)
        target = name if name else "Visitante"
        await self._update_interlocutor_name(target)
        return {
            "status": "ok",
            "confirmed": confirmed,
            "interlocutor": self.interlocutor_name,
            "pin_unlocked": False,
        }

    # ──────────────────────────────────────────────
    # Histórico, Memórias e Regra de 10 Dias (MEM01–MEM08)
    # ──────────────────────────────────────────────

    def get_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            turns = (
                db.query(TurnModel)
                .filter(TurnModel.session_id == self.active_session_id)
                .order_by(TurnModel.created_at.asc())
                .all()
            )
            result = []
            for t in turns:
                for m in t.messages:
                    result.append({
                        "id": m.id,
                        "turn_id": t.id,
                        "role": m.role,
                        "content": m.content,
                        "is_voice": m.is_voice,
                        "is_partial": m.is_partial,
                        "created_at": m.created_at.isoformat() if m.created_at else None,
                    })
            return result[-limit:]
        finally:
            db.close()

    def get_history_for_context(self, max_turns: int = 20) -> List[Dict[str, Any]]:
        full = self.get_history(limit=max_turns * 2)
        return [{"role": m["role"], "content": m["content"]} for m in full]

    def cleanup_expired_memories(self, now: Optional[datetime] = None) -> int:
        """
        Manutenção de expiração de 10 dias (MEM01, MEM04, MEM05, MEM08).
        Remove detalhes transitórios vencidos, preservando itens fixados (MEM03)
        e resumos permanentes (MEM02). Idempotente e sem arquivos ocultos.
        """
        ref_time = datetime.now(timezone.utc) if now is None else now
        ref_naive = as_naive(ref_time)
        db: Session = SessionLocal()
        try:
            query = (
                db.query(MemoryModel)
                .filter(
                    MemoryModel.is_pinned == False,
                    MemoryModel.is_summary == False,
                    MemoryModel.expires_at != None,
                    MemoryModel.expires_at <= ref_naive,
                )
            )
            count = query.count()
            query.delete(synchronize_session=False)
            db.commit()
            if count > 0:
                logger.info(f"Limpeza de memórias: {count} memórias expiradas foram eliminadas.")
            return count
        finally:
            db.close()

    def add_memory(
        self,
        content: str,
        category: str = "geral",
        is_pinned: bool = False,
        is_private: bool = False,
        is_summary: bool = False,
        summary_context: Optional[str] = None,
        origin: str = "usuario_manual",
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Cria nova memória vinculada exclusivamente ao perfil atual.
        Visitantes não podem gravar lembranças privadas.
        Itens fixados e resumos permanentes não expiram (MEM02, MEM03).
        """
        if self.interlocutor_name == "Visitante" and is_private:
            raise ValueError("Visitantes não possuem perfil para registrar lembranças reservadas.")

        current_time = datetime.now(timezone.utc) if now is None else now
        current_naive = as_naive(current_time)
        expires_naive = None if (is_pinned or is_summary) else current_naive + timedelta(days=10)

        db: Session = SessionLocal()
        try:
            mem = MemoryModel(
                person_id=self.interlocutor_name,
                category=category,
                content=content,
                origin=origin,
                is_pinned=is_pinned,
                is_private=is_private,
                is_summary=is_summary,
                summary_context=summary_context,
                created_at=current_naive,
                expires_at=expires_naive,
            )
            db.add(mem)
            db.commit()
            db.refresh(mem)
            return {
                "id": mem.id,
                "category": mem.category,
                "content": mem.content,
                "origin": mem.origin,
                "is_pinned": mem.is_pinned,
                "is_private": mem.is_private,
                "is_summary": mem.is_summary,
                "created_at": mem.created_at.isoformat(),
                "expires_at": mem.expires_at.isoformat() if mem.expires_at else None,
            }
        finally:
            db.close()

    def get_memories(self, include_private: Optional[bool] = None) -> List[Dict[str, Any]]:
        """
        Retorna memórias ativas isoladas para o interlocutor atual.
        Visitantes nunca recebem memórias de perfis identificados.
        Lembranças reservadas só são incluídas com autorização explícita de PIN (nunca para visitantes).
        """
        should_include_private = (
            False if self.interlocutor_name == "Visitante"
            else (self.is_pin_unlocked() if include_private is None else include_private)
        )
        now_naive = as_naive(datetime.now(timezone.utc))
        db: Session = SessionLocal()
        try:
            query = (
                db.query(MemoryModel)
                .filter(
                    MemoryModel.person_id == self.interlocutor_name,
                    (MemoryModel.expires_at == None) | (MemoryModel.expires_at > now_naive),
                )
            )
            if not should_include_private:
                query = query.filter(MemoryModel.is_private == False)

            mems = query.order_by(MemoryModel.created_at.desc()).all()
            return [
                {
                    "id": m.id,
                    "category": m.category,
                    "content": m.content,
                    "origin": m.origin,
                    "is_pinned": m.is_pinned,
                    "is_private": m.is_private,
                    "is_summary": m.is_summary,
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                    "expires_at": m.expires_at.isoformat() if m.expires_at else None,
                }
                for m in mems
            ]
        finally:
            db.close()

    def delete_memory(self, memory_id: str) -> bool:
        db: Session = SessionLocal()
        try:
            mem = (
                db.query(MemoryModel)
                .filter(MemoryModel.id == memory_id, MemoryModel.person_id == self.interlocutor_name)
                .first()
            )
            if mem:
                db.delete(mem)
                db.commit()
                return True
            return False
        finally:
            db.close()

    def get_consumption(self) -> Dict[str, Any]:
        return session_consumption.to_dict()

    def get_turn_sources(self, turn_id: str) -> Dict[str, Any]:
        """Recupera as fontes e passagens consultadas no turno sob demanda (WEB02, LIB04)."""
        return {
            "turn_id": turn_id,
            "sources": self._turn_sources.get(turn_id, []),
            "book_excerpts": self._turn_book_excerpts.get(turn_id, []),
        }


session_manager = SessionManager()

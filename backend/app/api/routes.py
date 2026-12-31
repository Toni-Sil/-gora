from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from typing import Optional

from backend.app.core.session_manager import session_manager
from backend.app.core.library import library_manager
from backend.app.core.identity import voice_identity_manager
from backend.app.adapters.whisper_stt import stt_adapter
from backend.app.core.config import settings

router = APIRouter(prefix="/api")

# ──────────────────────────────────────────────
# Payloads
# ──────────────────────────────────────────────

class MessageInput(BaseModel):
    text: str
    is_voice: bool = False

class MemoryCreateInput(BaseModel):
    content: str
    category: str = "geral"
    is_pinned: bool = False
    is_private: bool = False
    is_summary: bool = False
    summary_context: Optional[str] = None

class InterlocutorInput(BaseModel):
    name: str

class PinInput(BaseModel):
    pin: str

class SpeakerConfirmInput(BaseModel):
    confirmed: bool

class SpeakerThresholdsInput(BaseModel):
    high: Optional[float] = None
    low: Optional[float] = None
    min_margin: Optional[float] = None
    overlap_gap: Optional[float] = None

# ──────────────────────────────────────────────
# Status e Configuração
# ──────────────────────────────────────────────

@router.get("/status")
async def get_status():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "mode": "demonstracao" if settings.DEMO_MODE else "real",
        "provider": settings.MODEL_PROVIDER,
        "model": settings.OPENAI_MODEL if settings.MODEL_PROVIDER == "openai" else "mock",
        "state": session_manager.state_machine.current_state.value,
        "session_id": session_manager.active_session_id,
        "interlocutor": session_manager.interlocutor_name,
        "has_pin": session_manager.has_pin(),
        "pin_unlocked": session_manager.is_pin_unlocked(),
        "last_error": session_manager.state_machine.last_error,
    }

@router.get("/consumption")
async def get_consumption():
    return {"consumption": session_manager.get_consumption()}

# ──────────────────────────────────────────────
# Controles de Sessão
# ──────────────────────────────────────────────

@router.post("/session/pause")
async def pause_session():
    await session_manager.pause()
    return {"status": "ok", "state": session_manager.state_machine.current_state.value}

@router.post("/session/resume")
async def resume_session():
    await session_manager.resume()
    return {"status": "ok", "state": session_manager.state_machine.current_state.value}

@router.post("/session/interrupt")
async def interrupt_session():
    await session_manager.interrupt()
    return {"status": "ok", "state": session_manager.state_machine.current_state.value}

@router.post("/session/interlocutor")
async def set_interlocutor(payload: InterlocutorInput):
    """Permite ao frontend definir ou corrigir o nome do interlocutor."""
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="Nome não pode ser vazio.")
    await session_manager.set_interlocutor_name(payload.name)
    return {
        "status": "ok",
        "name": session_manager.interlocutor_name,
        "has_pin": session_manager.has_pin(),
        "pin_unlocked": session_manager.is_pin_unlocked(),
    }

# ──────────────────────────────────────────────
# PIN Local e Acesso Reservado (E4 / SDD Seção 18)
# ──────────────────────────────────────────────

@router.get("/pin/status")
async def get_pin_status():
    return {
        "interlocutor": session_manager.interlocutor_name,
        "has_pin": session_manager.has_pin(),
        "unlocked": session_manager.is_pin_unlocked(),
    }

@router.post("/pin/set")
async def set_pin(payload: PinInput):
    success, message = session_manager.set_pin(payload.pin)
    if not success:
        raise HTTPException(status_code=400, detail=message)
    return {"status": "ok", "message": message}

@router.post("/pin/unlock")
async def unlock_pin(payload: PinInput):
    success, message = session_manager.unlock_pin(payload.pin)
    if not success:
        raise HTTPException(status_code=403, detail=message)
    return {"status": "ok", "message": message, "unlocked": True}

@router.post("/pin/lock")
async def lock_pin():
    session_manager.lock_pin()
    return {"status": "ok", "unlocked": False}

# ──────────────────────────────────────────────
# Mensagens
# ──────────────────────────────────────────────

@router.post("/session/message")
async def send_message(payload: MessageInput):
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Texto da mensagem não pode ser vazio.")
    await session_manager.handle_user_message(payload.text, payload.is_voice)
    return {"status": "queued"}

@router.get("/history")
async def get_history():
    return {"history": session_manager.get_history()}

# ──────────────────────────────────────────────
# Memórias e Regra dos 10 Dias (E4 / MEM01-MEM08)
# ──────────────────────────────────────────────

@router.get("/memories")
async def get_memories():
    return {
        "memories": session_manager.get_memories(),
        "pin_unlocked": session_manager.is_pin_unlocked(),
    }

@router.post("/memories")
async def create_memory(payload: MemoryCreateInput):
    try:
        mem = session_manager.add_memory(
            content=payload.content,
            category=payload.category,
            is_pinned=payload.is_pinned,
            is_private=payload.is_private,
            is_summary=payload.is_summary,
            summary_context=payload.summary_context,
        )
        return {"status": "ok", "memory": mem}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

@router.delete("/memories/{memory_id}")
async def delete_memory(memory_id: str):
    success = session_manager.delete_memory(memory_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memória não encontrada ou não pertence ao interlocutor.")
    return {"status": "ok"}

@router.post("/memories/cleanup")
async def cleanup_memories():
    purged_count = session_manager.cleanup_expired_memories()
    return {"status": "ok", "purged": purged_count}

# ──────────────────────────────────────────────
# Conhecimento Externo e Biblioteca (E5 / WEB & LIB)
# ──────────────────────────────────────────────

@router.get("/search/sources")
async def get_turn_sources(turn_id: str):
    """Consulta fontes e passagens recuperadas no turno sob demanda (WEB02, LIB04)."""
    return session_manager.get_turn_sources(turn_id)

@router.get("/library/documents")
async def list_library_documents():
    """Lista documentos do acervo acessíveis ao interlocutor atual (LIB10)."""
    docs = library_manager.get_documents(interlocutor_name=session_manager.interlocutor_name)
    return {"documents": docs}

@router.post("/library/import")
async def import_pdf_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    author: str = Form("Desconhecido"),
    edition: str = Form("Edição Padrão"),
    language: str = Form("pt-BR"),
    access_scope: str = Form("compartilhado"),
):
    """Importa PDF para o catálogo permanente com indexação de trechos e páginas (LIB01, LIB05)."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Apenas arquivos PDF são aceitos na biblioteca.")

    file_bytes = await file.read()
    if len(file_bytes) == 0:
        raise HTTPException(status_code=400, detail="Arquivo PDF vazio.")

    doc = library_manager.import_pdf(
        file_bytes=file_bytes,
        filename=file.filename,
        title=title,
        author=author,
        edition=edition,
        language=language,
        access_scope=access_scope,
    )
    return {"status": "ok", "document": doc}

@router.delete("/library/documents/{doc_id}")
async def delete_library_document(doc_id: str):
    """Remove documento e trechos do catálogo (LIB09)."""
    success = library_manager.delete_document(
        document_id=doc_id,
        interlocutor_name=session_manager.interlocutor_name,
    )
    if not success:
        raise HTTPException(status_code=404, detail="Documento não encontrado ou sem autorização para exclusão.")
    return {"status": "ok"}

@router.get("/library/search")
async def search_library_excerpts(q: str):
    """Busca trechos do acervo com localização física verificável (LIB03)."""
    if not q.strip():
        return {"excerpts": []}
    results = library_manager.search_excerpts(
        query=q,
        interlocutor_name=session_manager.interlocutor_name,
    )
    return {"excerpts": results}


# ──────────────────────────────────────────────
# Reconhecimento Vocal Local (E6 / ID01-ID12)
# ──────────────────────────────────────────────

@router.get("/voice/status")
async def get_voice_status():
    """Retorna estado do motor local ECAPA-TDNN, criptografia DPAPI e limiares."""
    return voice_identity_manager.get_status()

@router.get("/voice/profiles")
async def list_voice_profiles():
    """Lista apenas metadados dos perfis com referência vocal (nunca expõe embeddings)."""
    return {"profiles": voice_identity_manager.list_enrolled_profiles()}

@router.post("/voice/enroll")
async def enroll_voice(
    file: UploadFile = File(...),
    profile_name: str = Form(...),
    consent_confirmed: bool = Form(False),
):
    """Adesão vocal individual fora do diálogo principal (5-A, ID07, ID08)."""
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Nenhum áudio recebido para cadastro vocal.")

    ok, message, meta = voice_identity_manager.enroll_voice(
        profile_name=profile_name,
        audio_bytes=audio_bytes,
        consent_confirmed=consent_confirmed,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"status": "ok", "message": message, "reference": meta}

@router.post("/voice/verify")
async def verify_voice(
    file: UploadFile = File(...),
    overlap_detected: bool = Form(False),
):
    """Identifica o locutor por voz local aplicando política híbrida (4-C). Nunca libera PIN (ID10)."""
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Nenhum áudio recebido para verificação.")
    result = await session_manager.verify_speaker_audio(audio_bytes, overlap_detected=overlap_detected)
    return result

@router.post("/voice/confirm")
async def confirm_voice_identity(payload: SpeakerConfirmInput):
    """Confirma ou recusa a pergunta única em caso de incerteza vocal (4-C)."""
    return await session_manager.confirm_speaker_identity(payload.confirmed)

@router.post("/voice/thresholds")
async def update_voice_thresholds(payload: SpeakerThresholdsInput):
    """Calibra limiares de correspondência/incerteza/sobreposição em tempo de teste (ID12)."""
    ok, message, thresholds = voice_identity_manager.update_thresholds(
        high=payload.high,
        low=payload.low,
        min_margin=payload.min_margin,
        overlap_gap=payload.overlap_gap,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"status": "ok", "message": message, "thresholds": thresholds}

@router.delete("/voice/profiles/{profile_name}")
async def delete_voice_profile(profile_name: str):
    """Exclui referência vocal do SQLite e invalida o cache imediatamente (ID11)."""
    deleted = voice_identity_manager.delete_voice(profile_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Referência vocal não encontrada para este perfil.")
    return {"status": "ok", "deleted": profile_name}


# ──────────────────────────────────────────────
# Transcrição Local de Fala (STT — faster-whisper CPU)
# ──────────────────────────────────────────────

@router.get("/stt/status")
async def get_stt_status():
    """Indica se o motor local de transcrição (faster-whisper) está disponível."""
    return {
        "engine": stt_adapter.model_name,
        "available": stt_adapter.is_available(),
    }


@router.post("/stt/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    language: str = Form("pt"),
    dispatch: bool = Form(True),
):
    """
    Recebe áudio WAV PCM 16kHz recortado pelo VAD local e transcreve 100% localmente.
    Quando dispatch=True e há texto válido, já encaminha para o diálogo por voz.
    """
    import asyncio

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Nenhum áudio recebido.")

    result = await asyncio.to_thread(stt_adapter.transcribe, audio_bytes, language)
    if not result.ok:
        raise HTTPException(status_code=503, detail=result.error or "Falha no motor STT local.")

    text = result.text.strip()
    if dispatch and text:
        await session_manager.handle_user_message(text, is_voice=True)

    return {
        "status": "ok",
        "text": text,
        "language": result.language,
        "duration_seconds": result.duration_seconds,
        "dispatched": bool(dispatch and text),
    }


import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.database.connection import Base

def utc_now():
    return datetime.now(timezone.utc)

class UserProfileModel(Base):
    __tablename__ = "user_profiles"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False)
    pin_salt = Column(String(64), nullable=True)
    pin_hash = Column(String(128), nullable=True)
    failed_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

class SessionModel(Base):
    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    started_at = Column(DateTime, default=utc_now)
    ended_at = Column(DateTime, nullable=True)
    interlocutor_name = Column(String(100), default="Visitante")
    status = Column(String(30), default="Pronta")  # Iniciando, Pronta, Ouvindo, Processando, Falando, Pausada, Interrompida, Falha
    is_demo = Column(Boolean, default=True)

    turns = relationship("TurnModel", back_populates="session", cascade="all, delete-orphan")

class TurnModel(Base):
    __tablename__ = "turns"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("sessions.id"), nullable=False)
    turn_number = Column(Integer, default=1)
    status = Column(String(30), default="Concluido")  # Concluido, Interrompido, Cancelado, Falha
    created_at = Column(DateTime, default=utc_now)

    session = relationship("SessionModel", back_populates="turns")
    messages = relationship("MessageModel", back_populates="turn", cascade="all, delete-orphan")

class MessageModel(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    turn_id = Column(String(36), ForeignKey("turns.id"), nullable=False)
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    is_voice = Column(Boolean, default=False)
    is_partial = Column(Boolean, default=False)
    is_correction = Column(Boolean, default=False)
    correction_payload = Column(Text, nullable=True)  # JSON com explicação e exemplo
    created_at = Column(DateTime, default=utc_now)

    turn = relationship("TurnModel", back_populates="messages")

class MemoryModel(Base):
    __tablename__ = "memories"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    person_id = Column(String(100), default="Visitante")
    category = Column(String(50), default="geral")  # tema, estilo, premissa, vocabulo
    content = Column(Text, nullable=False)
    origin = Column(String(100), default="usuario_exploracao")  # usuario_exploracao, usuario_afirmacao, correcao, usuario_manual
    is_pinned = Column(Boolean, default=False)
    is_private = Column(Boolean, default=False)  # Requer PIN local se True
    is_summary = Column(Boolean, default=False)  # Resumo preservado (MEM02)
    summary_context = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    expires_at = Column(DateTime, nullable=True)  # Regra dos 10 dias


class CatalogDocumentModel(Base):
    """Acervo bibliográfico permanente — imune à expiração de 10 dias (LIB05)."""
    __tablename__ = "catalog_documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(200), nullable=False)
    author = Column(String(150), default="Desconhecido")
    edition = Column(String(100), default="Padrão")
    language = Column(String(30), default="pt-BR")
    file_hash = Column(String(64), nullable=True)
    file_path = Column(String(300), nullable=True)
    page_count = Column(Integer, default=0)
    is_scanned = Column(Boolean, default=False)
    ocr_status = Column(String(30), default="concluido")  # concluido, pendente_ocr, parcial, falha
    coverage_notes = Column(Text, nullable=True)
    access_scope = Column(String(100), default="compartilhado")  # compartilhado ou nome do perfil
    created_at = Column(DateTime, default=utc_now)

    excerpts = relationship("CatalogExcerptModel", back_populates="document", cascade="all, delete-orphan")


class CatalogExcerptModel(Base):
    """Trechos indexados com localização verificável (página física e impressa) (LIB01, LIB03)."""
    __tablename__ = "catalog_excerpts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String(36), ForeignKey("catalog_documents.id"), nullable=False)
    page_physical = Column(Integer, nullable=False)
    page_printed = Column(Integer, nullable=True)
    chapter = Column(String(150), default="")
    content = Column(Text, nullable=False)
    is_ocr = Column(Boolean, default=False)
    ocr_quality = Column(String(30), default="alta")  # alta, incerta, baixa
    created_at = Column(DateTime, default=utc_now)

    document = relationship("CatalogDocumentModel", back_populates="excerpts")


class VoiceReferenceModel(Base):
    """
    Referência vocal biométrica (embedding cifrado em repouso via DPAPI no Windows).
    Vinculada individualmente ao UserProfileModel (E6 / ID05, ID07, ID08, ID11).
    """
    __tablename__ = "voice_references"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), unique=True, nullable=False)
    profile_name = Column(String(100), nullable=False)
    embedding_encrypted = Column(Text, nullable=False)
    model_version = Column(String(100), nullable=False)
    quality_score = Column(Integer, default=0)  # 0 a 100 (inteiro para portabilidade SQLite)
    duration_ms = Column(Integer, default=0)
    consent_confirmed = Column(Boolean, default=True)  # Adesão explícita fora do diálogo (ID08)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)



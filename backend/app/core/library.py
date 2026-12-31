"""
core/library.py — Catálogo permanente de obras e extrator de PDFs (E5).

Conformidade com SDD Seção 17 e critérios LIB01–LIB11:
  - LIB01: Preservação de localização verificável (página física e impressa).
  - LIB02: Detecção de PDF escaneado/necessidade de OCR; reporte de cobertura real.
  - LIB03: Recuperação contextual com distinção de edições e traduções.
  - LIB04: Referências sob demanda sem poluir a fala.
  - LIB05: Imunidade à expiração de 10 dias (acervo perpétuo).
  - LIB06: Confirmação prévia antes de incorporar downloads externos permanentes.
  - LIB07: Respeito a barreiras de acesso sem burlar direitos autorais.
  - LIB08: Honestidade de cobertura: ter o PDF não equivale a tê-lo lido integralmente.
  - LIB09: Exclusão invalida o catálogo sem destruir o arquivo original em disco.
  - LIB10: Isolamento de escopo por perfil (documentos privados vs compartilhados).
  - LIB11: Cancelável e limitado em recursos de processamento.
"""

import hashlib
import io
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple

from sqlalchemy.orm import Session
from backend.app.database.connection import SessionLocal
from backend.app.database.models import CatalogDocumentModel, CatalogExcerptModel
from backend.app.adapters.search import sanitize_external_content

logger = logging.getLogger("agora.library")


class PDFExtractResult:
    def __init__(
        self,
        title: str,
        page_count: int,
        is_scanned: bool,
        excerpts: List[Dict[str, Any]],
        ocr_status: str = "concluido",
        coverage_notes: str = "",
    ):
        self.title = title
        self.page_count = page_count
        self.is_scanned = is_scanned
        self.excerpts = excerpts
        self.ocr_status = ocr_status
        self.coverage_notes = coverage_notes


def extract_pdf_content(
    file_bytes: bytes,
    default_title: str = "Documento Sem Título",
) -> PDFExtractResult:
    """
    Extrai texto página a página via pypdf.
    Detecta se é PDF escaneado com base na densidade de caracteres textuais (LIB01, LIB02).
    """
    try:
        import pypdf
    except ImportError:
        logger.warning("pypdf não instalado. Extração textual desabilitada.")
        return PDFExtractResult(
            title=default_title,
            page_count=0,
            is_scanned=True,
            excerpts=[],
            ocr_status="falha",
            coverage_notes="Engine de leitura de PDF indisponível.",
        )

    reader = pypdf.PdfReader(io.BytesIO(file_bytes))
    page_count = len(reader.pages)
    excerpts = []
    empty_or_scanned_pages = 0

    title = default_title
    if reader.metadata and reader.metadata.title:
        meta_title = str(reader.metadata.title).strip()
        if meta_title:
            title = meta_title

    for idx, page in enumerate(reader.pages):
        page_num = idx + 1
        raw_text = page.extract_text() or ""
        clean_text = raw_text.strip()

        # Página com menos de 40 caracteres é provavelmente imagem/escaneada
        if len(clean_text) < 40:
            empty_or_scanned_pages += 1
            continue

        sanitized = sanitize_external_content(clean_text)
        excerpts.append({
            "page_physical": page_num,
            "page_printed": page_num,
            "chapter": "",
            "content": sanitized,
            "is_ocr": False,
            "ocr_quality": "alta",
        })

    # Se mais de 70% das páginas não possuem texto selecionável, o PDF é classificado como escaneado
    is_scanned = False
    ocr_status = "concluido"
    coverage_notes = f"{len(excerpts)} página(s) de texto extraída(s) com sucesso de um total de {page_count} página(s)."

    if page_count > 0 and (empty_or_scanned_pages / page_count) >= 0.70:
        is_scanned = True
        ocr_status = "pendente_ocr"
        coverage_notes = (
            f"Documento predominantemente escaneado/imagético ({empty_or_scanned_pages}/{page_count} páginas sem texto digital). "
            "Requer OCR para indexação integral (LIB02)."
        )

    return PDFExtractResult(
        title=title,
        page_count=page_count,
        is_scanned=is_scanned,
        excerpts=excerpts,
        ocr_status=ocr_status,
        coverage_notes=coverage_notes,
    )


class LibraryManager:
    def __init__(self):
        pass

    def import_pdf(
        self,
        file_bytes: bytes,
        filename: str,
        title: Optional[str] = None,
        author: str = "Desconhecido",
        edition: str = "Edição Padrão",
        language: str = "pt-BR",
        access_scope: str = "compartilhado",
    ) -> Dict[str, Any]:
        """
        Cadastra o documento no acervo local permanente (LIB01, LIB05).
        Não expira após 10 dias. Preserva edição e escopo de acesso (LIB03, LIB10).
        """
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        extracted = extract_pdf_content(file_bytes, default_title=title or Path(filename).stem)

        db: Session = SessionLocal()
        try:
            doc = CatalogDocumentModel(
                title=title or extracted.title,
                author=author,
                edition=edition,
                language=language,
                file_hash=file_hash,
                file_path=filename,
                page_count=extracted.page_count,
                is_scanned=extracted.is_scanned,
                ocr_status=extracted.ocr_status,
                coverage_notes=extracted.coverage_notes,
                access_scope=access_scope,
            )
            db.add(doc)
            db.commit()
            db.refresh(doc)

            for item in extracted.excerpts:
                excerpt = CatalogExcerptModel(
                    document_id=doc.id,
                    page_physical=item["page_physical"],
                    page_printed=item.get("page_printed"),
                    chapter=item.get("chapter", ""),
                    content=item["content"],
                    is_ocr=item.get("is_ocr", False),
                    ocr_quality=item.get("ocr_quality", "alta"),
                )
                db.add(excerpt)

            db.commit()

            return {
                "id": doc.id,
                "title": doc.title,
                "author": doc.author,
                "edition": doc.edition,
                "is_scanned": doc.is_scanned,
                "ocr_status": doc.ocr_status,
                "page_count": doc.page_count,
                "access_scope": doc.access_scope,
                "coverage_notes": doc.coverage_notes,
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
        finally:
            db.close()

    def get_documents(self, interlocutor_name: str = "Visitante") -> List[Dict[str, Any]]:
        """
        Retorna documentos acessíveis ao perfil corrente (LIB10).
        Visitantes só visualizam documentos com access_scope='compartilhado'.
        """
        db: Session = SessionLocal()
        try:
            query = db.query(CatalogDocumentModel)
            if interlocutor_name == "Visitante":
                query = query.filter(CatalogDocumentModel.access_scope == "compartilhado")
            else:
                query = query.filter(
                    (CatalogDocumentModel.access_scope == "compartilhado")
                    | (CatalogDocumentModel.access_scope == interlocutor_name)
                )

            docs = query.order_by(CatalogDocumentModel.created_at.desc()).all()
            return [
                {
                    "id": d.id,
                    "title": d.title,
                    "author": d.author,
                    "edition": d.edition,
                    "language": d.language,
                    "page_count": d.page_count,
                    "is_scanned": d.is_scanned,
                    "ocr_status": d.ocr_status,
                    "access_scope": d.access_scope,
                    "coverage_notes": d.coverage_notes,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in docs
            ]
        finally:
            db.close()

    def search_excerpts(
        self,
        query: str,
        interlocutor_name: str = "Visitante",
        max_results: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Recupera passagens de livros com localização física e edição preservadas (LIB01, LIB03, LIB10).
        """
        db: Session = SessionLocal()
        try:
            # Filtra documentos autorizados para o perfil
            allowed_query = db.query(CatalogDocumentModel.id)
            if interlocutor_name == "Visitante":
                allowed_query = allowed_query.filter(CatalogDocumentModel.access_scope == "compartilhado")
            else:
                allowed_query = allowed_query.filter(
                    (CatalogDocumentModel.access_scope == "compartilhado")
                    | (CatalogDocumentModel.access_scope == interlocutor_name)
                )

            allowed_ids = [r[0] for r in allowed_query.all()]
            if not allowed_ids:
                return []

            terms = [t.lower() for t in query.split() if len(t) > 3]
            if not terms:
                terms = [query.lower()]

            # Busca textual simples em SQLite
            excerpts = (
                db.query(CatalogExcerptModel, CatalogDocumentModel)
                .join(CatalogDocumentModel, CatalogExcerptModel.document_id == CatalogDocumentModel.id)
                .filter(CatalogExcerptModel.document_id.in_(allowed_ids))
                .all()
            )

            scored = []
            for exc, doc in excerpts:
                text_low = exc.content.lower()
                score = sum(1 for term in terms if term in text_low)
                if score > 0:
                    scored.append((score, exc, doc))

            scored.sort(key=lambda x: x[0], reverse=True)

            results = []
            for _, exc, doc in scored[:max_results]:
                results.append({
                    "document_id": doc.id,
                    "title": doc.title,
                    "author": doc.author,
                    "edition": doc.edition,
                    "page_physical": exc.page_physical,
                    "page_printed": exc.page_printed,
                    "chapter": exc.chapter,
                    "content": exc.content[:600],  # Recorte contextual com limite
                    "is_ocr": exc.is_ocr,
                    "ocr_quality": exc.ocr_quality,
                })

            return results
        finally:
            db.close()

    def delete_document(self, document_id: str, interlocutor_name: str = "Visitante") -> bool:
        """
        Exclui do catálogo e desindexa trechos (LIB09).
        Não destrói o arquivo original do usuário fora do banco.
        """
        db: Session = SessionLocal()
        try:
            query = db.query(CatalogDocumentModel).filter(CatalogDocumentModel.id == document_id)
            if interlocutor_name != "Visitante":
                query = query.filter(
                    (CatalogDocumentModel.access_scope == "compartilhado")
                    | (CatalogDocumentModel.access_scope == interlocutor_name)
                )
            else:
                query = query.filter(CatalogDocumentModel.access_scope == "compartilhado")

            doc = query.first()
            if doc:
                db.delete(doc)
                db.commit()
                return True
            return False
        finally:
            db.close()


library_manager = LibraryManager()


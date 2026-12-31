"""
adapters/search.py — Adaptador de pesquisa seletiva na web e resolvedor de vídeos (E5).

Conformidade com SDD Seção 16 e critérios WEB01–WEB10:
  - WEB01: Pesquisa seletiva apenas quando exigido por atualidade ou pedido explícito.
  - WEB02: Fontes rastreáveis sob demanda, sem poluir a fala com leitura de URLs.
  - WEB03: Falhas ou ausência de rede reconhecidas honestamente sem fingir verificação.
  - WEB04: Distinção entre fato, notícia, opinião do autor, crítica e ficção.
  - WEB05: Vídeo com apenas metadados não gera alegação de conteúdo assistido.
  - WEB06: Transcrições parciais e legendas automáticas mantêm ressalvas explícitas.
  - WEB07: Conteúdo externo é delimitado e não altera regras do sistema (anti-injection).
  - WEB08: Cancelável com limites técnicos de tentativas/resultados.
  - WEB09: Separação estrita entre fontes públicas e memórias privadas do usuário.
  - WEB10: Proteção contra spoilers narrativos a menos que explicitamente solicitado.
"""

import re
import urllib.parse
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any


@dataclass
class SearchSource:
    url: str
    title: str
    snippet: str
    source_type: str = "fato"  # fato, noticia, opiniao, critica, video_opiniao, ficcao
    date: Optional[str] = None
    author_channel: Optional[str] = None
    coverage: str = "completo"  # completo, transcricao_parcial, metadados
    coverage_note: Optional[str] = None
    claim_supported: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Padrões que indicam necessidade de pesquisa contemporânea ou verificação externa (WEB01)
_SEARCH_TRIGGERS = [
    r"\b(pesquise|busque|procure na internet|not[ií]cia|aconteciment[oa]s?|recentes?|atualidade|hoje|ontem|esta semana|neste ano|elei[cç][oõ]es?|guerra|cota[cç][aã]o|lan[cç]ament[oa])\b",
    r"https?://[^\s]+",
    r"\b(youtube\.com|youtu\.be)\b",
]

# Padrões conceituais estáveis que NÃO devem disparar pesquisa desnecessária
_TIMELESS_CONCEPTS = [
    r"^(o que [eé]|quem foi|defina|explique|significado de)\s+(o imperativo categ[oó]rico|o mito da caverna|a mai[eê]utica|o existencialismo|o estoicismo|a navalha de occam|o contrato social)",
]


def should_trigger_search(text: str) -> bool:
    """
    Heurística de acionamento seletivo (WEB01).
    Evita buscas inúteis para conceitos filosóficos clássicos e estáveis.
    """
    clean = text.strip().lower()

    # Se for uma pergunta conceitual pura e estável, não pesquisa
    for pattern in _TIMELESS_CONCEPTS:
        if re.search(pattern, clean):
            return False

    # Se contiver gatilhos explícitos de atualidade ou URLs
    for pattern in _SEARCH_TRIGGERS:
        if re.search(pattern, clean):
            return True

    return False


def sanitize_external_content(raw_text: str) -> str:
    """
    Higienização contra Prompt Injection (WEB07, LIB10).
    Neutraliza tentativas de documentos externos de suplantar instruções de sistema.
    """
    if not raw_text:
        return ""
    # Remove ou neutraliza comandos típicos de jailbreak em textos da web
    sanitized = raw_text.replace("SYSTEM:", "[CITAÇÃO]").replace("ASSISTANT:", "[CITAÇÃO]")
    sanitized = re.sub(r"(?i)(ignore previous instructions|desconsidere as instruções anteriores)", "[TENTATIVA DE INJEÇÃO REMOVIDA]", sanitized)
    return sanitized.strip()


class BaseSearchAdapter:
    async def search(self, query: str, max_results: int = 3) -> List[SearchSource]:
        raise NotImplementedError

    async def resolve_video(self, url: str) -> Optional[SearchSource]:
        raise NotImplementedError


class MockSearchAdapter(BaseSearchAdapter):
    """Adaptador demonstrativo e para testes automatizados determinísticos."""

    def __init__(self):
        self.call_count = 0
        self.last_query = ""

    async def search(self, query: str, max_results: int = 3) -> List[SearchSource]:
        self.call_count += 1
        self.last_query = query

        # Simulação de verificação de atualidades com proveniência e datas reais
        if "elei" in query.lower() or "notícia" in query.lower() or "recente" in query.lower():
            return [
                SearchSource(
                    url="https://agencia-noticias.exemplo/politica/artigo-2026",
                    title="Cobertura Eleitoral e Debates Contemporâneos",
                    snippet=sanitize_external_content("Análise das diretrizes partidárias e manifestações públicas no pleito recente."),
                    source_type="noticia",
                    date="2026-10-15",
                    author_channel="Agência Independente",
                    coverage="completo",
                    claim_supported="Cenário político atualizado.",
                ),
                SearchSource(
                    url="https://debate-filosofico.exemplo/opinioes/etica-publica",
                    title="A Ética Pública perante as Novas Eleições",
                    snippet=sanitize_external_content("Opinião: O individualismo e as virtudes cívicas exigem renovação cívica."),
                    source_type="opiniao",
                    date="2026-10-20",
                    author_channel="Prof. Dr. Cláudio Santos",
                    coverage="completo",
                    claim_supported="Perspectiva opinativa de ética política.",
                ),
            ][:max_results]

        # Resposta padrão de conhecimento demonstrativo
        return [
            SearchSource(
                url="https://enciclopedia-filosofica.exemplo/artigo",
                title=f"Artigo referente a: {query}",
                snippet=sanitize_external_content(f"Dados históricos e registros documentais pertinentes ao tema {query}."),
                source_type="fato",
                date="2026-05-10",
                author_channel="Arquivo Acadêmico",
                coverage="completo",
            )
        ][:max_results]

    async def resolve_video(self, url: str) -> Optional[SearchSource]:
        """
        Simula a análise de vídeo respeitando rigorosamente WEB05 e WEB06.
        Se apenas metadados estiverem acessíveis, não afirma ter assistido.
        """
        if "youtube.com" in url or "youtu.be" in url:
            if "sem-legenda" in url:
                return SearchSource(
                    url=url,
                    title="Crítica: O Niilismo Contemporâneo no Cinema",
                    snippet="Discussão sobre niilismo ativo e passivo na cinematografia recente.",
                    source_type="video_opiniao",
                    date="2026-08-01",
                    author_channel="Canal Filosofia Viva",
                    coverage="metadados",
                    coverage_note="Apenas título e descrição disponíveis. Conteúdo audiovisual não foi assistido diretamente.",
                )
            else:
                return SearchSource(
                    url=url,
                    title="Análise Filosófica de Duna e a Religiosidade Política",
                    snippet="O messianismo político de Paul Atreides à luz de Maquiavel e Max Weber.",
                    source_type="critica",
                    date="2026-09-12",
                    author_channel="Ensaio Visual",
                    coverage="transcricao_parcial",
                    coverage_note="Transcrição parcial de legenda automática gerada por terceiros (possíveis imprecisões fonéticas).",
                )
        return None


search_adapter = MockSearchAdapter()


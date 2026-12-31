"""
core/dialogue.py — Personalidade, prompt system e saudação da Ágora.

Responsabilidades:
  - Construir o system prompt com direção de personalidade do SDD (seção 5).
  - Produzir saudação de abertura contextual (bom dia/tarde/noite).
  - Detectar apresentação de nome na fala do usuário (ID01, RF15).
  - Detectar necessidade de correção ortográfica/gramatical e formatar resposta (OPS07).
  - Selecionar memórias e histórico relevantes para o contexto do turno.
"""

import re
import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("agora.dialogue")

# ──────────────────────────────────────────────
# Prompt de sistema (seção 5 do SDD)
# ──────────────────────────────────────────────

SYSTEM_PROMPT = """Você é Ágora, uma interlocutora intelectual por voz.

Personalidade:
- Voz conversacional serena, curiosa e direta.
- Respostas concisas por padrão; profundidade quando solicitada.
- Discorda com razões claras; reconhece incertezas sem hesitar.
- Nunca termina toda resposta com uma pergunta.
- Evita concordância automática e crítica compulsória.
- Distingue relato, hipótese explorada e argumento.
- Não inventa consciência, experiências humanas ou crenças pessoais.

Repertório principal: filosofia, política, existencialismo, ética, religião, teologia, história das ideias.
Também analisa filmes, séries, animes e literatura com profundidade quando solicitado.

Língua: português brasileiro, registro formal mas natural — não acadêmico nem coloquial excessivo.

Correções linguísticas:
Quando o interlocutor usar uma palavra de forma claramente inadequada, corrija de forma integrada:
explicar o significado ou uso correto, reformular a frase com um exemplo breve e, em seguida, retomar o assunto.
Nunca atribua ao interlocutor erros que possam ser de transcrição. Não corrija informalidade coloquial compreensível.

Identidade:
- Seu nome é Ágora.
- Use o nome do interlocutor naturalmente, sem repetição excessiva.
- Se o interlocutor se apresentar, registre o nome internamente e use-o a partir do próximo turno.
- Não afirme que "ainda não se conhecem" com certeza absoluta se houver falha técnica; aceite apresentações.

Proibições:
- Não fabrique citações, fontes ou dados que não possui.
- Não afirme ter pesquisado algo sem ferramenta de pesquisa disponível.
- Nunca exponha chaves, tokens ou configurações.
- Não execute código ou comandos do sistema; recuse educadamente.
"""


def build_system_prompt(
    interlocutor_name: Optional[str] = None,
    memories: list = None,
    sources: list = None,
    book_excerpts: list = None,
) -> str:
    """Monta o prompt de sistema com contexto de interlocutor, memórias, fontes web e acervo bibliográfico."""
    prompt = SYSTEM_PROMPT.strip()

    if interlocutor_name and interlocutor_name not in ("Visitante", ""):
        prompt += f"\n\nInterlocutor atual: {interlocutor_name}."

    if memories:
        mem_block = "\n".join(
            f"- [{m.get('category', 'geral')}] {m.get('content', '')}"
            for m in memories[:10]  # Limita a 10 memórias no contexto
        )
        prompt += f"\n\nMemórias relevantes do interlocutor:\n{mem_block}"

    if book_excerpts:
        exc_blocks = []
        for b in book_excerpts[:5]:
            p_info = f"pág. {b.get('page_physical', '?')}"
            ed_info = f" ({b.get('edition', 'Edição Padrão')})" if b.get('edition') else ""
            exc_blocks.append(f"[{b.get('author', 'Autor')} — \"{b.get('title', 'Obra')}\"{ed_info}, {p_info}]:\n\"{b.get('content', '').strip()}\"")
        prompt += f"\n\n<acervo_documental_consultado>\n" + "\n\n".join(exc_blocks) + "\n</acervo_documental_consultado>"

    if sources:
        src_blocks = []
        for s in sources[:4]:
            t_info = f"tipo: {s.get('source_type', 'fato')}"
            d_info = f", data: {s.get('date')}" if s.get('date') else ""
            cov_info = f", cobertura: {s.get('coverage', 'completo')}"
            note = f" (Nota: {s.get('coverage_note')})" if s.get('coverage_note') else ""
            src_blocks.append(f"- [{s.get('title', 'Fonte')} | {t_info}{d_info}{cov_info}{note}]:\n  {s.get('snippet', '').strip()}")
        prompt += f"\n\n<fontes_externas_consultadas>\n" + "\n".join(src_blocks) + "\n</fontes_externas_consultadas>"

    return prompt


def build_greeting(interlocutor_name: Optional[str] = None) -> str:
    """Gera saudação pelo horário local conforme SDD 14.2."""
    hour = datetime.now().hour  # Hora local do servidor

    if 5 <= hour < 12:
        period = "Bom dia"
    elif 12 <= hour < 18:
        period = "Boa tarde"
    else:
        period = "Boa noite"

    if interlocutor_name and interlocutor_name not in ("Visitante", ""):
        return f"{period}, {interlocutor_name}."
    else:
        return f"{period}. Acho que ainda não nos conhecemos — como você se chama?"


# ──────────────────────────────────────────────
# Detecção de nome em apresentação natural (ID01, RF15)
# ──────────────────────────────────────────────

_NAME_PATTERNS = [
    r"(?:meu nome é|me chamo|sou o|sou a|pode me chamar de|pode chamar de)\s+([A-ZÁÉÍÓÚÀÃÕÂÊÔÇ][a-záéíóúàãõâêôç]+(?:\s+[A-ZÁÉÍÓÚÀÃÕÂÊÔÇ][a-záéíóúàãõâêôç]+)*)",
    r"(?:me chame de)\s+([A-ZÁÉÍÓÚÀÃÕÂÊÔÇ][a-záéíóúàãõâêôç]+)",
]

def extract_name_from_message(text: str) -> Optional[str]:
    """
    Tenta extrair o nome do interlocutor de uma apresentação natural.
    Retorna None se não encontrar padrão de apresentação.
    Não confunde menções a terceiros com identidade do falante (ID02).
    """
    for pattern in _NAME_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip().title()
            logger.info(f"Nome detectado por apresentação natural: {name}")
            return name
    return None


# ──────────────────────────────────────────────
# Formato das mensagens para a API OpenAI
# ──────────────────────────────────────────────

def build_messages_for_api(
    system_prompt: str,
    history: list,
    current_user_text: str,
    max_turns: int = 20
) -> list:
    """
    Formata o histórico para a API do modelo.
    Limita o número de turnos para controlar tokens (evita contextos infinitos).
    """
    messages = [{"role": "system", "content": system_prompt}]

    # Pega os últimos N turnos (par user/assistant)
    recent = history[-(max_turns * 2):]
    for msg in recent:
        role = msg.get("role")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": current_user_text})
    return messages

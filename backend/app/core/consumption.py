"""
core/consumption.py — Rastreamento de tokens e custo estimado (OPS10, SDD 9).

Regras:
  - Mede consumo por turno (prompt_tokens, completion_tokens).
  - Mantém acumulado na sessão.
  - Não exige teto financeiro predefinido (fase de testes).
  - Não armazena conteúdo pessoal; apenas contagens numéricas.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("agora.consumption")

# Preços aproximados GPT-4o-mini (USD por 1M tokens) — apenas estimativa de tela
_COST_PER_1M_INPUT = 0.15
_COST_PER_1M_OUTPUT = 0.60


@dataclass
class TurnUsage:
    turn_id: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def estimated_cost_usd(self) -> float:
        return (
            self.prompt_tokens * _COST_PER_1M_INPUT / 1_000_000
            + self.completion_tokens * _COST_PER_1M_OUTPUT / 1_000_000
        )


@dataclass
class SessionConsumption:
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_turns: int = 0
    turns: list = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return self.total_prompt_tokens + self.total_completion_tokens

    @property
    def estimated_cost_usd(self) -> float:
        return (
            self.total_prompt_tokens * _COST_PER_1M_INPUT / 1_000_000
            + self.total_completion_tokens * _COST_PER_1M_OUTPUT / 1_000_000
        )

    def record_turn(self, usage: TurnUsage):
        self.turns.append(usage)
        self.total_prompt_tokens += usage.prompt_tokens
        self.total_completion_tokens += usage.completion_tokens
        self.total_turns += 1
        logger.info(
            f"Consumo turno {usage.turn_id}: "
            f"prompt={usage.prompt_tokens} completion={usage.completion_tokens} "
            f"custo≈USD {usage.estimated_cost_usd:.5f}"
        )

    def to_dict(self) -> dict:
        return {
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_tokens,
            "total_turns": self.total_turns,
            "estimated_cost_usd": round(self.estimated_cost_usd, 5),
        }

# Instância global da sessão (reiniciada com o processo)
session_consumption = SessionConsumption()

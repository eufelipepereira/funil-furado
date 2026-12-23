"""Modelos de dados do Funil Furado."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Message:
    """Uma mensagem de uma conversa exportada do WhatsApp."""

    when: datetime
    sender: str
    text: str
    is_media: bool = False

    @property
    def is_text(self) -> bool:
        return not self.is_media and bool(self.text.strip())


@dataclass
class Conversation:
    """Uma conversa (um arquivo .txt exportado)."""

    source: str  # nome do arquivo de origem
    messages: list[Message] = field(default_factory=list)

    @property
    def participants(self) -> list[str]:
        seen: list[str] = []
        for message in self.messages:
            if message.sender not in seen:
                seen.append(message.sender)
        return seen

    @property
    def started_at(self) -> datetime | None:
        return self.messages[0].when if self.messages else None

    @property
    def last_at(self) -> datetime | None:
        return self.messages[-1].when if self.messages else None


# Status principal de uma conversa (um por conversa, por prioridade).
STATUS_LABELS = {
    "venda_fechada": "Venda fechada",
    "cliente_sem_resposta": "Cliente sem resposta",
    "objecao_abandonada": "Objeção abandonada",
    "orcamento_sem_followup": "Orçamento sem follow-up",
    "fora_do_horario": "Fora do horário",
    "resposta_lenta": "Resposta lenta",
    "em_aberto": "Em aberto",
}

# Status que contam como vazamento (venda que escapou ou está escapando).
LEAK_STATUSES = {
    "cliente_sem_resposta",
    "objecao_abandonada",
    "orcamento_sem_followup",
    "fora_do_horario",
    "resposta_lenta",
}


@dataclass
class ConversationAnalysis:
    """Resultado da classificação de uma conversa."""

    source: str
    client: str
    status: str
    signals: list[str] = field(default_factory=list)
    first_response_minutes: float | None = None
    last_message_at: datetime | None = None
    last_client_text: str = ""
    intent_score: int = 0
    message_count: int = 0

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    @property
    def is_leak(self) -> bool:
        return self.status in LEAK_STATUSES

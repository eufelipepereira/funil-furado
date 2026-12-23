"""Classificação determinística das conversas e métricas agregadas.

Tudo aqui é regra explícita — nada de IA na v1. Isso é de propósito:
o lojista precisa confiar no número, e regra dá para auditar. O ponto
de extensão para um classificador de intenção com IA (opcional, local
ou via API que o próprio usuário configurar) é a função
``classify_conversation``: ela recebe a conversa e devolve status +
sinais; um classificador novo pode complementar os sinais sem mudar
o resto do pipeline.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from datetime import datetime

from .models import (
    LEAK_STATUSES,
    STATUS_LABELS,
    Conversation,
    ConversationAnalysis,
    Message,
)
from .parser import normalize

# --- Sinais textuais (comparados sem acento, em minúsculas) ----------------

CLOSED_MARKERS = (
    "pix pago",
    "paguei o pix",
    "pagamento confirmado",
    "pagamento feito",
    "pedido confirmado",
    "pedido fechado",
    "fechado entao",
    "fechado!",
    "pode entregar",
    "pode mandar entregar",
    "comprovante enviado",
    "te mandei o comprovante",
    "endereco de entrega e",
    "meu endereco e",
)

OBJECTION_MARKERS = (
    "ta caro",
    "muito caro",
    "achei caro",
    "vou pensar",
    "depois eu vejo",
    "depois te falo",
    "vou ver com",
    "preciso pensar",
    "agora nao da",
    "mes que vem",
    "semana que vem eu vejo",
)

PRICE_ASK_MARKERS = (
    "quanto custa",
    "quanto e",
    "qual o preco",
    "qual o valor",
    "preco?",
    "valor?",
    "quanto sai",
    "quanto fica",
)

PIX_MARKERS = ("pix", "chave pix", "manda o pix", "passa o pix")
ADDRESS_MARKERS = ("endereco", "entrega", "entregam", "frete", "motoboy", "retirar")

_PRICE_RE = re.compile(r"r\$\s*[\d.,]+")


@dataclass
class AnalysisConfig:
    store_name: str
    ticket: float = 80.0
    slow_response_minutes: float = 60.0
    business_start_hour: int = 8
    business_end_hour: int = 18
    assumed_conversion: float = 0.30  # fração dos vazamentos que viraria venda


def _is_store(message: Message, store_key: str) -> bool:
    return normalize(message.sender) == store_key


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)


def classify_conversation(
    conversation: Conversation, config: AnalysisConfig
) -> ConversationAnalysis:
    store_key = normalize(config.store_name)
    messages = conversation.messages
    store_msgs = [m for m in messages if _is_store(m, store_key)]
    client_msgs = [m for m in messages if not _is_store(m, store_key)]

    client = client_msgs[0].sender if client_msgs else "(desconhecido)"
    signals: list[str] = []

    full_text = normalize("\n".join(m.text for m in messages if m.is_text))
    client_text = normalize("\n".join(m.text for m in client_msgs if m.is_text))

    # Tempo de primeira resposta da loja a partir da primeira msg do cliente.
    first_response: float | None = None
    if client_msgs and store_msgs:
        first_client = client_msgs[0].when
        replies = [m.when for m in store_msgs if m.when >= first_client]
        if replies:
            first_response = (min(replies) - first_client).total_seconds() / 60

    closed = _contains_any(full_text, CLOSED_MARKERS)
    if closed:
        signals.append("sinal de venda fechada")

    never_replied = bool(client_msgs) and not store_msgs
    last_is_client = bool(messages) and not _is_store(messages[-1], store_key)
    unanswered = never_replied or (last_is_client and bool(client_msgs))
    if never_replied:
        signals.append("loja nunca respondeu")
    elif last_is_client:
        signals.append("última mensagem do cliente sem resposta")

    slow = first_response is not None and first_response > config.slow_response_minutes
    if slow:
        signals.append(
            f"primeira resposta em {first_response:.0f} min "
            f"(limite: {config.slow_response_minutes:.0f} min)"
        )

    # Objeção do cliente sem contorno da loja depois dela. Responder
    # "entendo, qualquer coisa chama" não é contorno: contorno tem
    # condição, desconto, parcelamento ou alternativa.
    counter_markers = (
        "desconto", "parcela", "promocao", "consigo", "condicao",
        "oferta", "facilito", "outro modelo", "mais em conta",
    )
    objection_abandoned = False
    for i, message in enumerate(messages):
        if _is_store(message, store_key) or not message.is_text:
            continue
        if _contains_any(normalize(message.text), OBJECTION_MARKERS):
            later_store_text = normalize(
                "\n".join(
                    m.text for m in messages[i + 1:]
                    if _is_store(m, store_key) and m.is_text
                )
            )
            if not _contains_any(later_store_text, counter_markers):
                objection_abandoned = True
    if objection_abandoned:
        signals.append("objeção sem contorno da loja")

    # Loja mandou preço e a conversa morreu com a loja falando por último,
    # sem venda fechada: faltou follow-up.
    store_sent_price = any(
        _PRICE_RE.search(normalize(m.text)) for m in store_msgs if m.is_text
    )
    quote_no_followup = (
        store_sent_price and not last_is_client and not closed and bool(client_msgs)
    )
    if quote_no_followup:
        signals.append("preço enviado e conversa morreu sem follow-up")

    # Primeira mensagem do cliente fora do horário comercial, respondida
    # só no dia seguinte ou nunca.
    outside_hours = False
    if client_msgs:
        first = client_msgs[0]
        hour = first.when.hour
        if hour < config.business_start_hour or hour >= config.business_end_hour:
            if never_replied:
                outside_hours = True
            elif store_msgs:
                first_reply = min(
                    (m.when for m in store_msgs if m.when >= first.when),
                    default=None,
                )
                if first_reply is None or first_reply.date() > first.when.date():
                    outside_hours = True
    if outside_hours:
        signals.append("chegou fora do horário e só foi atendido depois")

    # Status principal, por prioridade: fechada > vazamentos mais graves.
    if closed:
        status = "venda_fechada"
    elif unanswered:
        status = "cliente_sem_resposta"
    elif objection_abandoned:
        status = "objecao_abandonada"
    elif quote_no_followup:
        status = "orcamento_sem_followup"
    elif outside_hours:
        status = "fora_do_horario"
    elif slow:
        status = "resposta_lenta"
    else:
        status = "em_aberto"

    # Pontos de intenção para ordenar a lista de recuperação.
    intent = 0
    if _contains_any(client_text, PIX_MARKERS):
        intent += 3
        signals.append("pediu Pix")
    if _contains_any(client_text, PRICE_ASK_MARKERS):
        intent += 2
        signals.append("perguntou preço")
    if _contains_any(client_text, ADDRESS_MARKERS):
        intent += 2
        signals.append("perguntou de entrega/endereço")
    if objection_abandoned:
        intent += 1
    if unanswered:
        intent += 2

    last_client_text = ""
    for message in reversed(client_msgs):
        if message.is_text:
            last_client_text = " ".join(message.text.split())[:160]
            break

    return ConversationAnalysis(
        source=conversation.source,
        client=client,
        status=status,
        signals=signals,
        first_response_minutes=first_response,
        last_message_at=conversation.last_at,
        last_client_text=last_client_text,
        intent_score=intent,
        message_count=len(messages),
    )


@dataclass
class Report:
    store_name: str
    generated_from: str
    reference_at: datetime | None
    config: AnalysisConfig
    analyses: list[ConversationAnalysis] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.analyses)

    @property
    def by_status(self) -> dict[str, int]:
        counts = {status: 0 for status in STATUS_LABELS}
        for analysis in self.analyses:
            counts[analysis.status] = counts.get(analysis.status, 0) + 1
        return counts

    @property
    def leaks(self) -> list[ConversationAnalysis]:
        return [a for a in self.analyses if a.is_leak]

    @property
    def unanswered_percent(self) -> float:
        if not self.total:
            return 0.0
        return 100 * self.by_status.get("cliente_sem_resposta", 0) / self.total

    @property
    def response_times(self) -> list[float]:
        return [
            a.first_response_minutes
            for a in self.analyses
            if a.first_response_minutes is not None
        ]

    @property
    def mean_response_minutes(self) -> float | None:
        times = self.response_times
        return statistics.fmean(times) if times else None

    @property
    def median_response_minutes(self) -> float | None:
        times = self.response_times
        return statistics.median(times) if times else None

    @property
    def gross_leaked_value(self) -> float:
        """Teto bruto: cada vazamento valendo um ticket médio."""
        return len(self.leaks) * self.config.ticket

    @property
    def estimated_leaked_value(self) -> float:
        """Estimativa aplicando a taxa de conversão assumida."""
        return self.gross_leaked_value * self.config.assumed_conversion

    @property
    def recovery_list(self) -> list[ConversationAnalysis]:
        """Quem chamar de volta: intenção primeiro, recência como desempate."""
        candidates = [
            a for a in self.analyses if a.status in LEAK_STATUSES or a.status == "em_aberto"
        ]

        def recency(a: ConversationAnalysis) -> float:
            if a.last_message_at is None or self.reference_at is None:
                return 0.0
            days = (self.reference_at - a.last_message_at).total_seconds() / 86400
            return max(0.0, 7 - days)  # bônus decai em uma semana

        return sorted(
            candidates,
            key=lambda a: (a.intent_score + recency(a) / 10, a.last_message_at or datetime.min),
            reverse=True,
        )


def analyze(
    conversations: list[Conversation], config: AnalysisConfig, source: str = ""
) -> Report:
    analyses = [classify_conversation(c, config) for c in conversations]
    reference = max(
        (c.last_at for c in conversations if c.last_at is not None), default=None
    )
    return Report(
        store_name=config.store_name,
        generated_from=source,
        reference_at=reference,
        config=config,
        analyses=analyses,
    )

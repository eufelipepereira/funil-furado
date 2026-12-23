"""Parser de conversas exportadas do WhatsApp.

Formatos reais de exportação suportados:

- Android / formato brasileiro:  ``23/12/2026 14:32 - Nome: mensagem``
- iPhone:                        ``[23/12/2026, 14:32:05] Nome: mensagem``
- Variantes 12h:                 ``23/12/2026 2:32 PM - Nome: mensagem``
                                 ``[23/12/2026, 2:32:05 p.m.] Nome: mensagem``
- Datas com ano de 2 dígitos:    ``23/12/26 14:32 - Nome: mensagem``

Mensagens multilinha são juntadas à mensagem anterior. Mensagens de
sistema (criptografia de ponta a ponta, mudança de número, etc.) são
ignoradas. Mídia omitida vira uma mensagem marcada como mídia: ela
conta como resposta, mas não entra na classificação de texto.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path

from .models import Conversation, Message

# 23/12/2026 14:32 - resto   |   23/12/2026, 2:32 PM - resto
_ANDROID_RE = re.compile(
    r"^(\d{1,2})/(\d{1,2})/(\d{2,4}),?\s+"
    r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp]\.?[Mm]\.?)?\s*-\s*(.*)$"
)
# [23/12/2026, 14:32:05] resto   |   [23/12/2026, 2:32:05 p.m.] resto
_IOS_RE = re.compile(
    r"^\[(\d{1,2})/(\d{1,2})/(\d{2,4}),?\s+"
    r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp]\.?[Mm]\.?)?\]\s*(.*)$"
)

_MEDIA_MARKERS = {
    "<midia oculta>",
    "<media omitted>",
    "midia oculta",
    "imagem omitida",
    "video omitido",
    "audio omitido",
    "documento omitido",
    "figurinha omitida",
}

_SYSTEM_MARKERS = (
    "criptografia de ponta a ponta",
    "end-to-end encrypted",
    "mudou seu numero",
    "changed their phone number",
    "criou o grupo",
    "created group",
    "adicionou voce",
    "saiu do grupo",
    "left the group",
)


def normalize(text: str) -> str:
    """Minúsculas e sem acento, para comparar do jeito que o cliente escreve."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _to_datetime(
    day: str, month: str, year: str, hour: str, minute: str,
    second: str | None, ampm: str | None,
) -> datetime | None:
    d, m, y = int(day), int(month), int(year)
    # Exportações brasileiras são dd/mm. Se o segundo número não pode ser
    # mês, a exportação veio em mm/dd (aparelho em inglês): troca.
    if m > 12 and d <= 12:
        d, m = m, d
    if y < 100:
        y += 2000
    h, mi, s = int(hour), int(minute), int(second or 0)
    if ampm:
        marker = normalize(ampm).replace(".", "")
        if marker == "pm" and h < 12:
            h += 12
        elif marker == "am" and h == 12:
            h = 0
    try:
        return datetime(y, m, d, h, mi, s)
    except ValueError:
        return None


def _is_system(text: str) -> bool:
    normalized = normalize(text)
    return any(marker in normalized for marker in _SYSTEM_MARKERS)


def _is_media(text: str) -> bool:
    return normalize(text.strip()) in _MEDIA_MARKERS


def parse_conversation(text: str, source: str = "") -> Conversation:
    """Transforma o texto exportado de uma conversa em mensagens."""
    conversation = Conversation(source=source)
    current: Message | None = None

    for raw_line in text.splitlines():
        line = raw_line.rstrip("\n").rstrip("\r")
        match = _ANDROID_RE.match(line) or _IOS_RE.match(line)
        if match:
            when = _to_datetime(*match.groups()[:7])
            rest = match.group(8)
            if when is None:
                continue
            sender, sep, body = rest.partition(": ")
            if not sep or _is_system(rest):
                # Mensagem de sistema: sem "Nome: texto" ou aviso conhecido.
                current = None
                continue
            current = Message(
                when=when,
                sender=sender.strip(),
                text=body.strip(),
                is_media=_is_media(body),
            )
            conversation.messages.append(current)
        elif current is not None and line.strip():
            # Continuação de mensagem multilinha.
            current.text = f"{current.text}\n{line.strip()}"
            current.is_media = _is_media(current.text)
    return conversation


def load_conversations(path: str | Path) -> list[Conversation]:
    """Carrega um .txt ou todos os .txt de uma pasta (uma conversa por arquivo)."""
    root = Path(path)
    if root.is_dir():
        files = sorted(root.glob("*.txt"))
        if not files:
            raise FileNotFoundError(f"nenhum arquivo .txt em {root}")
    elif root.is_file():
        files = [root]
    else:
        raise FileNotFoundError(f"caminho não encontrado: {root}")

    conversations = []
    for file in files:
        text = file.read_text(encoding="utf-8-sig", errors="replace")
        conversation = parse_conversation(text, source=file.name)
        if conversation.messages:
            conversations.append(conversation)
    if not conversations:
        raise ValueError(
            "nenhuma conversa reconhecida: confira se os arquivos são "
            "exportações do WhatsApp (.txt)"
        )
    return conversations

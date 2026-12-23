"""Relatórios HTML e JSON — sem nenhuma dependência externa."""

from __future__ import annotations

import html
import json
from datetime import datetime

from .analysis import Report
from .models import STATUS_LABELS

_STATUS_COLORS = {
    "venda_fechada": "#1a7f37",
    "cliente_sem_resposta": "#cf222e",
    "objecao_abandonada": "#bc4c00",
    "orcamento_sem_followup": "#9a6700",
    "fora_do_horario": "#8250df",
    "resposta_lenta": "#0969da",
    "em_aberto": "#57606a",
}


def format_brl(value: float) -> str:
    text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {text}"


def format_minutes(minutes: float | None) -> str:
    if minutes is None:
        return "—"
    if minutes < 60:
        return f"{minutes:.0f} min"
    hours, rest = divmod(int(round(minutes)), 60)
    return f"{hours}h{rest:02d}" if rest else f"{hours}h"


def format_age(when: datetime | None, reference: datetime | None) -> str:
    if when is None or reference is None:
        return "—"
    delta = reference - when
    days = delta.days
    if days >= 2:
        return f"há {days} dias"
    if days == 1:
        return "há 1 dia"
    hours = delta.seconds // 3600
    if hours >= 1:
        return f"há {hours}h"
    minutes = max(1, delta.seconds // 60)
    return f"há {minutes} min"


def report_to_dict(report: Report) -> dict:
    return {
        "loja": report.store_name,
        "origem": report.generated_from,
        "referencia": report.reference_at.isoformat() if report.reference_at else None,
        "configuracao": {
            "ticket_medio": report.config.ticket,
            "limite_resposta_min": report.config.slow_response_minutes,
            "horario_comercial": [
                report.config.business_start_hour,
                report.config.business_end_hour,
            ],
            "conversao_assumida": report.config.assumed_conversion,
        },
        "resumo": {
            "total_conversas": report.total,
            "por_categoria": report.by_status,
            "vazamentos": len(report.leaks),
            "percentual_sem_resposta": round(report.unanswered_percent, 1),
            "tempo_medio_primeira_resposta_min": (
                round(report.mean_response_minutes, 1)
                if report.mean_response_minutes is not None
                else None
            ),
            "tempo_mediano_primeira_resposta_min": (
                round(report.median_response_minutes, 1)
                if report.median_response_minutes is not None
                else None
            ),
            "valor_vazado_bruto_estimado": round(report.gross_leaked_value, 2),
            "valor_vazado_estimado": round(report.estimated_leaked_value, 2),
            "observacao": (
                "Estimativa: vazamentos x ticket médio x taxa de conversão "
                "assumida. Não é receita comprovada."
            ),
        },
        "recuperacao": [
            {
                "cliente": a.client,
                "status": a.status,
                "sinais": a.signals,
                "ultima_mensagem": a.last_client_text,
                "parou": format_age(a.last_message_at, report.reference_at),
                "pontos_intencao": a.intent_score,
            }
            for a in report.recovery_list
        ],
        "conversas": [
            {
                "arquivo": a.source,
                "cliente": a.client,
                "status": a.status,
                "sinais": a.signals,
                "mensagens": a.message_count,
                "primeira_resposta_min": (
                    round(a.first_response_minutes, 1)
                    if a.first_response_minutes is not None
                    else None
                ),
                "ultima_mensagem_em": (
                    a.last_message_at.isoformat() if a.last_message_at else None
                ),
            }
            for a in report.analyses
        ],
    }


def render_json(report: Report) -> str:
    return json.dumps(report_to_dict(report), ensure_ascii=False, indent=2)


def render_html(report: Report) -> str:
    esc = html.escape
    by_status = report.by_status
    max_count = max(by_status.values(), default=1) or 1

    bars = "".join(
        f"""
        <div class="bar-row">
          <span class="bar-label">{esc(STATUS_LABELS[status])}</span>
          <span class="bar-track"><span class="bar-fill"
            style="width:{100 * count / max_count:.0f}%;background:{_STATUS_COLORS[status]}"></span></span>
          <span class="bar-count">{count}</span>
        </div>"""
        for status, count in by_status.items()
    )

    recovery_rows = "".join(
        f"""
        <tr>
          <td><strong>{esc(a.client)}</strong></td>
          <td><span class="chip" style="background:{_STATUS_COLORS[a.status]}">{esc(a.status_label)}</span></td>
          <td>{esc(a.last_client_text or "—")}</td>
          <td>{esc(format_age(a.last_message_at, report.reference_at))}</td>
          <td>{esc(", ".join(a.signals))}</td>
        </tr>"""
        for a in report.recovery_list
    ) or '<tr><td colspan="5">Ninguém para recuperar. 🎉</td></tr>'

    conversation_rows = "".join(
        f"""
        <tr>
          <td>{esc(a.client)}</td>
          <td><span class="chip" style="background:{_STATUS_COLORS[a.status]}">{esc(a.status_label)}</span></td>
          <td>{a.message_count}</td>
          <td>{esc(format_minutes(a.first_response_minutes))}</td>
          <td>{esc(", ".join(a.signals) or "—")}</td>
        </tr>"""
        for a in report.analyses
    )

    reference = (
        report.reference_at.strftime("%d/%m/%Y %H:%M") if report.reference_at else "—"
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Funil Furado — {esc(report.store_name)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         margin: 0; background: #f6f8fa; color: #1f2328; }}
  main {{ max-width: 980px; margin: 0 auto; padding: 32px 20px 64px; }}
  h1 {{ margin: 0 0 4px; font-size: 28px; }}
  .sub {{ color: #57606a; margin: 0 0 24px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px; margin-bottom: 24px; }}
  .card {{ background: #fff; border: 1px solid #d0d7de; border-radius: 12px;
           padding: 16px; }}
  .card .num {{ font-size: 26px; font-weight: 700; }}
  .card .lbl {{ color: #57606a; font-size: 13px; margin-top: 2px; }}
  .card.alerta .num {{ color: #cf222e; }}
  section {{ background: #fff; border: 1px solid #d0d7de; border-radius: 12px;
             padding: 20px; margin-bottom: 20px; }}
  h2 {{ margin: 0 0 14px; font-size: 19px; }}
  .bar-row {{ display: flex; align-items: center; gap: 10px; margin: 7px 0; }}
  .bar-label {{ width: 200px; font-size: 14px; }}
  .bar-track {{ flex: 1; background: #eaeef2; border-radius: 6px; height: 16px; }}
  .bar-fill {{ display: block; height: 16px; border-radius: 6px; min-width: 2px; }}
  .bar-count {{ width: 32px; text-align: right; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #eaeef2;
            vertical-align: top; }}
  th {{ color: #57606a; font-size: 12px; text-transform: uppercase;
        letter-spacing: .04em; }}
  .chip {{ color: #fff; border-radius: 999px; padding: 2px 10px; font-size: 12px;
           font-weight: 600; white-space: nowrap; }}
  .nota {{ color: #57606a; font-size: 13px; line-height: 1.5; }}
  footer {{ color: #57606a; font-size: 13px; text-align: center; }}
</style>
</head>
<body>
<main>
  <h1>🕳️ Funil Furado — {esc(report.store_name)}</h1>
  <p class="sub">{report.total} conversas analisadas · última mensagem em {esc(reference)} ·
     análise 100% local, nenhuma conversa saiu deste computador</p>

  <div class="cards">
    <div class="card alerta"><div class="num">{len(report.leaks)}</div>
      <div class="lbl">vazamentos encontrados</div></div>
    <div class="card alerta"><div class="num">{format_brl(report.estimated_leaked_value)}</div>
      <div class="lbl">valor vazado estimado*</div></div>
    <div class="card"><div class="num">{report.unanswered_percent:.0f}%</div>
      <div class="lbl">clientes sem resposta</div></div>
    <div class="card"><div class="num">{esc(format_minutes(report.median_response_minutes))}</div>
      <div class="lbl">tempo mediano de 1ª resposta</div></div>
    <div class="card"><div class="num">{by_status.get("venda_fechada", 0)}</div>
      <div class="lbl">vendas fechadas</div></div>
  </div>

  <section>
    <h2>Para onde as vendas escaparam</h2>
    {bars}
    <p class="nota">*Estimativa: {len(report.leaks)} vazamentos × ticket médio de
    {format_brl(report.config.ticket)} × {report.config.assumed_conversion:.0%} de conversão
    assumida = {format_brl(report.estimated_leaked_value)} (teto bruto de
    {format_brl(report.gross_leaked_value)} se todos fechassem). É uma estimativa
    para dimensionar o problema, não receita comprovada.</p>
  </section>

  <section>
    <h2>📞 Quem chamar de volta</h2>
    <table>
      <tr><th>Cliente</th><th>Situação</th><th>Última mensagem</th><th>Parou</th><th>Sinais</th></tr>
      {recovery_rows}
    </table>
  </section>

  <section>
    <h2>Todas as conversas</h2>
    <table>
      <tr><th>Cliente</th><th>Status</th><th>Msgs</th><th>1ª resposta</th><th>Sinais</th></tr>
      {conversation_rows}
    </table>
  </section>

  <footer>Gerado pelo Funil Furado · classificação por regras auditáveis, sem IA ·
  rode de novo depois de chamar a lista de volta e compare os números</footer>
</main>
</body>
</html>
"""

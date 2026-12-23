"""Interface de linha de comando do Funil Furado."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analysis import AnalysisConfig, analyze
from .parser import load_conversations
from .report import format_brl, format_minutes, render_html, render_json


def _parse_horario(value: str) -> tuple[int, int]:
    try:
        start, end = value.split("-")
        return int(start), int(end)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"horário inválido: {value!r} (use o formato 8-18)"
        ) from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="funil",
        description=(
            "Audita conversas exportadas do WhatsApp e mostra onde as "
            "vendas da tua loja escaparam. Roda 100% local."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analisar = sub.add_parser(
        "analisar", help="analisa um .txt ou uma pasta de conversas exportadas"
    )
    analisar.add_argument("caminho", help="arquivo .txt ou pasta com vários .txt")
    analisar.add_argument(
        "--loja", required=True, help='nome da loja como aparece nas conversas (ex.: "Loja da Ana")'
    )
    analisar.add_argument(
        "--ticket", type=float, default=80.0,
        help="ticket médio em reais para estimar o valor vazado (padrão: 80)",
    )
    analisar.add_argument(
        "--conversao", type=float, default=30.0,
        help="%% dos vazamentos que viraria venda, para a estimativa (padrão: 30)",
    )
    analisar.add_argument(
        "--limite-resposta", type=float, default=60.0, metavar="MIN",
        help="minutos para considerar a primeira resposta lenta (padrão: 60)",
    )
    analisar.add_argument(
        "--horario", type=_parse_horario, default=(8, 18), metavar="INICIO-FIM",
        help="horário comercial, ex.: 8-18 (padrão: 8-18)",
    )
    analisar.add_argument("--html", help="salva o relatório HTML neste caminho")
    analisar.add_argument("--json", help="salva o relatório JSON neste caminho")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "analisar":
        try:
            conversations = load_conversations(args.caminho)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 2

        config = AnalysisConfig(
            store_name=args.loja,
            ticket=args.ticket,
            slow_response_minutes=args.limite_resposta,
            business_start_hour=args.horario[0],
            business_end_hour=args.horario[1],
            assumed_conversion=args.conversao / 100,
        )
        report = analyze(conversations, config, source=str(args.caminho))

        print(f"Funil Furado · {report.store_name}")
        print(f"Conversas analisadas: {report.total}")
        for status, count in report.by_status.items():
            if count:
                label = next(
                    a.status_label for a in report.analyses if a.status == status
                )
                print(f"  {label}: {count}")
        print(f"Clientes sem resposta: {report.unanswered_percent:.0f}%")
        print(
            "Primeira resposta (mediana): "
            f"{format_minutes(report.median_response_minutes)}"
        )
        print(
            f"Valor vazado estimado: {format_brl(report.estimated_leaked_value)} "
            f"(estimativa: {len(report.leaks)} vazamentos x ticket de "
            f"{format_brl(config.ticket)} x {config.assumed_conversion:.0%} de conversão)"
        )
        if report.recovery_list:
            print("\nQuem chamar de volta (primeiros da lista):")
            for analysis in report.recovery_list[:5]:
                print(
                    f"  - {analysis.client} [{analysis.status_label}] "
                    f"{analysis.last_client_text[:70]}"
                )

        if args.html:
            Path(args.html).parent.mkdir(parents=True, exist_ok=True)
            Path(args.html).write_text(render_html(report), encoding="utf-8")
            print(f"\nRelatório HTML salvo em {args.html}")
        if args.json:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(render_json(report), encoding="utf-8")
            print(f"Relatório JSON salvo em {args.json}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

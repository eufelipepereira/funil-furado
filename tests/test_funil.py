"""Testes do parser e da classificação do Funil Furado."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from funil_furado.analysis import AnalysisConfig, analyze, classify_conversation
from funil_furado.parser import parse_conversation

LOJA = "Loja da Ana"


def classify(text: str, **kwargs):
    config = AnalysisConfig(store_name=LOJA, **kwargs)
    return classify_conversation(parse_conversation(text, source="teste.txt"), config)


class TestParser(unittest.TestCase):
    def test_formato_android_brasileiro(self):
        conv = parse_conversation(
            "23/12/2026 14:32 - Maria: Oi, tudo bem?\n"
            "23/12/2026 14:33 - Loja da Ana: Tudo! Como posso ajudar?"
        )
        self.assertEqual(len(conv.messages), 2)
        self.assertEqual(conv.messages[0].sender, "Maria")
        self.assertEqual(conv.messages[0].when.hour, 14)
        self.assertEqual(conv.messages[0].when.day, 23)

    def test_formato_ios_com_segundos(self):
        conv = parse_conversation(
            "[23/12/2026, 14:32:05] Maria: Oi!\n"
            "[23/12/2026, 14:33:10] Loja da Ana: Olá!"
        )
        self.assertEqual(len(conv.messages), 2)
        self.assertEqual(conv.messages[0].when.second, 5)

    def test_formato_12h_am_pm(self):
        conv = parse_conversation(
            "23/12/2026 2:32 PM - Maria: Boa tarde\n"
            "23/12/2026 12:05 AM - Maria: Boa madrugada"
        )
        self.assertEqual(conv.messages[0].when.hour, 14)
        self.assertEqual(conv.messages[1].when.hour, 0)

    def test_formato_12h_pm_com_pontos_ios(self):
        conv = parse_conversation("[23/12/2026, 2:32:05 p.m.] Maria: Oi")
        self.assertEqual(conv.messages[0].when.hour, 14)

    def test_ano_de_dois_digitos(self):
        conv = parse_conversation("23/12/26 14:32 - Maria: Oi")
        self.assertEqual(conv.messages[0].when.year, 2026)

    def test_mensagem_multilinha(self):
        conv = parse_conversation(
            "23/12/2026 14:32 - Maria: Oi, quero saber\n"
            "se tem no tamanho G\ne quanto custa\n"
            "23/12/2026 14:35 - Loja da Ana: Tem sim!"
        )
        self.assertEqual(len(conv.messages), 2)
        self.assertIn("tamanho G", conv.messages[0].text)
        self.assertIn("quanto custa", conv.messages[0].text)

    def test_mensagem_de_sistema_ignorada(self):
        conv = parse_conversation(
            "23/12/2026 14:30 - As mensagens são protegidas com a "
            "criptografia de ponta a ponta.\n"
            "23/12/2026 14:32 - Maria: Oi!"
        )
        self.assertEqual(len(conv.messages), 1)
        self.assertEqual(conv.messages[0].sender, "Maria")

    def test_midia_omitida_marcada(self):
        conv = parse_conversation(
            "23/12/2026 14:32 - Maria: <Mídia oculta>\n"
            "23/12/2026 14:33 - Loja da Ana: Recebi a foto!"
        )
        self.assertTrue(conv.messages[0].is_media)
        self.assertFalse(conv.messages[0].is_text)


class TestClassificacao(unittest.TestCase):
    def test_venda_fechada(self):
        result = classify(
            "22/12/2026 10:00 - Juliana: Quero o vestido M\n"
            "22/12/2026 10:05 - Loja da Ana: Sai por R$ 119,90, te mando o Pix\n"
            "22/12/2026 10:20 - Juliana: Pix pago!\n"
            "22/12/2026 10:24 - Loja da Ana: Pagamento confirmado, pedido confirmado!"
        )
        self.assertEqual(result.status, "venda_fechada")

    def test_cliente_sem_resposta_nunca_respondido(self):
        result = classify(
            "21/12/2026 11:40 - Carlos: Quanto custa a camiseta?\n"
            "21/12/2026 15:12 - Carlos: Alguém aí?"
        )
        self.assertEqual(result.status, "cliente_sem_resposta")
        self.assertIn("loja nunca respondeu", result.signals)

    def test_cliente_sem_resposta_ultima_mensagem(self):
        result = classify(
            "23/12/2026 09:15 - Fernanda: Tem a blusa?\n"
            "23/12/2026 09:20 - Loja da Ana: Tem sim, R$ 89,90\n"
            "23/12/2026 09:22 - Fernanda: Me passa a chave Pix que já pago"
        )
        self.assertEqual(result.status, "cliente_sem_resposta")
        self.assertIn("pediu Pix", result.signals)

    def test_orcamento_sem_followup(self):
        result = classify(
            "20/12/2026 14:30 - Roberto: Tem calça 42?\n"
            "20/12/2026 14:38 - Loja da Ana: Temos, sai por R$ 149,90\n"
            "20/12/2026 14:40 - Loja da Ana: Quer foto?"
        )
        self.assertEqual(result.status, "orcamento_sem_followup")

    def test_objecao_abandonada(self):
        result = classify(
            "21/12/2026 16:02 - Maria: Quanto custa o conjunto?\n"
            "21/12/2026 16:10 - Loja da Ana: Sai por R$ 249,90\n"
            "21/12/2026 16:14 - Maria: Tá caro, vou pensar\n"
            "21/12/2026 16:20 - Loja da Ana: Entendo, qualquer coisa chama!"
        )
        self.assertEqual(result.status, "objecao_abandonada")

    def test_objecao_com_contorno_nao_e_abandonada(self):
        result = classify(
            "21/12/2026 16:02 - Maria: Quanto custa o conjunto?\n"
            "21/12/2026 16:10 - Loja da Ana: Sai por R$ 249,90\n"
            "21/12/2026 16:14 - Maria: Tá caro, vou pensar\n"
            "21/12/2026 16:20 - Loja da Ana: Consigo parcelar em 3x sem juros, te ajuda?\n"
            "21/12/2026 16:25 - Maria: Ajuda sim, vou passar aí"
        )
        self.assertNotEqual(result.status, "objecao_abandonada")

    def test_fora_do_horario(self):
        result = classify(
            "22/12/2026 22:41 - Paulo: Tem tênis 41?\n"
            "23/12/2026 09:05 - Loja da Ana: Bom dia! Temos sim\n"
            "23/12/2026 09:20 - Paulo: Passo aí hoje\n"
            "23/12/2026 09:22 - Loja da Ana: Combinado!"
        )
        self.assertEqual(result.status, "fora_do_horario")

    def test_resposta_lenta(self):
        result = classify(
            "23/12/2026 10:00 - Lúcia: Vocês fazem troca?\n"
            "23/12/2026 13:35 - Loja da Ana: Fazemos sim!\n"
            "23/12/2026 13:40 - Lúcia: Obrigada\n"
            "23/12/2026 13:42 - Loja da Ana: Imagina!"
        )
        self.assertEqual(result.status, "resposta_lenta")
        self.assertAlmostEqual(result.first_response_minutes, 215)

    def test_em_aberto(self):
        result = classify(
            "23/12/2026 15:10 - Beatriz: A saia tem quais cores?\n"
            "23/12/2026 15:14 - Loja da Ana: Preta, verde e terracota\n"
            "23/12/2026 15:16 - Beatriz: Tem G?\n"
            "23/12/2026 15:18 - Loja da Ana: Tem! Quer que eu separe?"
        )
        self.assertEqual(result.status, "em_aberto")


class TestMetricas(unittest.TestCase):
    def test_agregado_e_recuperacao(self):
        texts = [
            # sem resposta pedindo Pix (maior intenção)
            "23/12/2026 09:15 - Fernanda: Tem a blusa?\n"
            "23/12/2026 09:20 - Loja da Ana: Tem, R$ 89,90\n"
            "23/12/2026 09:22 - Fernanda: Me passa a chave Pix",
            # venda fechada
            "22/12/2026 10:00 - Juliana: Quero o vestido\n"
            "22/12/2026 10:20 - Juliana: Pix pago!\n"
            "22/12/2026 10:24 - Loja da Ana: Pagamento confirmado!",
            # sem resposta antiga
            "20/12/2026 11:40 - Carlos: Quanto custa a camiseta?",
        ]
        conversations = [parse_conversation(t, source=f"c{i}.txt") for i, t in enumerate(texts)]
        report = analyze(conversations, AnalysisConfig(store_name=LOJA, ticket=100))
        self.assertEqual(report.total, 3)
        self.assertEqual(report.by_status["cliente_sem_resposta"], 2)
        self.assertEqual(report.by_status["venda_fechada"], 1)
        self.assertEqual(len(report.leaks), 2)
        self.assertEqual(report.gross_leaked_value, 200)
        self.assertAlmostEqual(report.estimated_leaked_value, 60)
        # Quem pediu Pix vem primeiro na lista de recuperação.
        self.assertEqual(report.recovery_list[0].client, "Fernanda")


if __name__ == "__main__":
    unittest.main()

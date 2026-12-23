# Funil Furado 🕳️

**Descobre por onde as vendas escapam do teu WhatsApp.**

Todo dono de loja que vende pelo WhatsApp *sente* que perde venda: o
cliente que perguntou preço e sumiu, o orçamento que ninguém retomou,
a mensagem das 22h que só foi respondida no dia seguinte. Sentir não
resolve. O Funil Furado transforma esse achismo em número — e
em lista de quem chamar de volta hoje.

Ele lê as conversas exportadas do WhatsApp da tua loja, classifica
cada uma com regras auditáveis e devolve um relatório com os
vazamentos, o valor estimado que escapou e a fila de recuperação
ordenada por chance de fechar.

```
Funil Furado · Loja da Ana
Conversas analisadas: 8
  Venda fechada: 1
  Cliente sem resposta: 2
  Objeção abandonada: 1
  Orçamento sem follow-up: 1
  Fora do horário: 1
  Resposta lenta: 1
  Em aberto: 1
Clientes sem resposta: 25%
Valor vazado estimado: R$ 144,00

Quem chamar de volta:
  - Fernanda [Cliente sem resposta] É minha! Me passa a chave Pix que já pago agora.
  - Carlos [Cliente sem resposta] Alguém aí? Queria saber o preço e se tem no GG.
```

## Por que local?

Conversa de cliente é dado sensível: nome, telefone, endereço, o que
a pessoa compra. Por isso o Funil Furado roda **100% no teu
computador**:

- **Sem nuvem**: nenhuma conversa sai da tua máquina.
- **Sem IA na v1**: a classificação é regra explícita, dá para auditar
  por que cada conversa caiu em cada categoria.
- **Sem dependências**: só a biblioteca padrão do Python. Nada para
  instalar além do próprio projeto, nada ligando para servidor de
  ninguém.

## Como exportar as conversas do WhatsApp

Para cada conversa que tu quer auditar (uma conversa por arquivo):

**Android**

1. Abre a conversa no WhatsApp.
2. Toca nos três pontinhos → **Mais** → **Exportar conversa**.
3. Escolhe **Sem mídia**.
4. Salva o arquivo `.txt` numa pasta, ex.: `conversas/`.

**iPhone**

1. Abre a conversa no WhatsApp.
2. Toca no nome do contato no topo → rola até **Exportar conversa**.
3. Escolhe **Sem mídia**.
4. Salva o arquivo `.txt` na mesma pasta.

Repete para as conversas do período que tu quer auditar (as últimas
semanas, por exemplo). O nome da loja precisa ser o nome que aparece
como remetente nas conversas exportadas — é assim que a ferramenta
sabe quem é a loja e quem é o cliente.

## Instalação e uso

Requer Python 3.11+.

```bash
git clone https://github.com/eufelipepereira/funil-furado.git
cd funil-furado
pip install -e .

# analisa a pasta de conversas exportadas
funil analisar conversas/ --loja "Loja da Ana" --ticket 80 \
  --html relatorio.html --json relatorio.json
```

Opções:

| Opção | O que faz | Padrão |
|---|---|---|
| `--loja` | nome da loja como aparece nas conversas | obrigatório |
| `--ticket` | ticket médio em R$ para estimar o valor vazado | `80` |
| `--conversao` | % dos vazamentos que viraria venda na estimativa | `30` |
| `--limite-resposta` | minutos para a 1ª resposta contar como lenta | `60` |
| `--horario` | horário comercial, ex.: `8-18` | `8-18` |
| `--html` / `--json` | salva o relatório nesses formatos | — |

Sem `--html`/`--json`, o resumo sai direto no terminal. Também dá
para analisar um arquivo só: `funil analisar conversa.txt --loja "..."`.

Quer ver funcionando sem exportar nada? A pasta
[`examples/conversas/`](examples/conversas/) tem 8 conversas fictícias
de uma loja de roupas cobrindo cada categoria, e o
[`examples/relatorio-exemplo.html`](examples/relatorio-exemplo.html) é
o relatório gerado a partir delas.

## As categorias

Cada conversa recebe um status principal (por prioridade) e pode
acumular sinais:

- **Venda fechada** — sinais fortes de fechamento: Pix pago, pagamento
  ou pedido confirmado, endereço de entrega passado.
- **Cliente sem resposta** — a loja nunca respondeu, ou a última
  mensagem é do cliente esperando. É o vazamento mais caro: a pessoa
  estava ali, querendo.
- **Objeção abandonada** — "tá caro", "vou pensar", "depois eu vejo"
  sem contorno da loja depois. Responder "entendo, qualquer coisa
  chama" não conta como contorno.
- **Orçamento sem follow-up** — a loja mandou o preço e a conversa
  morreu sem ninguém voltar para retomar.
- **Fora do horário** — chegou fora do horário comercial e só foi
  atendido no dia seguinte (ou nunca).
- **Resposta lenta** — primeira resposta acima do limite configurado.
- **Em aberto** — conversa viva, sem vazamento detectado.

A **lista de recuperação** ordena quem chamar de volta por sinais de
intenção (pediu Pix vale mais que perguntou preço, que vale mais que
perguntou de entrega) e recência. O **valor vazado** é uma estimativa
declarada: vazamentos × ticket médio × taxa de conversão assumida.
Serve para dimensionar o problema, não é receita comprovada.

Detalhes das regras e de como estender:
[`docs/regras-de-classificacao.md`](docs/regras-de-classificacao.md).

## E o ProvaReal?

Este projeto é o par do
[ProvaReal](https://github.com/eufelipepereira/provareal), que faz
crash test em agentes de venda no WhatsApp **antes** da venda. O
Funil Furado audita **depois**: com conversa real, onde foi
que escapou. Um testa o agente, o outro confere o estrago.

## Estrutura

```
src/funil_furado/
  parser.py    # exportações do WhatsApp (Android, iPhone, 12h, multilinha)
  analysis.py  # classificação por regras, métricas e lista de recuperação
  report.py    # relatórios HTML e JSON
  cli.py       # interface de linha de comando
examples/      # conversas fictícias + relatório de exemplo
tests/         # testes (unittest, sem dependência extra)
```

## Roadmap

- [ ] Classificador de intenção com IA **opcional** (modelo local ou
      API configurada pelo próprio usuário) complementando as regras
- [ ] Importar CSV de sistemas de atendimento
- [ ] Comparar dois períodos (antes/depois de chamar a lista de volta)
- [ ] Tempo de resposta por atendente, para quem tem equipe
- [ ] Detectar conversa duplicada do mesmo cliente em arquivos separados

## Testes

```bash
python -m unittest discover -s tests -v
```

## Licença

MIT — usa, adapta e vende. Se o relatório te mostrar um vazamento
que tu não sabia que tinha, conta pra gente.

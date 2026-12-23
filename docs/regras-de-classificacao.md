# Regras de classificação

A classificação do Funil Furado é **determinística**: regras
explícitas sobre o texto e os horários das mensagens, comparadas sem
acento e em minúsculas (do jeito que o cliente escreve). Nada de IA
na v1 — o lojista precisa confiar no número, e regra dá para auditar.

## Como uma conversa é classificada

1. As mensagens são separadas entre **loja** (remetente igual ao
   `--loja`) e **cliente** (todo o resto).
2. Sinais são coletados: venda fechada, sem resposta, resposta lenta,
   objeção abandonada, orçamento sem follow-up, fora do horário,
   pediu Pix, perguntou preço, perguntou de entrega.
3. O **status principal** é o sinal mais grave, nesta prioridade:
   venda fechada → cliente sem resposta → objeção abandonada →
   orçamento sem follow-up → fora do horário → resposta lenta →
   em aberto. Os demais sinais continuam registrados no relatório.

## Decisões que valem conhecer

- **"Entendo, qualquer coisa chama" não é contorno de objeção.**
  Contorno precisa ter condição, desconto, parcelamento ou
  alternativa. Sem isso, a objeção conta como abandonada.
- **Mídia omitida conta como resposta, mas não como texto.** Se o
  cliente mandou uma foto e a loja respondeu, não é "sem resposta";
  mas a foto não entra na detecção de sinais.
- **A recência é relativa à última mensagem do conjunto analisado**,
  não ao relógio de hoje. Analisar exportações antigas não faz todo
  mundo parecer "parado há meses".
- **O valor vazado é estimativa declarada**: vazamentos × ticket
  médio (`--ticket`) × conversão assumida (`--conversao`, padrão
  30%). O relatório mostra também o teto bruto.

## Ponto de extensão: IA opcional

A função `classify_conversation` em
`src/funil_furado/analysis.py` é o ponto de extensão. Um
classificador de intenção com IA pode entrar como **complemento**:
receber a conversa, devolver sinais adicionais (ex.: "cliente
comparando com concorrente") e deixar as regras decidirem o status.
Duas condições para qualquer contribuição nessa linha:

1. **Opt-in explícito** — sem chave configurada pelo usuário, nada
   sai do computador. Privacidade é o recurso central do projeto.
2. **Regra continua mandando no status** — a IA sugere sinal, quem
   classifica é a regra auditável.

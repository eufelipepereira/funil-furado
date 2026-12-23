# Contribuindo

Obrigado pelo interesse! O Funil Furado é feito para lojas
brasileiras que vendem pelo WhatsApp, então contribuições que nascem
de conversa real de loja valem ouro.

## Rodando os testes

```bash
pip install -e .
python -m unittest discover -s tests -v
```

Só biblioteca padrão: se a tua contribuição precisa de uma dependência
externa, abre uma issue antes para a gente discutir — rodar em
qualquer computador, sem instalar nada além do Python, é um recurso
do projeto, não um acidente.

## Boas contribuições

- **Formatos de exportação novos**: se o teu WhatsApp exporta num
  formato que o parser não reconhece, abre uma issue com 2 ou 3
  linhas de exemplo (sem dados reais de cliente, por favor).
- **Sinais de classificação novos**: jeitos reais de cliente dizer
  "tá caro", "vou pensar", "manda o Pix" que as regras ainda não pegam.
- **Conversas de exemplo fictícias** cobrindo situações novas.

## Regras da casa

- Nunca commite conversa real de cliente, nem "anonimizada" pela
  metade. Exemplo é fictício, sempre.
- Classificação continua determinística e auditável: se não dá para
  explicar por que uma conversa caiu numa categoria, não entra.

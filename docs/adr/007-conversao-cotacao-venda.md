# ADR-007 — Conversão para reais com PTAX de venda

- **Status:** Aceito
- **Requisitos atendidos:** RF-15, RF-16

## Contexto

Os preços coletados estão em dólares, e as análises em reais precisam usar
uma cotação PTAX de fechamento identificável para cada data de preço.
RF-16 também requer a cotação aplicada para decompor a variação entre preço
e câmbio.

## Decisão:

Converter o preço em dólar para reais com a `cotacao_venda` da última PTAX de
fechamento cuja data seja menor ou igual à data do preço (ASOF). Registrar a
cotação utilizada em `cotacao_aplicada` e a data do boletim em `data_ptax`.

## Alternativas:

- Usar `cotacao_compra`. Rejeitada porque o exemplo da seção "Conversão para
  reais" do enunciado multiplica o preço em dólar pela `cotacao_venda`, e na
  seção "Desafio: a carteira do colecionador" quem compra uma carta compra
  dólar pela cotação de venda.
- Usar a média de `cotacao_compra` e `cotacao_venda`. Rejeitada pelos mesmos
  motivos: a média das duas não é a regra do projeto.
- Usar somente a PTAX da mesma data do preço. Rejeitada porque deixa sem
  cotação preços de sábado, domingo e feriado, mesmo havendo fechamento
  anterior disponível.

## Consequências

Preços de sábado, domingo e feriado usam a cotação de fechamento anterior
mais recente. Sem PTAX de fechamento anterior ou na mesma data, o valor em
reais fica nulo. `cotacao_aplicada` e `data_ptax` permitem rastrear e decompor
a conversão conforme RF-16.

A carteira, fora desta entrega, usa a cotação de venda na compra e a cotação
de compra na venda.

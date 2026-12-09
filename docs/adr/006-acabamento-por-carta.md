# ADR-006 — Seleção de acabamento por carta

- **Status:** Proposta para revisão
- **Requisitos relacionados:** RF-18, RF-19

## Contexto

A silver registra preços no grão produto × acabamento × dia, enquanto as
perguntas 2 e 4 contam cartas. Somar todas as linhas de acabamento contaria
uma carta mais de uma vez.

## Decisão:

Definir D0 como a primeira data com `market_price` não nulo em
`preco_diario`. Usando somente D0, para cada `product_id` selecionar o
acabamento com maior `market_price` em USD não nulo. Em caso de empate,
selecionar o menor `acabamento` em ordem lexicográfica.

Manter a seleção fixa para todo o período; não trocar acabamento quando faltar
preço em outra data. Se uma carta não tiver preço não nulo em D0, não recebe
acabamento selecionado e fica fora dos cálculos das perguntas 2 e 4. A seleção
é uma regra analítica, não altera os registros silver nem raw.

## Alternativas:

- Contar todas as linhas de acabamento: rejeitada porque duplica cartas nas
  agregações das perguntas 2 e 4.
- Escolher o acabamento separadamente em cada dia ou trocar quando faltar
  preço: rejeitada porque muda a série e pode usar observações posteriores
  para decidir a seleção.
- Usar a primeira linha na ordem recebida: rejeitada porque não define uma
  escolha estável entre execuções.

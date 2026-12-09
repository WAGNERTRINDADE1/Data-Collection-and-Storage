# ADR-004 — Classificação do tipo de produto

- **Status:** Hipótese
- **Requisito relacionado:** RF-06

## Contexto

Produtos selados, Code Cards e cartas promocionais podem não ter `Number`.
Usar somente esse campo para identificar cartas classifica incorretamente
produtos que têm `Rarity`, mas não têm `Number`.

Na resposta raw de produtos do TCGCSV para `group_id=24587`, coletada em
2026-12-07, havia 156 produtos: 24 sem `Rarity` e 32 sem `Number`. A regra
abaixo resulta em 132 produtos classificados como cartas e 24 como selados.
Os dados sustentam a regra como hipótese a validar, não como taxonomia
definitiva.

## Decisão:

Classificar como `selado` somente quando `extendedData` não contém nem uma
entrada chamada `Rarity` nem uma entrada chamada `Number`. Classificar como
`carta` em qualquer outro caso. Assim, Code Cards e cartas promocionais com
`Rarity` e sem `Number` continuam classificados como cartas.

## Alternativas:

- Classificar como `selado` sempre que `Number` estiver ausente. Rejeitada
  porque também classifica Code Cards e cartas promocionais sem `Number` como
  produtos selados.
- Classificar como `carta` somente quando `Number` estiver presente.
  Rejeitada pela mesma limitação para Code Cards e cartas promocionais.

## RF-06

A silver deve derivar `tipo_produto` dos metadados `Rarity` e `Number` conforme
a regra acima. Revisar esta hipótese quando houver evidência suficiente de
outras coleções ou de novos tipos de produto.

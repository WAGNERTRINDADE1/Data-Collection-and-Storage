# ADR-005 — Tipo do boletim PTAX

- **Status:** Aceito
- **Requisitos atendidos:** RF-08, RF-13

## Contexto

A API do Banco Central pode devolver `tipoBoletim` como `"Fechamento PTAX"`,
enquanto a página do projeto e o contrato comum da turma identificam o
boletim como `"Fechamento"`. A comparação exata com `"Fechamento"` não
reconhece a resposta real da API.

## Decisão:

Considerar boletim de fechamento qualquer registro cujo `tipoBoletim` comece
com `"Fechamento"`. A silver seleciona esse boletim e grava `"Fechamento"` na
coluna `boletim`, preservando o contrato comum da turma. O raw permanece
inalterado.

Para a correção de PTAX vazia em RF-13, a nova resposta autoriza a substituição
somente quando contém pelo menos um boletim cujo `tipoBoletim` começa com
`"Fechamento"`. Respostas com somente abertura e intermediários continuam
insuficientes.

## Alternativas:

- Exigir igualdade exata com `"Fechamento"`. Rejeitada porque não reconhece o
  valor `"Fechamento PTAX"` devolvido pela API.
- Gravar o valor original da API na coluna silver `boletim`. Rejeitada porque
  diverge do contrato comum da turma.

## Consequências

RF-08 e RF-13 usam o mesmo critério de identificação do fechamento. A silver
normaliza o rótulo, enquanto o raw conserva a resposta original da fonte.

# ADR-003 — Correção de resposta PTAX vazia

- **Status:** Aceito
- **Requisitos atendidos:** RF-04, RF-13

## Contexto

A coleta pode ocorrer antes da publicação do boletim de fechamento da PTAX.
Nesse caso, a resposta da fonte para a data tem `"value": []` e o raw recebe
`cotacao.json` sem boletins. Uma consulta posterior da mesma data pode trazer
os boletins publicados.

## Decisão

Autorizar a correção gravando novamente na mesma chave, conforme a regra do
projeto de corrigir erro por uma nova gravação na chave original. A exceção
vale somente para
`raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json`, quando o objeto
existente tem `"value": []` e a nova resposta PTAX da mesma data contém pelo
menos um boletim com `tipoBoletim` igual a `"Fechamento"`. Respostas com
boletins de abertura ou intermediários sem `Fechamento` não autorizam a
correção. Registrar no log os hashes SHA-256 antigo e novo.

Nenhuma outra chave raw pode ser substituída. A correção não se aplica se o
objeto existente já contém boletins ou se a nova resposta continua vazia.

## Alternativas

- Manter permanentemente a resposta vazia: rejeitada porque deixaria o raw sem
  os boletins publicados posteriormente para a mesma data.
- Corrigir ao receber qualquer boletim: rejeitada porque abertura ou
  intermediários não confirmam a cotação de fechamento necessária.
- Gravar os boletins em outra chave: rejeitada porque a correção deve manter o
  caminho contratado e não criar uma segunda chave para a mesma resposta.

## Consequências

RF-13 é uma exceção delimitada à regra geral de imutabilidade do raw. A
implementação e os testes devem confirmar a chave exata, as condições de
substituição, os hashes registrados e a preservação de todos os demais objetos.

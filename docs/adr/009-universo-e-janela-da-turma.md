# ADR-009 — Universo e janela da turma

- **Status:** Aceito
- **Requisitos atendidos:** RF-22, RF-23, RF-28, RF-29, RF-30
- **Objetivos atendidos:** OBJ-03, OBJ-04, OBJ-05

## Contexto

As perguntas 3, 4 por coleção e 5 comparam coleções da turma (`docs/enunciado.md`). As silvers dos colegas têm séries de tamanhos e períodos muito diferentes. Fatos lidos do bucket em 2026-12-10, em modo somente leitura:

- 13 coleções têm `silver/preco_diario`, com de 2 a 37 datas cada. Esta coleção (POR) tem 3 datas, de 07/12 a 09/12.
- Quatro coleções terminam antes de 07/12: 23473 (03/12), 23651 (06/12), 24269 (01/12) e 24380 (27/11).
- Em outros pontos o bucket não é uniforme: uma coleção tem silver sem raw (24448) e algumas têm tabelas extras na silver.

O OBJ-03 exige comparar coleções "no mesmo período e na mesma base". As perguntas 3 e 5 dependem de uma regra para escolher quem entra e quais datas contam.

## Decisão:

1. **Universo:** as coleções que têm `silver/preco_diario` no bucket na data do `rebuild`. Não há lista fixa de coleções além da tabela de nomes de referência.
2. **Janela comum:** começa na primeira data de `preco_diario` da silver desta coleção (hoje 2026-12-07) e vai até a maior data de `preco_diario` do universo.
3. **Primeiro e último dia:** em cada coleção, a primeira e a última data dentro da janela.
4. **Exclusão:** a coleção com menos de 2 datas na janela é excluída e aparece no dashboard como "excluída: motivo".
5. **Preço ausente na pergunta 3:** a coorte da coleção é fixa e formada pelas cartas com preço em todas as datas da coleção na janela, no mínimo 10 cartas. Abaixo disso a coleção sai só da pergunta 3, com motivo, e continua nas perguntas 4 e 5. Nada é interpolado nem substituído por zero. A seleção da coorte pela janela inteira é aceita. A justificativa está em RF-28 da `specs/spec_turma.md`.

## Alternativas:

- **Lista fixa de coleções.** Rejeitada porque exigiria manutenção manual e deixaria de fora coleções que passem a publicar silver.
- **Janela igual à interseção das datas de todas as coleções.** Rejeitada porque uma única coleção com poucas datas reduziria a janela de todas.
- **Cada coleção com a própria série completa.** Rejeitada porque o OBJ-03 pede o mesmo período e a mesma base, e coleções lançadas em anos diferentes não são comparáveis em janelas diferentes.
- **Janela a partir da data de lançamento de cada coleção.** Rejeitada pelo mesmo motivo, e porque a PTAX desta coleção só cobre a partir de 07/12.
- **Agregado nulo quando qualquer carta da coorte está sem preço** (regra de RF-18). Rejeitada para a turma porque uma carta sem preço apagaria o dia de uma coleção inteira.

## Consequências

- Com os dados de 2026-12-10, nove coleções entram (as que têm 2 ou mais datas a partir de 07/12) e quatro são excluídas. Só 23821 e POR têm 3 datas, então quase nenhum par passa o mínimo de 3 observações da pergunta 5.
- O universo, a janela e as exclusões mudam a cada `rebuild`, conforme o bucket. O resultado não é fixo entre execuções.
- O rótulo de data de cada coleção é aceito como está, com aviso no dashboard; a janela não o corrige.
- A coorte completa pode ficar pequena em séries com muitas lacunas. O mínimo é de 10 cartas; abaixo disso a coleção sai só da pergunta 3.
- A regra reutiliza a seleção de acabamento do ADR-006, que está "Proposta para revisão".

# ADR-010 — Leitura da silver dos pares

- **Status:** Aceito
- **Requisitos atendidos:** RF-24, RF-25, RF-26, RNF-06, RNF-09, RNF-10
- **Objetivos atendidos:** OBJ-03, OBJ-04, OBJ-05

## Contexto

As perguntas 3, 4 por coleção e 5 precisam dos preços e dos produtos das outras coleções da turma. O `AGENTS.md` permite ler o data lake da turma e só gravar no prefixo da coleção 24587 (RNF-03). O dashboard não recebe credenciais e lê só arquivos DuckDB locais (`specs/plan_gold.md`, ADR-008). O contrato da silver é comum à turma. Nos dados lidos em 2026-12-10, as 13 coleções cumprem o contrato mínimo de `preco_diario`. Duas têm uma coluna extra: `cadastro_retroativo` (23651) e `direct_low_price` (24325). Outras têm tabelas extras dentro de `silver/`, como `quarentena`, `datas_referencia` e `lacunas`.

## Decisão:

1. Ler `silver/preco_diario`, `silver/produto` e `silver/colecao` de cada coleção do universo (ADR-009) com boto3 e PyArrow, só com operações de leitura, no `rebuild`, e só as partições `data=` dentro da janela.
2. Selecionar apenas as colunas do contrato. Colunas e tabelas extras são ignoradas, com aviso nos limites do dado do dashboard.
3. Validar o schema de cada coleção. A coleção com schema fora do contrato é excluída, com o motivo registrado em `dim_colecao_turma`, e o `rebuild` continua. A coleção com moeda diferente de `USD` em qualquer linha também é excluída, com motivo.
4. Não gravar, apagar nem sobrescrever nenhuma chave fora dos prefixos da coleção 24587. Toda escrita da extensão fica em `gold/group_id=24587/turma/` e no `turma.duckdb` local, um arquivo novo. O `gold.duckdb` existente fica intocado.
5. O câmbio vem da silver desta coleção para todas as coleções (ADR-007). A silver dos colegas é lida só para preços, produtos e coleção.
6. O que vale é a silver: coleção com silver e sem raw (24448) entra normalmente.
7. O dashboard continua lendo só os arquivos locais `gold.duckdb` e `turma.duckdb`, sem S3.
8. A fase da turma roda por padrão no `rebuild`, e `--somente-propria` a desliga. Se a listagem do bucket falhar por inteiro, o `rebuild` termina com código 3, mantém a silver e a gold próprias gravadas e o `turma.duckdb` anterior intacto.

## Alternativas:

- **DuckDB com `httpfs` lendo o Parquet dos pares direto no lake.** Rejeitada porque o dashboard passaria a precisar de credenciais, o que o ADR-008 e o `plan_gold.md` evitam, e porque a validação por coleção e a exclusão sem derrubar o `rebuild` ficam mais simples em Python.
- **Reprocessar o raw dos pares para refazer a silver.** Rejeitada porque o raw da turma não é uniforme (por exemplo, `groups.json` ausente em várias coleções e uma coleção com silver sem raw) e porque o contrato comum é a silver.
- **Copiar a silver dos pares para o prefixo desta coleção.** Rejeitada porque duplicaria dados e aumentaria a escrita no bucket sem necessidade.
- **Falhar o `rebuild` inteiro quando uma coleção tem schema inválido.** Rejeitada porque uma coleção de terceiros derrubaria as entregas já funcionando desta coleção.

## Consequências

- O `rebuild` passa a depender de permissão de leitura nos prefixos dos pares (permitida pelo `AGENTS.md`) e demora mais com mais coleções. Por isso só as partições `data=` dentro da janela são lidas, e o tempo medido é registrado.
- A silver dos colegas não é auditada. A classificação de `tipo_produto` e de raridade segue a regra de cada colega, e não o ADR-004. O dashboard avisa isso.
- Colunas como `cadastro_retroativo` são ignoradas, com aviso no dashboard. Linhas retroativas podem entrar nos cálculos.
- Os testes usam fixtures sintéticas de 2 ou 3 coleções e o MinIO via Testcontainers, com skip sem Docker. Nenhum teste lê o S3 real (RNF-08).
- Nenhuma credencial aparece em arquivo, log ou mensagem de exclusão (RNF-09).
- O `gold.duckdb` continua com as seis tabelas, então a verificação do RF-21 em `specs/spec_gold.md` não muda. As três tabelas da turma ficam em `turma.duckdb`, e o dashboard passa a depender dos dois arquivos.

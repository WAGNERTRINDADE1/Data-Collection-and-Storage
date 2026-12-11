# Especificação — Extensão turma (perguntas 3, 4 por coleção e 5)

**Estado:** decisões fechadas pelo aluno em 2026-12-11 (tarefa T-27). Plano em `specs/plan_turma.md` e tarefas em `specs/tasks_turma.md`.

**Convenção:** os requisitos continuam a numeração das specs anteriores (RF-22 em diante e RNF-06 em diante). Cada requisito tem um critério de aceitação no formato Dado, Quando, Então. Os nomes de teste são **propostas** e ainda não existem. Perguntas ainda não decididas seriam marcadas como **[PERGUNTA EM ABERTO]**; no momento não há nenhuma.

## Objetivo

Entregar as perguntas 3, 4 por coleção e 5 do enunciado, que usam os dados da turma, sem alterar as perguntas 1, 2 e 4 da coleção POR (groupId 24587). Atende OBJ-03, OBJ-04 e OBJ-05 (`docs/01_objetivos_negocio.md`).

## Escopo

- Ler a `silver/` das coleções da turma, em modo somente leitura.
- Materializar as três tabelas da turma em um arquivo novo, `turma.duckdb`, e em Parquet sob `gold/group_id=24587/`. O `gold.duckdb` existente fica intocado.
- Exibir no dashboard as perguntas 3, 4 por coleção e 5, com avisos de limites do dado.

## Fora de escopo

- **O desafio da carteira (`gold_turma/carteira`) é extra e fica fora desta extensão.** Ele não é lido nem escrito aqui.
- Alterar o comportamento ou as saídas das perguntas 1, 2 e 4 da coleção POR (RNF-07).
- Auditar a qualidade da silver dos colegas.
- Coletar dados (`collect`) e gravar em `raw/`, `silver/` ou `quarentena/` de outra coleção.

## Glossário

| Termo | Significado |
|---|---|
| Par | Coleção da turma diferente da POR. |
| Universo | Coleções com ao menos um objeto em `silver/preco_diario/group_id=<id>/` no bucket, na data do `rebuild` (RF-22). |
| Janela | Intervalo de datas das perguntas da turma (RF-23). |
| Primeiro e último dia | Primeira e última data de `preco_diario` de uma coleção dentro da janela. São por coleção. |
| Carta | `tipo_produto = 'carta'` na silver da própria coleção. |
| Coorte da pergunta 3 | Cartas que entram na soma diária, no mínimo 10 por coleção (RF-28). |

## Fatos do lake (somente leitura, verificados em 2026-12-10)

- Layout: `silver/{colecao|produto|preco_diario|cambio_diario|cdi_diario}/group_id=<id>/...`, com `preco_diario` particionado por `data=`.
- Treze coleções têm silver com as cinco tabelas e o contrato mínimo de `preco_diario` (11 colunas, mesmos nomes e tipos da silver desta coleção; `product_id` e `group_id` são int32 e `data` é date32). A 23651 tem a coluna extra `cadastro_retroativo` e a 24325 tem `direct_low_price`. Colunas extras são ignoradas (RF-24).
- Datas em `preco_diario` por coleção, no total e dentro da janela que começa em 2026-12-07:

| group_id | Sigla | Datas no total | Datas na janela | Situação hoje |
|---|---|---|---|---|
| 23237 | MEW | 11 | 2 (08 e 09/12) | incluída |
| 23381 | TEF | 5 | 2 (07 e 08/12) | incluída |
| 23473 | TWM | 2 | 0 (termina em 03/12) | excluída |
| 23651 | SSP | 32 | 0 (termina em 06/12) | excluída |
| 23821 | PRE | 37 | 3 (07 a 09/12) | incluída |
| 24073 | JTG | 7 | 2 (08 e 09/12) | incluída |
| 24269 | DRI | 29 | 0 (termina em 01/12) | excluída |
| 24325 | BLK | 21 | 2 (07 e 08/12) | incluída |
| 24380 | MEG | 7 | 0 (termina em 27/11) | excluída |
| 24448 | PFL | 4 | 2 (07 e 08/12) | incluída |
| 24541 | ASC | 20 | 2 (07 e 08/12) | incluída |
| 24587 | POR | 3 | 3 (07 a 09/12) | incluída (a do aluno) |
| 24688 | PBL | 13 | 2 (07 e 08/12) | incluída |

- A 24448 tem silver sem raw correspondente. Vale a silver: só conta o que tem arquivo lá.
- As coleções 23821, 24269 e 24448 gravam uma tabela `quarentena` dentro de `silver/`; a 24448 também grava `datas_referencia` e `lacunas`. Essas tabelas extras são ignoradas.
- Todas as 13 coleções têm `silver/colecao`. A 23237 não está na tabela fixa de nomes e traz `MEW` e "SV: Scarlet & Violet 151" na própria silver.
- **Efeito da janela hoje:** só a 23821 e a POR têm 3 datas na janela. As outras sete incluídas têm 2. Pelo requisito de 3 observações da pergunta 5 (RF-30), hoje apenas essas duas coleções poderiam ter cartas na pergunta 5.

**Nomes das coleções (tabela fixa de referência):** 23381 TEF, 23473 TWM, 23529 SFA, 23537 SCR, 23651 SSP, 23821 PRE, 24073 JTG, 24269 DRI, 24325 BLK, 24326 WHT, 24380 MEG, 24448 PFL, 24541 ASC, 24587 POR, 24655 CRI, 24688 PBL, 24722 30C. Regra: usar a sigla da tabela fixa, e o nome de `silver/colecao`. Se o grupo não estiver na tabela (caso da 23237), usar a sigla e o nome da `silver/colecao`. Se a `silver/colecao` não existir, usar apenas o id.

## Regras do enunciado transcritas por pergunta

Texto de `docs/enunciado.md`, seções "Cinco perguntas e recortes" e "As cinco perguntas iniciais":

- **Pergunta 3:** "Valor diário em BRL, calculado pela soma do preço de um exemplar de cada carta; índice base 100 por coleção, com PTAX também indexada a 100." Apresentação: "Gráfico de linhas por coleção, destacando a coleção do aluno. Excluir raridade `Code Card`."
- **Pergunta 4:** "Participação de cada raridade no valor total no último dia e quantidade de cartas que, juntas, somam 80% do valor." Apresentação: "Barras empilhadas a 100% por coleção, com a contagem de cartas ao lado. Excluir raridade `Code Card`."
- **Pergunta 5:** "Retorno no período versus volatilidade, medida pelo desvio-padrão dos retornos diários." Apresentação: "Dispersão risco × retorno, cor por coleção e imagem no cursor. Incluir cartas acima de US$ 5." O enunciado não cita `Code Card` nesta pergunta: "Cards de código digital (raridade `Code Card`) ficam fora das perguntas 1, 3 e 4".
- **Geral:** "Todos os valores apresentados devem estar em reais, com opção de consulta em dólar. Os filtros de preço mínimo permanecem em USD. Mostrar imagem para as cartas citadas e permitir abrir a página do produto no TCGplayer."
- **Tensão no enunciado:** o parágrafo introdutório diz que as perguntas 1, 2 e 4 usam a coleção do aluno, mas a tabela da pergunta 4 pede "barras empilhadas a 100% por coleção". Decisão do aluno: a pergunta 4 é por coleção, como na tabela, com a POR destacada; a pergunta 4 já existente da POR continua como está (RNF-07).

## Requisitos funcionais

### RF-22 — Descobrir o universo da turma

**Descrição:** No `rebuild`, listar o bucket em `silver/preco_diario/` e tratar como universo as coleções com ao menos um objeto lá; não há lista fixa de coleções, apenas a tabela de nomes.
**Origem:** ADR-009; OBJ-03.
**Dado** um bucket sintético com silver para as coleções A, B e POR e sem silver para a coleção Z, **Quando** `python -m pytest -q tests/turma -k universo` é executado, **Então** o universo é {A, B, POR} e Z não aparece nem como excluída.

### RF-23 — Definir a janela comum e excluir coleções

**Descrição:** A janela começa na primeira data de `preco_diario` da silver desta coleção (hoje 2026-12-07) e termina na maior data de `preco_diario` encontrada no universo. Em cada coleção, o primeiro dia e o último dia são a primeira e a última data dentro da janela. A coleção com menos de 2 datas na janela é excluída e listada no dashboard como "excluída: motivo". A exclusão por datas, por schema ou por moeda (RF-24) vale para todas as perguntas da turma; a exclusão por coorte pequena vale só para a pergunta 3 (RF-28).
**Origem:** ADR-009; OBJ-03.
**Dado** coleções sintéticas com 3, 2, 1 e 0 datas na janela, **Quando** `-k janela` é executado, **Então** as duas primeiras entram, as duas últimas ficam como `excluida` em `dim_colecao_turma` com `motivo_exclusao` preenchido, e o primeiro e o último dia de cada incluída estão dentro da janela.

### RF-24 — Ler a silver dos pares em modo somente leitura

**Descrição:** Ler `silver/preco_diario`, `silver/produto` e `silver/colecao` de cada coleção do universo apenas com operações de leitura, selecionando só as colunas do contrato e ignorando as extras. Coleção com schema fora do contrato (coluna ausente ou tipo incompatível) é excluída, com o motivo registrado, sem derrubar o `rebuild`. A coleção com moeda diferente de `USD` em qualquer linha também é excluída, com motivo. Colunas extras, como `cadastro_retroativo`, são ignoradas, e o dashboard avisa disso (RF-32). Só as partições `data=` dentro da janela são lidas. É proibido gravar, apagar ou sobrescrever qualquer chave fora dos prefixos da coleção 24587.
**Origem:** ADR-010; RNF-03.
**Dado** uma coleção sintética com coluna extra, outra sem a coluna `market_price` e outra com moeda `BRL` em uma linha, **Quando** `-k leitura_pares` é executado, **Então** a primeira entra sem a coluna extra, a segunda é excluída com motivo "schema fora do contrato", a terceira com motivo "moeda diferente de USD", o `rebuild` termina com sucesso e o dublê de S3 registra zero chamadas de escrita ou remoção fora de `group_id=24587`.

### RF-25 — Materializar as tabelas da turma na gold

**Descrição:** O `rebuild` executa a fase da turma por padrão, depois da silver e da gold próprias, e cria três tabelas em `turma.duckdb` (arquivo novo), gravadas também em Parquet em `gold/group_id=24587/turma/<tabela>.parquet`. A opção `--somente-propria` desliga a fase da turma e deixa o comando igual ao anterior. Se a listagem do bucket falhar por inteiro, o `rebuild` termina com código 3, mantém a silver e a gold próprias gravadas e o `turma.duckdb` anterior intacto. A fase lê só as partições `data=` dentro da janela e registra o tempo medido no log. O `gold.duckdb` existe e fica intocado, com as seis tabelas de RF-14. A contagem de seis tabelas do RF-21 vale só para o `gold.duckdb`. Colunas e tipos são **propostas**, como em RF-14.

| Tabela | Grão e colunas propostas |
|---|---|
| `fato_preco_turma` | carta × acabamento × dia, só cartas das coleções incluídas, dentro da janela: `data DATE`, `group_id BIGINT`, `product_id BIGINT`, `acabamento VARCHAR`, `market_price_usd DOUBLE`, `market_price_brl DOUBLE`, `cotacao_aplicada DOUBLE`, `data_ptax DATE`, `chave_silver VARCHAR` |
| `dim_produto_turma` | `(group_id, product_id)`: `nome VARCHAR`, `tipo_produto VARCHAR`, `raridade VARCHAR`, `numero VARCHAR`, `image_url VARCHAR`, `url VARCHAR` |
| `dim_colecao_turma` | uma linha por coleção do universo, incluindo as excluídas: `group_id BIGINT`, `sigla VARCHAR`, `nome VARCHAR`, `data_lancamento DATE`, `e_aluno BOOLEAN`, `datas_na_janela INTEGER`, `situacao VARCHAR` (`incluida` ou `excluida`, para todas as perguntas da turma), `motivo_exclusao VARCHAR`, `cartas_coorte_p3 INTEGER`, `motivo_exclusao_p3 VARCHAR` (preenchido quando a coorte tem menos de 10 cartas; a coleção segue nas perguntas 4 e 5) |

**Origem:** ADR-009; ADR-010; ADR-008.
**Dado** o universo sintético, **Quando** `-k tabelas_turma` é executado, **Então** as três tabelas existem em `turma.duckdb` e como Parquet nas chaves `gold/group_id=24587/turma/fato_preco_turma.parquet`, `.../turma/dim_produto_turma.parquet` e `.../turma/dim_colecao_turma.parquet`, com os tipos acima e sem chaves duplicadas, e o `SHOW TABLES` do `gold.duckdb` continua listando exatamente as seis tabelas do RF-21. Com a listagem do bucket falhando por inteiro, o `rebuild` termina com código 3 e os arquivos anteriores permanecem; com `--somente-propria`, nenhuma chave de par é listada.

### RF-26 — Converter os preços da turma para reais

**Descrição:** Usar a regra do ADR-007: última PTAX de fechamento com data menor ou igual à do preço (ASOF), `cotacao_venda`, `market_price_brl = market_price_usd * cotacao_aplicada`. A PTAX vem da `cambio_diario` da silver desta coleção, para todas as coleções, porque a PTAX é uma só. Sem PTAX anterior, o valor em reais é nulo; preço nulo em USD gera BRL nulo, nunca zero. Guardar `cotacao_aplicada` e `data_ptax`.
**Origem:** ADR-007; RF-15.
**Dado** preços de duas coleções sintéticas e uma PTAX de 5,00 em 07/12 e 5,50 em 08/12, **Quando** `-k conversao_turma` é executado, **Então** os valores em reais usam a cotação da própria data, um preço em dia sem PTAX usa a anterior com `data_ptax` menor, e preço nulo em USD gera BRL nulo.

### RF-27 — Selecionar cartas e acabamento por coleção

**Descrição:** Só cartas entram nas perguntas 3, 4 e 5. Para cada carta, o acabamento é fixado como no ADR-006, com D0 igual ao primeiro dia da própria coleção na janela: maior `market_price_usd` não nulo nesse dia e, em empate, o menor `acabamento` em ordem lexicográfica. A seleção é fixa para todo o período e não usa dados posteriores a D0. Carta sem preço não nulo em D0 fica fora das perguntas 3 e 4.
**Origem:** ADR-006; ADR-004.
**Dado** uma carta com dois acabamentos em D0 (US$ 10 e US$ 12) e um selado, **Quando** `-k selecao_turma` é executado, **Então** só o acabamento de US$ 12 da carta é usado e o selado não aparece em nenhuma pergunta da turma.

### RF-28 — Produzir a pergunta 3

**Descrição:** Para cada coleção incluída e cada dia da janela com preço, o valor diário é a soma de `market_price_brl` de um exemplar de cada carta da coorte, excluindo `Code Card`. O índice usa base 100 no primeiro dia da coleção. A PTAX (`cotacao_venda`) também é indexada a 100 no primeiro dia da janela e exibida no mesmo gráfico. A coleção do aluno (POR) é destacada.
**Coorte e tratamento de preço ausente (decisão desta spec):** a coorte de cada coleção é fixa e formada pelas cartas com preço não nulo em todas as datas da coleção dentro da janela (coorte completa). Cartas fora da coorte não entram na soma e a contagem delas é exibida. Nada é interpolado, substituído por zero nem gravado na silver. **Justificativa:** a regra de RF-18 deixa o agregado nulo no dia em que qualquer carta da coorte esteja sem preço, o que apagaria a linha de uma coleção inteira por causa de uma carta. Retirar só a carta ausente de um dia mudaria a composição e criaria saltos falsos no índice. A coorte completa mantém composição fixa e agregado sempre definido. **Decisões do aluno:** a coorte exige no mínimo 10 cartas; abaixo disso a coleção sai só da pergunta 3, com o motivo exibido, e continua nas perguntas 4 e 5. A seleção da coorte pela janela inteira é aceita, mesmo usando datas posteriores a D0 para decidir a composição.
**Origem:** `docs/enunciado.md` (pergunta 3); OBJ-03.
**Dado** a coleção A com 10 cartas, cinco de US$ 10 e US$ 12 e cinco de US$ 20 e US$ 22, em 07/12 e 08/12, a PTAX de venda de 5,00 e 5,50, e uma coleção B com 9 cartas, **Quando** `-k pergunta_3` é executado, **Então** os valores diários de A são R$ 750,00 e R$ 935,00, o índice de A é 100 e 124,67, o índice da PTAX é 100 e 110, e B não aparece na pergunta 3, com `motivo_exclusao_p3` preenchido, mas continua nas perguntas 4 e 5.

### RF-29 — Produzir a pergunta 4 por coleção

**Descrição:** Para cada coleção incluída, no último dia da coleção na janela, calcular a participação de cada raridade no valor total em reais e o menor número de cartas cujo valor acumulado, em ordem decrescente de valor, alcança 80%. Considerar só cartas com raridade informada e preço não nulo nesse dia, excluindo `Code Card`, com o acabamento fixado em RF-27. Exibir também quantas cartas ficaram fora por falta de preço ou de raridade. A coleção do aluno (POR) é destacada.
**Origem:** `docs/enunciado.md` (pergunta 4); OBJ-04.
**Dado** uma coleção com cartas de R$ 50 (Rare), R$ 30, R$ 10 e R$ 10 (Common), **Quando** `-k pergunta_4_turma` é executado, **Então** Rare tem 50%, Common 50%, as participações somam 100% e são necessárias 2 cartas para alcançar 80%.

### RF-30 — Produzir a pergunta 5

**Descrição:** Entram cartas com `market_price_usd` acima de US$ 5, medido no preço do acabamento fixado em RF-27, em D0 da própria coleção (o primeiro dia dela na janela), e com pelo menos 3 observações de preço não nulo na janela. O retorno do período é o `market_price_brl` do último dia com preço dividido pelo do primeiro dia, menos 1. Os retornos diários são calculados entre datas consecutivas de calendário com preço nas duas, sem atravessar lacunas, e a volatilidade é o desvio-padrão amostral desses retornos; exigem-se ao menos 2 retornos diários. `Code Card` não é excluído, porque o enunciado não o exclui nesta pergunta.
**Decisões do aluno:** desvio-padrão amostral; retorno e volatilidade em reais (OBJ-05), com o valor em dólar disponível para consulta; filtro de US$ 5 no preço do acabamento fixado em RF-27, em D0 da própria coleção (decisão do aluno; o enunciado não diz em qual dia o filtro se aplica). O desvio-padrão amostral (n−1) e a permanência de `Code Card` também são decisões do aluno.
**Origem:** `docs/enunciado.md` (pergunta 5); OBJ-05.
**Dado** uma carta com US$ 6,00, 6,60 e 6,60 em 07, 08 e 09/12, PTAX constante de 5,00, e outras duas cartas, uma de US$ 4,00 em D0 e uma com só 2 observações, **Quando** `-k pergunta_5` é executado, **Então** só a primeira entra, com retorno de 10%, retornos diários de 10% e 0%, volatilidade de 7,07%.

### RF-31 — Exibir as perguntas 3, 4 por coleção e 5 no dashboard

**Descrição:** O dashboard lê só o par `gold.duckdb` (existente, intocado) e `turma.duckdb` (novo, as três tabelas da turma), mostra BRL por padrão com opção de USD, imagem das cartas citadas e link para a página do produto. Pergunta 3: gráfico de linhas por coleção e a PTAX, com a POR destacada. Pergunta 4 por coleção: barras empilhadas a 100% por coleção, com a contagem de cartas ao lado, com a POR destacada e nenhuma raridade oculta. Pergunta 5: dispersão risco × retorno, cor por coleção, imagem ao passar o cursor. As seções 1, 2 e 4 da POR permanecem como estão.
**Origem:** `docs/enunciado.md`; OBJ-03, OBJ-04 e OBJ-05.
**Dado** um `turma.duckdb` sintético com as tabelas da turma, **Quando** `-k dashboard_turma` e o AppTest do dashboard são executados, **Então** não há exceção, as três seções aparecem, a POR é destacada na pergunta 3 e cada ponto da pergunta 5 tem imagem e link.

### RF-32 — Avisar os limites do dado da turma

**Descrição:** O dashboard mostra: a janela e a quantidade de datas por coleção; as coleções excluídas com o motivo; que as séries são curtas; que a silver dos colegas não foi auditada; que o rótulo de data de cada coleção foi aceito como está e pode diferir entre coleções (o preço de `data=D` pode ser o da atualização de D-1); que colunas extras, como `cadastro_retroativo`, são ignoradas; e que a PTAX tem base 100 no primeiro dia da janela, de modo que as coleções que começam depois têm a base 100 numa data posterior. Na pergunta 5, avisa que a série é curta e, quando nenhuma carta atender às regras, diz isso em vez de exibir gráfico vazio.
**Origem:** `docs/enunciado.md` ("Limites do dado"); ADR-009; ADR-010.
**Dado** a coleção sintética excluída por ter 1 data na janela, **Quando** `-k avisos_turma` é executado, **Então** o texto "excluída" com o motivo e o aviso de série curta aparecem, e o texto da silver não auditada está presente.

## Requisitos não funcionais

### RNF-06 — Somente leitura fora da coleção 24587

**Descrição:** A extensão não grava, apaga nem sobrescreve nenhuma chave fora de `group_id=24587`. Toda escrita da extensão fica em `gold/group_id=24587/` e no `turma.duckdb` local.
**Origem:** `AGENTS.md`; RNF-03.
**Dado** o dublê de S3 que registra chamadas, **Quando** o `rebuild` sintético termina, **Então** todas as chamadas de escrita têm chave sob `group_id=24587` e não houve remoção.

### RNF-07 — Não regressão das perguntas 1, 2 e 4 da POR

**Descrição:** A extensão não altera o comportamento nem as saídas das perguntas 1, 2 e 4 da coleção POR, nem as seis tabelas gold existentes, e o arquivo `gold.duckdb` não é alterado pela extensão. A única mudança em teste existente é acrescentar `--somente-propria` à chamada de `test_rebuild_command_loads_env_builds_silver_then_gold_and_prints_results`, sem alterar nenhuma asserção; fica registrada como exceção a este requisito.
**Origem:** pedido do aluno; RNF-05.
**Dado** a suíte atual, **Quando** `python -m pytest -q` é executado, **Então** os 106 testes existentes continuam passando (mais 1 pulado sem Docker), com a exceção acima.

### RNF-08 — Testes sem o S3 real

**Descrição:** Os testes usam fixtures sintéticas de 2 ou 3 coleções e o MinIO via Testcontainers, como já existe, com skip sem Docker. Nenhum teste acessa o S3 real.
**Origem:** `AGENTS.md`; RNF-02.
**Dado** um ambiente sem credenciais e sem Docker, **Quando** `python -m pytest -q` é executado, **Então** os testes da extensão passam ou são pulados, sem erro de rede.

### RNF-09 — Sem credenciais em arquivos nem em logs

**Descrição:** Nenhuma credencial aparece em arquivo versionado, log, mensagem de exclusão de coleção ou texto do dashboard.
**Origem:** `AGENTS.md`; RNF-02.
**Dado** um `rebuild` sintético com falha de leitura numa coleção, **Quando** o log e as mensagens são inspecionados, **Então** não há chaves de acesso nem endpoint.

### RNF-10 — Dashboard sem acesso ao S3

**Descrição:** O dashboard lê só o par `gold.duckdb` e `turma.duckdb`, em modo somente leitura, sem credenciais, como em `specs/plan_gold.md`.
**Origem:** `specs/plan_gold.md`; ADR-008.
**Dado** o dashboard em execução sem variáveis `S3_*`, **Quando** o AppTest roda, **Então** as seções da turma são exibidas.

## Critérios de aceitação por pergunta

| Pergunta | Critério resumido | Requisitos |
|---|---|---|
| 3 | Valores diários, índice base 100 por coleção e PTAX base 100 batem com o exemplo de RF-28; POR destacada; `Code Card` fora. | RF-26, RF-27, RF-28, RF-31 |
| 4 por coleção | Participações somam 100% por coleção; contagem para 80% bate com o exemplo de RF-29; `Code Card` fora; nenhuma raridade oculta. | RF-27, RF-29, RF-31 |
| 5 | Só cartas acima de US$ 5 em D0 e com 3 ou mais observações; retorno e volatilidade batem com o exemplo de RF-30; aviso de série curta. | RF-30, RF-31, RF-32 |

## Riscos

- **Série curta:** com a janela de 07/12 a 09/12, a maioria das coleções incluídas tem 2 datas, e só 2 coleções (23821 e POR) poderiam ter cartas na pergunta 5. O dashboard pode abrir quase vazio na pergunta 5 até a série crescer.
- **Rótulo de data heterogêneo:** a POR rotula `data=D` com o preço de D-1 (README). Os pares podem rotular de outro jeito, o que desalinha os índices entre coleções. A spec não corrige isso: o rótulo de cada coleção é aceito como está, com aviso (RF-32).
- **Silver dos colegas não auditada:** a classificação `tipo_produto` e a raridade seguem a regra de cada colega, não o ADR-004.
- **Dados retroativos:** a 23651 tem `cadastro_retroativo`, o que sugere preços lançados depois do dia. A coluna é ignorada, e o dashboard avisa disso (RF-32).
- **Moeda:** a coleção com qualquer linha de moeda diferente de `USD` é excluída, com motivo (RF-24).
- **Verificação do RF-21 (resolvido):** as tabelas da turma ficam em `turma.duckdb`, então o `SHOW TABLES` do `gold.duckdb` continua com as seis tabelas do RF-21. O risco que sobra é o dashboard precisar dos dois arquivos: sem o `turma.duckdb`, as seções da turma não aparecem e o dashboard avisa para rodar o `rebuild`.
- **Falha total de leitura:** se a listagem do bucket falhar por inteiro, o `rebuild` termina com código 3, mantém a silver e a gold próprias e o `turma.duckdb` anterior (RF-25).
- **PTAX da última data vazia:** a PTAX do dia mais recente pode estar vazia até o `fix-ptax` (RF-13), e o ASOF usa o fechamento anterior até lá.
- **Tempo do `rebuild`:** a leitura de até 12 coleções aumenta o tempo. Só as partições `data=` dentro da janela são lidas, e o tempo medido é registrado (RF-25).

## Decisões fechadas

Todas as perguntas em aberto das versões anteriores foram decididas pelo aluno:

1. **Coorte da pergunta 3:** no mínimo 10 cartas; abaixo disso a coleção sai só da pergunta 3, com motivo (RF-28). A seleção da coorte pela janela inteira é aceita.
2. **Pergunta 4:** por coleção, como na tabela do enunciado, com a POR destacada (RF-29, RF-31).
3. **Pergunta 5:** desvio-padrão amostral (n−1), `Code Card` não excluído e filtro de US$ 5 no preço do acabamento fixado em D0 (RF-30).
4. **Colunas extras**, inclusive `cadastro_retroativo`: ignoradas, com aviso nos limites do dado (RF-24, RF-32).
5. **Moeda diferente de USD** em qualquer linha: coleção excluída, com motivo (RF-24).
6. **Rótulo de data:** aceito como está em cada coleção, com aviso (RF-32).
7. **Falha total do bucket:** `rebuild` com código 3, silver e gold próprias mantidas e `turma.duckdb` anterior intacto; `--somente-propria` desliga a fase da turma, que é ligada por padrão (RF-25).
8. **PTAX base 100** no primeiro dia da janela, com aviso (RF-32); **`turma.duckdb`** separado do `gold.duckdb` (RF-25); nomes do grupo 23237 vindos da `silver/colecao`.
9. **Tempo do `rebuild`:** só as partições `data=` dentro da janela são lidas, e o tempo medido é registrado (RF-25).
10. **Exceção ao RNF-07:** só a chamada do teste do `rebuild` muda, para incluir `--somente-propria`.

## Depende do aluno

- Executar o `rebuild` real e conferir o prefixo escrito (tarefa T-46).
- Rodar `git pull` na `main` se quiser a branch `turma` sobre o remoto atualizado.

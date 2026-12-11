# Plano técnico — Extensão turma (perguntas 3, 4 por coleção e 5)

**Escopo:** implementar RF-22 a RF-32 e RNF-06 a RNF-10 de `specs/spec_turma.md`, com os ADR-009 e ADR-010. Prazo: terminar a implementação até sexta, 2026-12-11, à noite. Este plano não traz código nem tarefas; as tarefas vêm depois da revisão do aluno (gate do `AGENTS.md`).

**Convenção:** nomes de módulos, funções, arquivos de teste e colunas são **propostas** e ainda não existem. Os 106 testes atuais e as saídas das perguntas 1, 2 e 4 da POR não mudam (RNF-07), com uma única exceção a aprovar, descrita em "Opção `--somente-propria`".

## Fatos que moldam o plano (leitura do bucket em 2026-12-10)

- O nome do arquivo é o mesmo nas 13 coleções: `silver/preco_diario/group_id=<id>/data=<AAAA-MM-DD>/preco.parquet`. As outras tabelas também têm nome único (`colecao.parquet`, `produto.parquet`, `cambio.parquet`).
- O prefixo `silver/preco_diario/` tem 191 objetos e cerca de 1,8 MB no total (o maior com 12,8 KB). A leitura é barata, e a poda por `data=` serve para respeitar a janela, não por desempenho.
- A listagem completa de `silver/preco_diario/` basta para achar o universo e a data final da janela, sem baixar nenhum arquivo.
- Com a janela de 07/12 em diante, nove coleções entram e quatro (23473, 23651, 24269, 24380) são excluídas por terem 0 datas na janela.

## Arquitetura

```mermaid
flowchart LR
    subgraph lake["Bucket do data lake (S3)"]
        pares[("silver/ dos pares")]
        propria[("silver/ da coleção 24587")]
        goldp[("gold/group_id=24587/turma/ em Parquet")]
    end

    subgraph rebuild["Comando rebuild"]
        silver["build_silver e build_gold existentes"]
        leitor["Leitor da silver dos pares"]
        construtor["Construtor das tabelas da turma"]
        escritor["Escritor restrito ao prefixo 24587"]
    end

    gold[("gold.duckdb - existente, intocado")]
    turma[("turma.duckdb - novo")]

    subgraph dash["Dashboard Streamlit - sem acesso ao S3"]
        app["app.py - perguntas 1, 2 e 4, sem mudanças"]
        pagina["pages/turma.py - perguntas 3, 4 por coleção e 5"]
    end

    silver -->|"lê silver própria"| propria
    silver -->|"grava seis tabelas"| goldp
    silver -->|"deriva"| gold
    leitor -->|"lista e lê, somente leitura"| pares
    leitor -->|"lê câmbio"| propria
    leitor -->|"coleções e linhas válidas"| construtor
    construtor -->|"três tabelas"| escritor
    escritor -->|"grava Parquet"| goldp
    escritor -->|"grava, troca atômica"| turma
    app -->|"lê, somente leitura"| gold
    pagina -->|"lê, somente leitura"| turma
```

Fluxo de dados: silver dos pares → leitor → construtor → `turma.duckdb` e Parquet em `gold/group_id=24587/turma/` → página `turma` do dashboard. O `gold.duckdb` continua vindo só do fluxo atual.

## Módulos novos e contratos

Nenhum módulo existente muda de comportamento. As alterações em arquivos existentes são só acréscimos: funções novas em `queries/__init__.py`, o ramo novo e a flag em `cli.py`, e dependências que já existem em `requirements.txt` (boto3, PyArrow, DuckDB, Streamlit e Plotly; nada novo).

### 1. Leitor da silver dos pares — `src/tcg_pipeline/turma_reader.py`

Atende RF-22, RF-23, RF-24, RNF-06 e RNF-09.

- **`ReadOnlyS3`:** adaptador que expõe só `list_objects_v2` e `get_object`. Não tem método de escrita nem de remoção, então o leitor não consegue gravar por construção.
- **`list_universe(s3, bucket) -> dict[int, list[PartitionKey]]`:** lista `silver/preco_diario/` com paginação e agrupa por `group_id`, lendo `group_id=` e `data=` das chaves. Não baixa arquivo. O universo são os `group_id` com ao menos uma chave.
- **`compute_window(universe, own_group_id=24587) -> Window`:** início = menor `data=` da própria coleção; fim = maior `data=` de todo o universo. Se a própria coleção não tiver partições, a janela não existe e o erro é registrado (ver riscos).
- **`read_peer(s3, bucket, group_id, window) -> PeerData | Exclusion`:**
  - **Poda por `data=`:** só baixa as partições com `data=` dentro da janela. Partições anteriores ao início nunca são lidas.
  - **Exclusão por datas:** menos de 2 datas na janela gera `Exclusion(motivo="menos de 2 datas na janela")` sem baixar `produto` nem `colecao`.
  - **Schema:** lê `preco_diario`, `produto` e `colecao`, seleciona só as colunas do contrato (reaproveitando as constantes de schema da silver, sem alterá-las) e confere nomes e tipos. Coluna ausente ou tipo incompatível gera `Exclusion(motivo="schema fora do contrato")`. Colunas extras são ignoradas.
  - **Moeda:** `moeda` diferente de `USD` em qualquer linha gera `Exclusion(motivo="moeda diferente de USD")`.
  - **Erro de leitura de uma coleção:** vira `Exclusion(motivo="erro de leitura")`, com o tipo do erro e sem credenciais nem endpoint na mensagem, e o `rebuild` continua.
  - **Falha total:** erro na listagem do bucket propaga um `TurmaReadError`, tratado no `rebuild` (ver "Opção `--somente-propria`" e riscos).
- **Contrato de saída:** `PeerData` carrega três `pyarrow.Table` com as colunas do contrato; `Exclusion` carrega `group_id` e `motivo`. Nenhuma função escreve em disco nem no S3.

### 2. Construtor das tabelas da turma — `src/tcg_pipeline/turma.py`

Atende RF-25, RF-26, RF-27 e RNF-06.

- **`build_turma_tables(window, peers, exclusions, own_data, names) -> dict[str, pa.Table]`:** monta `fato_preco_turma`, `dim_produto_turma` e `dim_colecao_turma`, com os schemas da seção "Esquema das tabelas novas". Só cartas (`tipo_produto = 'carta'`) entram em `fato_preco_turma` e `dim_produto_turma`. A própria coleção entra como mais uma coleção, lida da sua silver.
- **Conversão para reais:** ASOF join em DuckDB com `cotacao_venda` da `cambio_diario` da silver própria, como no ADR-007. Para as colunas de saída, `cotacao_aplicada` e `data_ptax`. Sem PTAX anterior, `market_price_brl` fica nulo.
- **Nomes das coleções:** tabela fixa de referência do spec; para o grupo fora da tabela (23237), a sigla e o nome da `silver/colecao`; sem `silver/colecao`, só o id.
- **`persist_turma(own_writer, tables, duckdb_path="turma.duckdb") -> list[str]`:**
  - grava cada tabela em `gold/group_id=24587/turma/<tabela>.parquet`;
  - cria o `turma.duckdb` em arquivo temporário na mesma pasta e troca pelo definitivo com `os.replace` só no fim, então uma falha no meio preserva o `turma.duckdb` anterior;
  - nunca abre nem altera o `gold.duckdb`.
- **`OwnPrefixWriter`:** adaptador de escrita que só aceita `put_object` com chave iniciada por `gold/group_id=24587/turma/` (recusa também `..`), recusa qualquer outra chave com erro `WriteOutsidePrefixError` e não oferece remoção nem cópia. É o único ponto de escrita no S3 da extensão; um teste estático confere que `put_object(` aparece uma só vez nos módulos da turma.
- **Seleção de acabamento (RF-27):** fica num fragmento SQL compartilhado (`queries/selecao_turma.sql`, ver abaixo), e não em Python, para que as três perguntas usem exatamente a mesma regra.

### 3. Queries das perguntas — `src/tcg_pipeline/queries/`

Funções novas em `queries/__init__.py` (as três existentes não mudam), cada uma executando um `.sql` novo sobre `turma.duckdb`:

| Função | Arquivo | Atende | Saída (uma linha por) |
|---|---|---|---|
| `query_pergunta_3` | `pergunta_3.sql` | RF-28 | coleção × dia |
| `query_pergunta_4_turma` | `pergunta_4_turma.sql` | RF-29 | coleção × raridade, e coleção × carta para o acumulado de 80% |
| `query_pergunta_5` | `pergunta_5.sql` | RF-30 | carta (coleção, produto, acabamento) |

- **`selecao_turma.sql` (fragmento):** define `d0_turma` (primeiro dia de cada coleção incluída) e `acabamento_fixo` (maior `market_price_usd` não nulo em D0 e, em empate, menor `acabamento`). As três queries recebem o fragmento por concatenação no início do `WITH`. Carta sem preço em D0 não tem acabamento fixado e sai.
- **Pergunta 3:** colunas `group_id`, `sigla`, `e_aluno`, `data`, `valor_brl`, `valor_usd`, `indice_base_100`, `ptax_cotacao`, `indice_ptax_base_100`, `cartas_coorte`, `cartas_fora_coorte`. A coorte são as cartas (sem `Code Card`) com preço não nulo em todas as datas da coleção na janela. A PTAX vem de `cotacao_aplicada` do próprio fato, com base 100 na primeira data da janela presente no fato. A coleção com menos de 10 cartas na coorte não entra na pergunta 3 (motivo em `motivo_exclusao_p3` de `dim_colecao_turma`) e segue nas perguntas 4 e 5.
- **Pergunta 4 por coleção:** colunas `group_id`, `sigla`, `raridade`, `valor_brl`, `participacao_percentual`, `cartas_necessarias_80`, `total_cartas_consideradas`, `cartas_fora`. Só cartas com raridade e preço não nulo no último dia da coleção, sem `Code Card`.
- **Pergunta 5:** colunas `group_id`, `sigla`, `product_id`, `acabamento`, `nome`, `image_url`, `url`, `preco_inicial_usd`, `preco_final_usd`, `retorno_brl`, `volatilidade_brl`, `observacoes`, `retornos_diarios`. Filtros: preço do acabamento fixado acima de US$ 5 em D0, 3 ou mais observações e 2 ou mais retornos diários entre datas consecutivas de calendário; desvio amostral. `Code Card` não é excluído.
- **Moeda:** as queries devolvem valores em BRL e em USD onde o enunciado pede a opção em dólar. Índices e percentuais não mudam com a moeda, como no dashboard atual.

### 4. Dados e página do dashboard

- **`src/tcg_pipeline/turma_dashboard_data.py`:**
  - `get_turma_database_path()` (variável `TURMA_DB_PATH`, padrão `turma.duckdb` na raiz) e `open_turma_database()` em modo somente leitura, com mensagem orientando o `rebuild` quando o arquivo não existe;
  - `get_turma_pergunta_3_data`, `get_turma_pergunta_4_data`, `get_turma_pergunta_5_data` e `get_turma_limites_data` (janela, datas por coleção, exclusões com motivo);
  - construtores de figura `build_question_3_figure`, `build_question_4_turma_figure` e `build_question_5_figure`, reutilizando `format_money` e `format_percent` de `dashboard_data.py` sem alterá-los.
- **`dashboard/pages/turma.py`:** página nova do Streamlit (a pasta `pages/` ao lado do `app.py`). Mostra as seções das perguntas 3, 4 por coleção e 5, o seletor BRL/USD, a POR destacada na pergunta 3, imagem e link na pergunta 5, e os avisos do RF-32. Lê só `turma.duckdb`, sem S3 nem credenciais.
- **`dashboard/app.py` não muda.** A página nova entra pela navegação automática do Streamlit, o que protege as seções 1, 2 e 4 (RNF-07). Como o CSS do `app.py` não roda dentro da página, o estilo é copiado para um módulo novo `dashboard/estilo.py` usado só pela página.
- **Arquivo ausente:** sem `turma.duckdb`, a página mostra a mensagem do `rebuild` em vez de erro, e o `app.py` continua funcionando.

### 5. Opção `--somente-propria` no `rebuild`

- `python -m tcg_pipeline.cli rebuild --responsavel "<nome>"` passa a executar, depois da silver e da gold próprias, a fase da turma (leitor, construtor e `persist_turma`).
- `--somente-propria` pula a fase da turma: o comando fica idêntico ao de hoje (silver e gold próprias), não lista nem lê nenhum par e não toca no `turma.duckdb`.
- **Falha da fase da turma:** a silver e a gold próprias já foram gravadas antes dela, então ficam preservadas. O erro é registrado sem credenciais, o `turma.duckdb` anterior é mantido e o comando termina com código 3. Coleções excluídas não são falha. Decisão fechada na T-27.
- Saída: a fase da turma imprime as chaves gravadas e a lista de coleções excluídas com o motivo, num bloco "Turma gravada:" depois do bloco "Gold gravadas:".
- **Exceção ao RNF-07, aprovada:** o teste existente `test_rebuild_command_loads_env_builds_silver_then_gold_and_prints_results` compara a saída exata do `rebuild` e usa um S3 de mentira, então a fase da turma o quebraria. A mudança aprovada é acrescentar `--somente-propria` à chamada desse teste (uma linha), que continua verificando exatamente o que verifica hoje. A alternativa de tornar a fase da turma opt-in (`--turma`) foi descartada pelo aluno.

## Esquema das tabelas novas

Todas em `turma.duckdb` e em Parquet em `gold/group_id=24587/turma/<tabela>.parquet`. Os tipos DuckDB valem para o banco; os tipos Arrow valem para o Parquet.

| Tabela | Coluna | DuckDB | Arrow | Observação |
|---|---|---|---|---|
| `fato_preco_turma` | `data` | DATE | date32 | chave |
| | `group_id` | BIGINT | int64 | chave |
| | `product_id` | BIGINT | int64 | chave |
| | `acabamento` | VARCHAR | string | chave |
| | `market_price_usd` | DOUBLE | float64 | nulo se ausente |
| | `market_price_brl` | DOUBLE | float64 | nulo sem PTAX ou sem preço |
| | `cotacao_aplicada` | DOUBLE | float64 | `cotacao_venda` usada |
| | `data_ptax` | DATE | date32 | boletim de origem |
| | `chave_silver` | VARCHAR | string | chave do Parquet lido |
| `dim_produto_turma` | `group_id`, `product_id` | BIGINT | int64 | chave |
| | `nome`, `tipo_produto`, `raridade`, `numero`, `image_url`, `url` | VARCHAR | string | `raridade` e `numero` podem ser nulos |
| `dim_colecao_turma` | `group_id` | BIGINT | int64 | chave |
| | `sigla`, `nome`, `situacao`, `motivo_exclusao` | VARCHAR | string | `situacao` é `incluida` ou `excluida` |
| | `data_lancamento` | DATE | date32 | pode ser nulo se a silver não trouxer |
| | `e_aluno` | BOOLEAN | bool | verdadeiro só para 24587 |
| | `datas_na_janela` | INTEGER | int32 | 0 para as excluídas por data |
| | `cartas_coorte_p3` | INTEGER | int32 | cartas na coorte da pergunta 3 |
| | `motivo_exclusao_p3` | VARCHAR | string | preenchido se a coorte tem menos de 10 cartas; a coleção segue nas perguntas 4 e 5 |

Regras: `fato_preco_turma` não tem chave duplicada em (`data`, `group_id`, `product_id`, `acabamento`) e só tem coleções incluídas; `dim_colecao_turma` tem uma linha para cada coleção do universo, incluindo as excluídas.

## Estratégia de testes

Todos sem rede e sem credenciais reais (RNF-08). Os testes novos ficam em `tests/turma/`, com um S3 de mentira que implementa `list_objects_v2`, `get_object` e `put_object`, guarda todas as chamadas e constrói Parquet com PyArrow a partir de linhas pequenas. Cada teste usa 2 ou 3 coleções.

| Cenário | Teste proposto (`-k`) | Requisito |
|---|---|---|
| Universo: A, B e POR com silver, Z sem silver | `universo` | RF-22 |
| Janela: coleções com 3, 2, 1 e 0 datas; primeiro e último dia | `janela` | RF-23 |
| Poda: partições anteriores ao início nunca são baixadas | `poda_data` | RF-23, RF-24 |
| Coluna extra ignorada | `leitura_pares` | RF-24 |
| **Coleção excluída** por 1 data na janela, com motivo no `dim_colecao_turma` | `colecao_excluida` | RF-23, RF-32 |
| **Coorte de 9 cartas** sai só da pergunta 3 e segue nas perguntas 4 e 5 | `coorte_minima` | RF-28 |
| **Schema inválido** (falta `market_price`) exclui só essa coleção | `schema_invalido` | RF-24 |
| **Moeda diferente de USD** exclui a coleção | `moeda_nao_usd` | RF-24 |
| **Falha total do bucket** (listagem falha): código 3, silver e gold próprias preservadas, `turma.duckdb` anterior intacto | `falha_total_bucket` | RF-24, RNF-06 |
| **Nada escrito fora de `group_id=24587`**, nenhuma remoção, nenhuma chave de pares tocada | `escrita_fora_do_prefixo` | RNF-06 |
| Seis tabelas do `gold.duckdb` inalteradas e três tabelas novas, Parquet nas chaves certas | `tabelas_turma` | RF-25, RNF-07 |
| Conversão ASOF, dia sem PTAX e preço nulo | `conversao_turma` | RF-26 |
| Acabamento fixado, empate, selado fora | `selecao_turma` | RF-27 |
| Pergunta 3, com o exemplo do spec: R$ 150,00 e R$ 187,00, índices 100 e 124,67, PTAX 100 e 110 | `pergunta_3` | RF-28 |
| Pergunta 4: Rare 50%, Common 50%, 2 cartas para 80% | `pergunta_4_turma` | RF-29 |
| Pergunta 5: retorno 10%, volatilidade 7,07%; carta de US$ 4 e carta com 2 observações fora | `pergunta_5` | RF-30 |
| Página da turma por AppTest com `turma.duckdb` sintético | `dashboard_turma` | RF-31 |
| Avisos: janela, excluídas, série curta, silver não auditada, base da PTAX | `avisos_turma` | RF-32 |
| Log e mensagens sem chave de acesso nem endpoint | `sem_credenciais` | RNF-09 |
| Página sem variáveis `S3_*` e sem `turma.duckdb` | `dashboard_sem_s3` | RNF-10 |
| Suíte atual sem alteração (exceto a linha aprovada) | `python -m pytest -q` | RNF-07 |
| MinIO via Testcontainers: leitura de pares e gravação restrita, com skip sem Docker | `tests/integration/test_turma_minio.py` | RNF-06, RNF-08 |

Ordem de escrita: o teste primeiro, com falha confirmada, depois a implementação, como nas entregas anteriores.

## Riscos

- **Prazo:** a implementação inteira precisa terminar em cerca de um dia e meio. A ordem de entrega abaixo corta o que for opcional primeiro.
- **Teste de `rebuild` existente:** a fase da turma quebraria o teste atual sem a linha aprovada em `--somente-propria`.
- **Decisões fechadas na T-27:** coorte mínima de 10 cartas só para a pergunta 3, desvio amostral, `Code Card` mantido na pergunta 5, retroativo ignorado com aviso, moeda diferente de USD exclui a coleção, rótulo de data aceito com aviso e falha total com código 3. Mudar uma delas muda a query ou a regra correspondente.
- **Série curta:** com 2 datas na janela na maioria dos pares, a pergunta 5 quase não terá pontos, e as perguntas 3 e 4 serão muito curtas. O dashboard avisa em vez de esconder.
- **POR excluída ou sem partições:** se a própria coleção tiver menos de 2 datas, a janela e a base da PTAX ficam indefinidas. O plano trata como erro registrado e fase da turma não executada.
- **Rótulo de data e linhas retroativas dos pares:** podem distorcer os índices; o plano só avisa (RF-32), como a spec.
- **PTAX vazia no último dia:** o ASOF usa o fechamento anterior até o `fix-ptax` e um novo `rebuild`.
- **Dependência de dois arquivos no dashboard:** sem o `turma.duckdb`, a página da turma mostra a orientação, e o resto do dashboard segue funcionando.
- **Escrita real no bucket:** o único `rebuild` real da entrega grava só em `gold/group_id=24587/turma/` e em `turma.duckdb`; o teste de prefixo e o escritor restrito reduzem o risco, mas a conferência final no bucket é manual.

## Ordem de entrega e marcos

Horários são **hipótese** de planejamento, sobre o prazo de sexta à noite.

1. **M0 — Revisão (quinta, 10/12):** o aluno revisa spec, ADRs e este plano, e as decisões ficam fechadas na T-27.
2. **M1 — Leitor e janela (quinta à noite):** fixtures sintéticas, `ReadOnlyS3`, universo, janela, poda, exclusões e leitura somente leitura. Testes: `universo`, `janela`, `poda_data`, `leitura_pares`, `colecao_excluida`, `schema_invalido`, `moeda_nao_usd`.
3. **M2 — Construtor e tabelas (quinta à noite ou sexta cedo):** conversão, seleção de acabamento, três tabelas, `persist_turma` com troca atômica e `OwnPrefixWriter`. Testes: `conversao_turma`, `selecao_turma`, `tabelas_turma`, `escrita_fora_do_prefixo`.
4. **M3 — Queries (sexta de manhã):** perguntas 3, 4 por coleção e 5 com os exemplos do spec. Testes: `pergunta_3`, `pergunta_4_turma`, `pergunta_5`.
5. **M4 — CLI e dashboard (sexta à tarde):** fase da turma e `--somente-propria` no `rebuild`, módulo de dados, página e estilo, avisos. Testes: `falha_total_bucket`, `dashboard_turma`, `avisos_turma`, `dashboard_sem_s3`, `sem_credenciais`.
6. **M5 — Fechamento (sexta à noite):** suíte completa, teste do MinIO (se houver Docker), um `rebuild` real contra o bucket com conferência manual do prefixo escrito, atualização de `docs/rastreabilidade.md` (de "planejado" para o estado real) e do README.

**Cortes aceitáveis se o prazo apertar, nesta ordem:** o teste do MinIO (M5); o seletor USD das perguntas 4 e 5; o estilo compartilhado da página; as imagens ao passar o cursor na pergunta 5. Não se corta: somente leitura nos pares, escrita restrita a `group_id=24587`, `gold.duckdb` intocado, nem os avisos de limites do dado.

# Tarefas — Extensão turma (perguntas 3, 4 por coleção e 5)

Cada tarefa de implementação é um commit separado, no formato indicado, e cabe em um teste vermelho e depois verde: o teste é escrito primeiro e a falha é confirmada antes de implementar. Os testes usam dados sintéticos e S3 simulado; não usam rede nem credenciais reais, e nenhuma tarefa grava fora de `group_id=24587`. A numeração continua a de `specs/tasks_gold.md` (T-13 a T-26).

**Origem:** `specs/spec_turma.md`, `docs/adr/009-universo-e-janela-da-turma.md`, `docs/adr/010-leitura-da-silver-dos-pares.md` e `specs/plan_turma.md`.

**Convenções**
- Os comandos supõem o `.venv` ativado (no Windows PowerShell, `.venv\Scripts\Activate.ps1`; a `specs/tasks_gold.md` usa o caminho `./.venv/bin/python` do Linux).
- Estimativa: **P** (cerca de 0,5 h), **M** (cerca de 1 h) e **G** (cerca de 2 h). Os tempos são **hipótese** de planejamento.
- Nomes de arquivos, módulos e testes são propostas e ainda não existem, exceto os já citados nas specs anteriores.
- **Cortável** diz se a tarefa pode sair se o prazo (sexta, 2026-12-11, à noite) apertar.

## Caminho crítico, cortes e prazo

**Caminho crítico:** T-27 → T-28 → T-29 → T-30 → T-31 → T-32 → T-33 → T-34 → T-37 → T-40 → T-41 → T-42 → T-45 → T-46. As tarefas T-35 e T-36 (rebuild), T-38 e T-39 (queries) e T-43 (escrita) podem andar em paralelo com as do caminho, mas T-45 e T-46 dependem de todas elas.

**Soma das estimativas (hipótese):** o caminho crítico sozinho soma cerca de 14 horas (8 M, 2 G e 4 P). As tarefas fora do caminho somam cerca de 4,5 horas, e as cortáveis, cerca de 2 horas. Em série, o total fica perto de 20 horas, acima do tempo que resta até sexta à noite. O prazo só fecha com os cortes abaixo, com trabalho em paralelo, ou com as duas coisas.

**Lista de cortes, o que sai primeiro:**
1. T-44, teste do MinIO real (Testcontainers).
2. T-49, números reais no ATAM.
3. T-50, prompts desta extensão em `docs/prompts.md`.
4. Dentro da T-41: seletor BRL/USD nas perguntas 4 e 5.
5. Dentro da T-41: estilo compartilhado em `dashboard/estilo.py` (a página usa o estilo padrão do Streamlit).
6. Dentro da T-41: imagem ao passar o cursor na pergunta 5.

**Não se corta:** somente leitura nos pares (T-31), escrita restrita a `group_id=24587` (T-34 e T-43), `gold.duckdb` intocado (T-45), avisos de limites do dado (T-42) e o `rebuild` com `--somente-propria` (T-35).

### T-27 — Fechar as decisões da turma na spec e nos ADRs

Aplicar as decisões do aluno na spec, no plano e nos ADR-009 e ADR-010, sem código.
- **Coorte da pergunta 3:** no mínimo 10 cartas; abaixo disso a coleção sai só da pergunta 3, com motivo, e segue nas perguntas 4 e 5. Trocar o exemplo do RF-28 para uma coleção de 10 cartas (cinco de US$ 10 para US$ 12 e cinco de US$ 20 para US$ 22, PTAX de venda 5,00 e 5,50): valores diários R$ 750,00 e R$ 935,00, índice 100 e 124,67, PTAX 100 e 110.
- **Pergunta 5:** desvio-padrão amostral (n−1); `Code Card` não é excluído; filtro de US$ 5 no preço do acabamento fixado em D0.
- **Pergunta 4:** por coleção, como na tabela do enunciado, com a POR destacada (acrescentar ao RF-29 e ao RF-31).
- **Colunas extras** (inclusive `cadastro_retroativo`): ignoradas, com aviso nos limites do dado (RF-32).
- **Moeda diferente de USD** em qualquer linha de uma coleção: coleção excluída, com motivo.
- **Rótulo de data:** aceitar o de cada coleção, com aviso.
- **Falha total do bucket:** o `rebuild` termina com código 3, mantém a silver e a gold próprias gravadas e o `turma.duckdb` anterior intacto. A fase da turma é ligada por padrão e `--somente-propria` a desliga.
- **Parquet da turma:** `gold/group_id=24587/turma/<tabela>.parquet` (muda o RF-25 e o plano).
- **Exceção ao RNF-07:** a única mudança em teste existente é acrescentar `--somente-propria` à chamada de `test_rebuild_command_loads_env_builds_silver_then_gold_and_prints_results`.
- **Tempo do `rebuild`:** ler só partições `data=` dentro da janela e registrar o tempo medido.
- Remover os `[PERGUNTA EM ABERTO]` resolvidos e a seção "Perguntas em aberto" da spec, e os equivalentes nos ADRs.

**Atende:** RF-22 a RF-32, RNF-06 a RNF-10 (documentação).  
**Dependências:** nenhuma.  
**Arquivos:** `specs/spec_turma.md`, `specs/plan_turma.md`, `docs/adr/009-universo-e-janela-da-turma.md`, `docs/adr/010-leitura-da-silver-dos-pares.md`.  
**Testes:** nenhum (documentação).  
**Verificar:** `grep -n "PERGUNTA EM ABERTO" specs/spec_turma.md docs/adr/009-universo-e-janela-da-turma.md docs/adr/010-leitura-da-silver-dos-pares.md` e `grep -n "gold/group_id=24587/turma/" specs/spec_turma.md specs/plan_turma.md`.  
**Pronto quando:** o primeiro grep só acha a menção na linha de convenção da spec, o segundo acha o novo caminho nos dois arquivos, e o aluno revisou o diff.  
**Commit:** `docs(T-27): fechar decisões da turma na spec e nos ADRs [RF-22 a RF-32, RNF-07]`  
**Estimativa:** M. **Cortável:** não.

### T-28 — Criar fixtures sintéticas e S3 simulado da turma

Criar o S3 de mentira que implementa `list_objects_v2` (com paginação), `get_object` e `put_object`, registra todas as chamadas e monta Parquet com PyArrow, mais as fábricas de coleções sintéticas (2 a 3 por teste): coleção válida, com coluna extra, sem `market_price`, com moeda `BRL` e com poucas datas.

**Atende:** RNF-08.  
**Dependências:** T-27.  
**Arquivos:** `tests/turma/__init__.py`, `tests/turma/conftest.py`, `tests/turma/test_fixtures.py`.  
**Testes:** `test_fixtures_s3_registra_chamadas_e_pagina_listagem`, `test_fixtures_geram_parquet_com_contrato`.  
**Verificar:** `python -m pytest -q tests/turma/test_fixtures.py`.  
**Pronto quando:** o S3 simulado devolve as chaves paginadas, guarda cada chamada de escrita ou remoção e os Parquets gerados têm as 11 colunas do contrato.  
**Commit:** `test(T-28): fixtures sintéticas e S3 simulado da turma [RNF-08]`  
**Estimativa:** M. **Cortável:** não.

### T-29 — Registrar a tabela de nomes e descobrir o universo

Guardar a tabela fixa de nomes das coleções e implementar `ReadOnlyS3` (só listar e ler) e `list_universe`, que lista `silver/preco_diario/` e agrupa por `group_id` e `data=` sem baixar arquivo. A regra de nomes: sigla da tabela fixa e nome de `silver/colecao`; grupo fora da tabela usa sigla e nome da `silver/colecao`; sem `silver/colecao`, só o id.

**Atende:** RF-22.  
**Dependências:** T-28.  
**Arquivos:** `src/tcg_pipeline/turma_nomes.py`, `src/tcg_pipeline/turma_reader.py`, `tests/turma/test_universo.py`.  
**Testes:** `test_universo_lista_so_colecoes_com_silver_de_preco`, `test_universo_nao_baixa_arquivos`, `test_nomes_turma_usa_tabela_fixa_e_silver_colecao`, `test_read_only_s3_nao_expoe_escrita`.  
**Verificar:** `python -m pytest -q tests/turma/test_universo.py -k "universo or nomes"`.  
**Pronto quando:** com A, B e POR com silver e Z sem, o universo é {A, B, POR}; nenhuma chamada `get_object` ocorre; o adaptador não tem `put_object` nem remoção.  
**Commit:** `feat(T-29): descobrir o universo da turma e registrar nomes [RF-22]`  
**Estimativa:** P. **Cortável:** não.

### T-30 — Definir a janela e excluir coleções por falta de datas

Implementar `compute_window` (início = menor `data=` da própria coleção; fim = maior `data=` do universo) e a regra de exclusão de coleção com menos de 2 datas na janela, com o motivo.

**Atende:** RF-23.  
**Dependências:** T-29.  
**Arquivos:** `src/tcg_pipeline/turma_reader.py`, `tests/turma/test_janela.py`.  
**Testes:** `test_janela_comeca_na_primeira_data_propria_e_termina_na_maior_do_universo`, `test_janela_colecao_com_menos_de_2_datas_e_excluida_com_motivo`, `test_janela_primeiro_e_ultimo_dia_por_colecao`, `test_janela_sem_partições_da_propria_colecao_e_erro_registrado`.  
**Verificar:** `python -m pytest -q tests/turma/test_janela.py`.  
**Pronto quando:** coleções sintéticas com 3, 2, 1 e 0 datas na janela dão duas incluídas e duas excluídas, com `motivo_exclusao` preenchido.  
**Commit:** `feat(T-30): janela comum e exclusão por datas [RF-23]`  
**Estimativa:** P. **Cortável:** não.

### T-31 — Ler a silver dos pares em somente leitura, com schema e moeda

Implementar `read_peer`: baixar só as partições `data=` dentro da janela (poda por data), selecionar as colunas do contrato, validar nomes e tipos, excluir a coleção com schema fora do contrato ou com moeda diferente de `USD` em qualquer linha, e converter erro de leitura de uma coleção em exclusão com motivo sem credenciais e sem derrubar o `rebuild`.

**Atende:** RF-24, RNF-06, RNF-09.  
**Dependências:** T-30.  
**Arquivos:** `src/tcg_pipeline/turma_reader.py`, `tests/turma/test_leitura_pares.py`.  
**Testes:** `test_poda_data_nao_baixa_particoes_antes_da_janela`, `test_leitura_pares_ignora_colunas_extras`, `test_schema_invalido_exclui_so_a_colecao_afetada`, `test_moeda_nao_usd_exclui_a_colecao_inteira`, `test_erro_de_leitura_de_uma_colecao_vira_exclusao_sem_credenciais`, `test_leitura_pares_so_chama_listar_e_ler`.  
**Verificar:** `python -m pytest -q tests/turma/test_leitura_pares.py`.  
**Pronto quando:** o S3 simulado registra zero escritas e zero remoções; a coleção sem `market_price` e a de moeda `BRL` ficam excluídas com motivo; as demais seguem e a mensagem de exclusão não contém chave nem endpoint.  
**Commit:** `feat(T-31): ler silver dos pares em somente leitura [RF-24, RNF-06, RNF-09]`  
**Estimativa:** G. **Cortável:** não.

### T-32 — Construir as três tabelas e converter para reais

Implementar `build_turma_tables`: montar `fato_preco_turma`, `dim_produto_turma` e `dim_colecao_turma` com os schemas do plano (só cartas), incluindo a própria coleção, e converter para reais por ASOF com `cotacao_venda` da `cambio_diario` da silver própria, guardando `cotacao_aplicada` e `data_ptax`.

**Atende:** RF-25, RF-26.  
**Dependências:** T-31.  
**Arquivos:** `src/tcg_pipeline/turma.py`, `tests/turma/test_tabelas_turma.py`, `tests/turma/test_conversao_turma.py`.  
**Testes:** `test_tabelas_turma_tem_tres_tabelas_com_tipos_e_sem_chave_duplicada`, `test_tabelas_turma_so_tem_cartas_de_colecoes_incluidas`, `test_conversao_turma_usa_cotacao_da_data_e_a_anterior_em_dia_sem_ptax`, `test_conversao_turma_preco_nulo_em_usd_gera_brl_nulo`.  
**Verificar:** `python -m pytest -q tests/turma -k "tabelas_turma or conversao_turma"`.  
**Pronto quando:** com PTAX 5,00 em 07/12 e 5,50 em 08/12, os valores usam a cotação da própria data, um preço em dia sem PTAX usa a anterior com `data_ptax` menor, e preço nulo em USD gera BRL nulo, nunca zero.  
**Commit:** `feat(T-32): construir tabelas da turma e converter para reais [RF-25, RF-26]`  
**Estimativa:** M. **Cortável:** não.

### T-33 — Selecionar o acabamento por coleção e aplicar a coorte mínima

Criar o fragmento `queries/selecao_turma.sql` (D0 por coleção e acabamento fixado: maior `market_price_usd` não nulo e, em empate, menor `acabamento`) e a regra de coorte da pergunta 3 (cartas com preço em todas as datas da coleção, sem `Code Card`), que tira da pergunta 3 a coleção com menos de 10 cartas na coorte, com o motivo em `motivo_exclusao_p3` de `dim_colecao_turma`, sem tirá-la das perguntas 4 e 5.

**Atende:** RF-27, RF-28.  
**Dependências:** T-32.  
**Arquivos:** `src/tcg_pipeline/queries/selecao_turma.sql`, `src/tcg_pipeline/queries/__init__.py`, `src/tcg_pipeline/turma.py`, `tests/turma/test_selecao_turma.py`.  
**Testes:** `test_selecao_turma_fixa_acabamento_de_maior_preco_em_d0`, `test_selecao_turma_empate_usa_menor_acabamento`, `test_selecao_turma_selado_fica_fora`, `test_selecao_turma_carta_sem_preco_em_d0_sai`, `test_coorte_minima_tira_so_da_pergunta_3_a_colecao_com_menos_de_10_cartas`.  
**Verificar:** `python -m pytest -q tests/turma/test_selecao_turma.py`.  
**Pronto quando:** com dois acabamentos de US$ 10 e US$ 12 em D0, só o de US$ 12 é usado; uma coleção com 9 cartas na coorte tem `motivo_exclusao_p3` preenchido e segue `incluida`; uma com 10 entra na pergunta 3.  
**Commit:** `feat(T-33): selecionar acabamento e aplicar coorte mínima [RF-27, RF-28]`  
**Estimativa:** M. **Cortável:** não.

### T-34 — Persistir as tabelas da turma com escrita restrita

Implementar `persist_turma` e o `OwnPrefixWriter`: gravar cada tabela em `gold/group_id=24587/turma/<tabela>.parquet` (só chaves sob `gold/group_id=24587/`, sem remoção) e criar o `turma.duckdb` em arquivo temporário, trocando pelo definitivo só no fim, sem abrir nem alterar o `gold.duckdb`.

**Atende:** RF-25, RNF-06.  
**Dependências:** T-33.  
**Arquivos:** `src/tcg_pipeline/turma.py`, `tests/turma/test_persistencia_turma.py`.  
**Testes:** `test_persist_turma_grava_tres_parquets_em_gold_turma`, `test_persist_turma_cria_turma_duckdb_dos_parquets`, `test_persist_turma_troca_atomica_preserva_arquivo_anterior_em_falha`, `test_writer_recusa_chave_fora_de_group_id_24587`, `test_persist_turma_nao_toca_no_gold_duckdb`.  
**Verificar:** `python -m pytest -q tests/turma/test_persistencia_turma.py`.  
**Pronto quando:** as três chaves `gold/group_id=24587/turma/*.parquet` existem no S3 simulado, a tentativa de gravar em outra chave falha, uma falha no meio mantém o `turma.duckdb` anterior e o hash do `gold.duckdb` não muda.  
**Commit:** `feat(T-34): persistir tabelas da turma com escrita restrita [RF-25, RNF-06]`  
**Estimativa:** M. **Cortável:** não.

### T-35 — Acrescentar a fase da turma ao rebuild e a opção `--somente-propria`

Depois da silver e da gold próprias, o `rebuild` executa a fase da turma por padrão e imprime o bloco "Turma gravada:" com as chaves e as coleções excluídas com motivo. `--somente-propria` pula a fase da turma e deixa o comando igual ao de hoje. **Exceção ao RNF-07:** acrescentar `--somente-propria` à chamada de `test_rebuild_command_loads_env_builds_silver_then_gold_and_prints_results`, sem mudar nenhuma asserção dele.

**Atende:** RF-25, RNF-07.  
**Dependências:** T-34.  
**Arquivos:** `src/tcg_pipeline/cli.py`, `tests/unit/test_collection.py` (só a linha da chamada), `tests/turma/test_rebuild_turma.py`.  
**Testes:** `test_rebuild_executa_fase_da_turma_depois_de_silver_e_gold`, `test_somente_propria_nao_lista_nem_le_pares`, `test_somente_propria_nao_cria_turma_duckdb`, `test_rebuild_imprime_chaves_e_exclusoes_da_turma`.  
**Verificar:** `python -m pytest -q tests/turma/test_rebuild_turma.py tests/unit/test_collection.py -k rebuild`.  
**Pronto quando:** os testes novos passam e o teste antigo passa com a única mudança da linha da chamada, sem outra asserção alterada.  
**Commit:** `feat(T-35): fase da turma no rebuild e --somente-propria [RF-25, RNF-07]`  
**Estimativa:** M. **Cortável:** não.

### T-36 — Tratar a falha total do bucket, medir o tempo e proteger os logs

Falha total na listagem do bucket (`TurmaReadError`): registrar o erro sem credenciais, manter a silver e a gold próprias gravadas e o `turma.duckdb` anterior intacto, e terminar com código 3. Registrar no log o tempo da fase da turma e o número de partições lidas.

**Atende:** RF-24, RF-25, RNF-09.  
**Dependências:** T-35.  
**Arquivos:** `src/tcg_pipeline/cli.py`, `src/tcg_pipeline/turma_reader.py`, `tests/turma/test_rebuild_turma.py`.  
**Testes:** `test_falha_total_bucket_termina_com_codigo_3_e_preserva_saidas`, `test_tempo_rebuild_turma_e_logado_com_particoes_lidas`, `test_sem_credenciais_no_log_nem_nas_mensagens`.  
**Verificar:** `python -m pytest -q tests/turma/test_rebuild_turma.py -k "falha_total_bucket or tempo_rebuild or sem_credenciais"`.  
**Pronto quando:** com a listagem falhando, o código de saída é 3, a gold própria foi gravada, o `turma.duckdb` anterior permanece e o log tem o tempo sem nenhuma chave de acesso nem endpoint.  
**Commit:** `feat(T-36): falha total do bucket, tempo e logs seguros no rebuild [RF-24, RF-25, RNF-09]`  
**Estimativa:** P. **Cortável:** não.

### T-37 — Implementar a consulta da pergunta 3

Consulta sobre `turma.duckdb` com o fragmento de seleção: valor diário em BRL e USD pela coorte, índice base 100 por coleção e PTAX base 100 na primeira data da janela, com a POR sinalizada e a contagem de cartas fora da coorte.

**Atende:** RF-28.  
**Dependências:** T-33, T-34.  
**Arquivos:** `src/tcg_pipeline/queries/pergunta_3.sql`, `src/tcg_pipeline/queries/__init__.py`, `tests/turma/test_queries_turma.py`.  
**Testes:** `test_pergunta_3_valores_indices_e_ptax_do_exemplo`, `test_pergunta_3_exclui_code_card_e_cartas_fora_da_coorte`, `test_pergunta_3_marca_a_colecao_do_aluno`.  
**Verificar:** `python -m pytest -q tests/turma/test_queries_turma.py -k pergunta_3`.  
**Pronto quando:** a coleção de 10 cartas do exemplo dá R$ 750,00 e R$ 935,00, índice 100 e 124,67 e PTAX 100 e 110; `Code Card` e cartas com lacuna não entram na soma.  
**Commit:** `feat(T-37): consultar valor e índice da pergunta 3 [RF-28]`  
**Estimativa:** M. **Cortável:** não.

### T-38 — Implementar a consulta da pergunta 4 por coleção

Participação de cada raridade no valor do último dia de cada coleção e menor número de cartas que alcança 80%, com cartas fora por falta de preço ou de raridade, sem `Code Card`, com a POR sinalizada.

**Atende:** RF-29.  
**Dependências:** T-33, T-34.  
**Arquivos:** `src/tcg_pipeline/queries/pergunta_4_turma.sql`, `src/tcg_pipeline/queries/__init__.py`, `tests/turma/test_queries_turma.py`.  
**Testes:** `test_pergunta_4_turma_participacoes_somam_100_e_contagem_para_80`, `test_pergunta_4_turma_conta_cartas_fora_e_exclui_code_card`.  
**Verificar:** `python -m pytest -q tests/turma/test_queries_turma.py -k pergunta_4_turma`.  
**Pronto quando:** cartas de R$ 50 (Rare), R$ 30, R$ 10 e R$ 10 (Common) dão 50% e 50%, soma 100% e 2 cartas para 80%, por coleção.  
**Commit:** `feat(T-38): consultar concentração por coleção da pergunta 4 [RF-29]`  
**Estimativa:** P. **Cortável:** não.

### T-39 — Implementar a consulta da pergunta 5

Retorno do período e volatilidade (desvio-padrão amostral, n−1) de cartas acima de US$ 5 no preço do acabamento fixado em D0, com 3 ou mais observações e 2 ou mais retornos diários entre datas consecutivas, sem excluir `Code Card`, com dados da carta para imagem e link.

**Atende:** RF-30.  
**Dependências:** T-33, T-34.  
**Arquivos:** `src/tcg_pipeline/queries/pergunta_5.sql`, `src/tcg_pipeline/queries/__init__.py`, `tests/turma/test_queries_turma.py`.  
**Testes:** `test_pergunta_5_retorno_e_volatilidade_do_exemplo`, `test_pergunta_5_exclui_carta_de_4_dolares_e_carta_com_2_observacoes`, `test_pergunta_5_nao_atravessa_lacuna_nos_retornos_diarios`, `test_pergunta_5_mantem_code_card`.  
**Verificar:** `python -m pytest -q tests/turma/test_queries_turma.py -k pergunta_5`.  
**Pronto quando:** US$ 6,00, 6,60 e 6,60 com PTAX constante de 5,00 dão retorno de 10%, retornos diários de 10% e 0% e volatilidade de 7,07%.  
**Commit:** `feat(T-39): consultar retorno e risco da pergunta 5 [RF-30]`  
**Estimativa:** M. **Cortável:** não.

### T-40 — Criar a camada de dados e as figuras da turma

Módulo com `get_turma_database_path` (variável `TURMA_DB_PATH`, padrão `turma.duckdb` na raiz), `open_turma_database` em modo somente leitura com mensagem do `rebuild` quando falta o arquivo, as funções de dados das perguntas 3, 4 por coleção e 5 e dos limites, e as figuras Plotly (linhas por coleção com a PTAX e a POR destacada; barras a 100% por coleção com a POR destacada, sem raridade oculta e com a contagem ao lado; dispersão risco × retorno com cor por coleção).

**Atende:** RF-31.  
**Dependências:** T-37, T-38, T-39.  
**Arquivos:** `src/tcg_pipeline/turma_dashboard_data.py`, `tests/turma/test_dashboard_data_turma.py`.  
**Testes:** `test_turma_database_abre_somente_leitura_e_avisa_quando_falta`, `test_turma_dados_das_tres_perguntas_e_dos_limites`, `test_figura_pergunta_3_destaca_a_por_e_inclui_ptax`, `test_figura_pergunta_4_turma_soma_100_e_nenhuma_raridade_oculta`, `test_figura_pergunta_5_cor_por_colecao_e_imagem_no_cursor`.  
**Verificar:** `python -m pytest -q tests/turma/test_dashboard_data_turma.py`.  
**Pronto quando:** as funções devolvem os valores do exemplo a partir de um `turma.duckdb` temporário e as figuras têm os traços esperados.  
**Commit:** `feat(T-40): dados e figuras da turma para o dashboard [RF-31]`  
**Estimativa:** M. **Cortável:** não (a imagem no cursor da pergunta 5 é cortável).

### T-41 — Criar a página da turma e o estilo compartilhado

Criar `dashboard/pages/turma.py` com as seções das perguntas 3, 4 por coleção e 5, seletor BRL/USD, imagem e link, e `dashboard/estilo.py` com o CSS do `app.py`, sem alterar o `app.py`. Sem `turma.duckdb`, a página mostra a orientação do `rebuild` e não falha. A página não lê variáveis `S3_*`.

**Atende:** RF-31, RNF-10.  
**Dependências:** T-40.  
**Arquivos:** `dashboard/pages/turma.py`, `dashboard/estilo.py`, `tests/turma/test_pagina_turma.py`.  
**Testes:** `test_dashboard_turma_mostra_tres_secoes_com_por_destacada`, `test_dashboard_turma_ponto_da_pergunta_5_tem_imagem_e_link`, `test_dashboard_sem_s3_roda_sem_variaveis_s3`, `test_dashboard_turma_sem_banco_mostra_orientacao`.  
**Verificar:** `python -m pytest -q tests/turma/test_pagina_turma.py`.  
**Pronto quando:** o AppTest da página roda sem exceção e sem `S3_*`, e o AppTest do `app.py` continua passando.  
**Commit:** `feat(T-41): página da turma no dashboard [RF-31, RNF-10]`  
**Estimativa:** G. **Cortável:** parcialmente (seletor USD das perguntas 4 e 5, `estilo.py` e imagem no cursor).

### T-42 — Exibir os avisos de limites do dado da turma

Mostrar a janela e as datas por coleção, as coleções excluídas com o motivo, a série curta, a silver dos colegas não auditada, o rótulo de data de cada coleção aceito como está, a PTAX com base 100 no primeiro dia da janela (coleções que começam depois têm a base numa data posterior) e o aviso de que colunas extras, como `cadastro_retroativo`, são ignoradas. Na pergunta 5, aviso de série curta e mensagem quando nenhuma carta atende às regras.

**Atende:** RF-32.  
**Dependências:** T-41.  
**Arquivos:** `dashboard/pages/turma.py`, `src/tcg_pipeline/turma_dashboard_data.py`, `tests/turma/test_pagina_turma.py`.  
**Testes:** `test_avisos_turma_mostra_excluida_com_motivo_e_serie_curta`, `test_avisos_turma_mostra_silver_nao_auditada_rotulo_de_data_e_base_da_ptax`, `test_avisos_turma_avisa_colunas_extras_ignoradas`, `test_avisos_turma_pergunta_5_sem_cartas_nao_mostra_grafico_vazio`.  
**Verificar:** `python -m pytest -q tests/turma/test_pagina_turma.py -k avisos_turma`.  
**Pronto quando:** os textos aparecem no AppTest com uma coleção sintética excluída por 1 data na janela.  
**Commit:** `feat(T-42): avisar limites do dado da turma [RF-32]`  
**Estimativa:** P. **Cortável:** não.

### T-43 — Testar que nada é escrito fora de `group_id=24587`

Teste de ponta a ponta do `rebuild` sintético com o S3 simulado, conferindo todas as chamadas de escrita e remoção, e que nenhuma chave de par foi tocada.

**Atende:** RNF-06.  
**Dependências:** T-35, T-36.  
**Arquivos:** `tests/turma/test_escrita_restrita.py`.  
**Testes:** `test_escrita_fora_do_prefixo_rebuild_completo_so_grava_sob_group_id_24587`, `test_escrita_fora_do_prefixo_nenhuma_remocao_e_nenhuma_chave_de_par_alterada`.  
**Verificar:** `python -m pytest -q tests/turma/test_escrita_restrita.py`.  
**Pronto quando:** todas as chamadas `put_object` têm chave sob `group_id=24587`, não há remoção e o conteúdo das chaves dos pares é idêntico antes e depois.  
**Commit:** `test(T-43): garantir escrita só sob group_id=24587 na turma [RNF-06]`  
**Estimativa:** P. **Cortável:** não.

### T-44 — Testar leitura de pares e escrita restrita com MinIO real

Teste de integração com MinIO via Testcontainers (como `tests/integration/test_raw_minio.py`), com skip sem Docker: lê silver de duas coleções criadas pelo teste e grava só sob `group_id=24587`.

**Atende:** RNF-06, RNF-08.  
**Dependências:** T-35.  
**Arquivos:** `tests/integration/test_turma_minio.py`.  
**Testes:** `test_turma_leitura_e_escrita_restrita_contra_minio_real`.  
**Verificar:** `python -m pytest -q tests/integration/test_turma_minio.py`.  
**Pronto quando:** com Docker, o teste passa e demonstra leitura dos pares e gravação restrita; sem Docker, é pulado.  
**Commit:** `test(T-44): validar turma com MinIO real [RNF-06, RNF-08]`  
**Estimativa:** M. **Cortável:** sim, é o primeiro corte.

### T-45 — Rodar o teste de regressão do RNF-07

Teste que confirma que o `gold.duckdb` não muda com a fase da turma (hash antes e depois) e que as consultas das perguntas 1, 2 e 4 da POR devolvem o mesmo resultado, mais a execução da suíte completa.

**Atende:** RNF-07.  
**Dependências:** T-35, T-41.  
**Arquivos:** `tests/turma/test_regressao.py`.  
**Testes:** `test_regressao_gold_duckdb_nao_muda_com_a_fase_da_turma`, `test_regressao_perguntas_1_2_e_4_da_por_inalteradas`.  
**Verificar:** `python -m pytest -q --ignore=tests/turma` (esperado: 106 passed e 1 skipped) e `python -m pytest -q` (suíte completa sem falhas).  
**Pronto quando:** os 106 testes existentes passam, com a única mudança de teste existente a da T-35, e os dois testes de regressão passam.  
**Commit:** `test(T-45): provar não regressão da coleção POR [RNF-07]`  
**Estimativa:** P. **Cortável:** não.

### T-46 — Rodar o rebuild real e registrar o tempo e as chaves

Executar `python -m tcg_pipeline.cli rebuild --responsavel "Seu Nome Completo"` contra o bucket, com o aluno presente, e registrar em `docs/evidencias/` a saída (sem credenciais), o tempo medido, as coleções incluídas e excluídas e a listagem de leitura das chaves gravadas em `gold/group_id=24587/turma/`. Não grava fora de `group_id=24587`.

**Atende:** RF-24, RF-25, RNF-06.  
**Dependências:** T-36, T-43, T-45.  
**Arquivos:** `docs/evidencias/turma_rebuild_1.txt`.  
**Testes:** nenhum (evidência manual).  
**Verificar:** `python -m tcg_pipeline.cli rebuild --responsavel "Seu Nome Completo"` e `grep -ciE "S3_|secret|access" docs/evidencias/turma_rebuild_1.txt` (esperado: 0).  
**Pronto quando:** o comando termina com código 0, o arquivo de evidência tem o tempo, as chaves `gold/group_id=24587/turma/*.parquet` e as exclusões, e a conferência manual mostra que só o prefixo da coleção 24587 foi escrito.  
**Commit:** `docs(T-46): registrar rebuild real da turma [RF-24, RF-25, RNF-06]`  
**Estimativa:** M. **Cortável:** não.

### T-47 — Documentar a turma no README

Documentar o `rebuild` com a fase da turma por padrão, `--somente-propria`, a página `turma` do dashboard, o `turma.duckdb`, o código de saída 3 e os limites do dado da turma, sem valores de credenciais.

**Atende:** RF-25, RF-31, RF-32, RNF-02.  
**Dependências:** T-46.  
**Arquivos:** `README.md`.  
**Testes:** nenhum (documentação).  
**Verificar:** `grep -nE "somente-propria|turma.duckdb|pages/turma|código 3" README.md`.  
**Pronto quando:** o grep acha os quatro temas e o aluno confirma que a sequência clone até dashboard continua correta.  
**Commit:** `docs(T-47): documentar a extensão turma no README [RF-25, RF-31, RF-32]`  
**Estimativa:** P. **Cortável:** não.

### T-48 — Atualizar a rastreabilidade com status e evidência reais

Atualizar as linhas RF-22 a RF-32 e RNF-06 a RNF-10 de `docs/rastreabilidade.md` com componentes, testes coletados por `pytest --collect-only -q`, estado (`atendido`, `parcial` ou `não atendido`) e razão, e regenerar as três listas do rodapé.

**Atende:** RF-22 a RF-32, RNF-06 a RNF-10.  
**Dependências:** T-46.  
**Arquivos:** `docs/rastreabilidade.md`.  
**Testes:** nenhum (documentação).  
**Verificar:** `python -m pytest --collect-only -q` e `grep -c "planejado" docs/rastreabilidade.md` (esperado: 0).  
**Pronto quando:** nenhuma linha da turma fica "planejado" e todo teste citado aparece na coleta.  
**Commit:** `docs(T-48): atualizar rastreabilidade da turma [RF-22 a RF-32]`  
**Estimativa:** P. **Cortável:** não.

### T-49 — Atualizar o ATAM com os números reais da turma

Acrescentar ao `docs/atam.md` o universo real, as coleções incluídas e excluídas, o tempo medido do `rebuild` e o efeito sobre os cenários C10 e R9.

**Atende:** OBJ-03 a OBJ-05 (análise de risco).  
**Dependências:** T-46.  
**Arquivos:** `docs/atam.md`.  
**Testes:** nenhum (documentação).  
**Verificar:** `grep -nE "turma.duckdb|tempo|excluída" docs/atam.md`.  
**Pronto quando:** os números vêm de `docs/evidencias/turma_rebuild_1.txt` e nenhuma afirmação sem evidência fica sem a marca de hipótese.  
**Commit:** `docs(T-49): atualizar ATAM com números reais da turma [RF-22, RF-23]`  
**Estimativa:** P. **Cortável:** sim.

### T-50 — Registrar os prompts da extensão em `docs/prompts.md`

Acrescentar ao `docs/prompts.md` os prompts desta extensão (spec, plano, tarefas e implementação), sem credenciais.

**Atende:** documentação do processo.  
**Dependências:** T-49 (ou T-48, se T-49 for cortada).  
**Arquivos:** `docs/prompts.md`.  
**Testes:** nenhum (documentação).  
**Verificar:** `git diff --stat docs/prompts.md` e `grep -ciE "S3_ACCESS|S3_SECRET" docs/prompts.md` (esperado: 0).  
**Pronto quando:** os prompts estão na ordem em que foram usados e o grep não acha segredos.  
**Commit:** `docs(T-50): registrar prompts da extensão turma [RF-22..32]`  
**Estimativa:** P. **Cortável:** sim.

# Tarefas — Gold e dashboard POR

Cada tarefa de implementação deve ser um commit separado, no formato indicado.
Os testes usam dados pequenos/conhecidos e S3 simulado; não usam rede nem
credenciais reais.

### T-13 — Declarar dependências gold e dashboard

Adicionar DuckDB, Streamlit e Plotly às dependências do projeto.  
**Atende:** RF-14, RF-20.  
**Arquivos:** `requirements.txt`.  
**Pronto quando:** `./.venv/bin/pip install -r requirements.txt` termina sem erro
e `./.venv/bin/python -c "import duckdb, streamlit, plotly"` funciona.  
**Commit:** `feat(T-13): dependências para gold e dashboard [RF-14, RF-20]`

### T-14 — Registrar decisões gold e revisar ADR-006

Registrar a decisão de usar `cotacao_venda` e obter revisão das hipóteses de
acabamento, raridades, dimensões derivadas e preço nulo antes de implementá-las.  
**Atende:** RF-15, RF-18, RF-19.  
**Arquivos:** `docs/adr/006-acabamento-por-carta.md`,
`docs/adr/007-conversao-cotacao-venda.md`.  
**Pronto quando:** `grep -nE 'Decisão:|Alternativas:|RF-15|cotacao_venda' docs/adr/007-conversao-cotacao-venda.md`
confirma a decisão e alternativas, e o ADR-006 foi revisado pelo aluno.  
**Commit:** `docs(T-14): registrar decisões da camada gold [RF-15, RF-18, RF-19]`

### T-15 — Construir tabelas gold e conversão PTAX

Implementar as seis tabelas, seus grãos e schemas propostos, incluindo conversão
USD→BRL pelo ASOF JOIN da PTAX de fechamento e rastreabilidade das datas.  
**Atende:** RF-14, RF-15, RNF-04.  
**Arquivos:** `src/tcg_pipeline/gold.py`, `tests/gold/test_gold.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_gold.py -k 'esquema or conversao or rastreabilidade'`
passa com silver sintética, incluindo sábado e preços nulos.  
**Commit:** `feat(T-15): construir modelo gold e conversão PTAX [RF-14, RF-15, RNF-04]`

### T-16 — Gravar Parquet gold e derivar DuckDB

Gravar cada tabela em Parquet no prefixo contratado e derivar `gold.duckdb`
desses mesmos arquivos.  
**Atende:** RF-14, RF-21.  
**Arquivos:** `src/tcg_pipeline/gold.py`, `tests/gold/test_gold.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_gold.py -k 'parquet or duckdb'`
valida as seis chaves, conteúdo Parquet e tabelas locais usando S3 simulado.  
**Commit:** `feat(T-16): persistir tabelas gold em Parquet [RF-14, RF-21]`

### T-17 — Estender rebuild para gold

Estender `rebuild --responsavel` para chamar silver e depois gold, reportando
as chaves gravadas sem depender de gold anterior.  
**Atende:** RF-21.  
**Arquivos:** `src/tcg_pipeline/cli.py`, `tests/unit/test_collection.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/unit/test_collection.py -k rebuild`
passa com S3 simulado e verifica a ordem das etapas.  
**Commit:** `feat(T-17): estender rebuild para gold [RF-21]`

### T-18 — Implementar consulta da pergunta 1

Implementar os rankings de altas e baixas com filtros, decomposição, imagem e
link conforme RF-17.  
**Atende:** RF-16, RF-17.  
**Arquivos:** `src/tcg_pipeline/queries/pergunta_1.sql`, `tests/gold/test_queries.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_queries.py -k pergunta_1`
passa com preços pequenos e conhecidos, incluindo carta excluída e preço mínimo.  
**Commit:** `feat(T-18): consultar rankings da pergunta 1 [RF-16, RF-17]`

### T-19 — Implementar consulta da pergunta 2

Implementar as séries de selados e cartas Double Rare em diante, fixando o
acabamento em D0 e respeitando a coorte com preço nulo.  
**Atende:** RF-18.  
**Arquivos:** `src/tcg_pipeline/queries/pergunta_2.sql`, `tests/gold/test_queries.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_queries.py -k pergunta_2`
valida índices base 100, seleção fixa e resultado nulo sem recompor a coorte.  
**Commit:** `feat(T-19): consultar séries da pergunta 2 [RF-18]`

### T-20 — Implementar consulta da pergunta 4

Implementar a concentração por raridade e a contagem necessária para atingir
80%, contando somente cartas uma vez.  
**Atende:** RF-19.  
**Arquivos:** `src/tcg_pipeline/queries/pergunta_4.sql`, `tests/gold/test_queries.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_queries.py -k pergunta_4`
valida percentuais, limite de 80%, exclusão de selados/Code Cards e preço nulo.  
**Commit:** `feat(T-20): consultar concentração da pergunta 4 [RF-19]`

### T-21 — Exibir perguntas no dashboard

Implementar o dashboard Streamlit com as três perguntas, BRL padrão, controle
USD, gráficos Plotly e imagens/links do ranking.  
**Atende:** RF-20, RNF-05.  
**Arquivos:** `dashboard/app.py`, `tests/gold/test_dashboard.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_dashboard.py`
passa usando DuckDB temporário, sem S3.  
**Commit:** `feat(T-21): exibir perguntas gold no dashboard [RF-20, RNF-05]`

### T-22 — Validar integração gold

Testar o rebuild completo com dados sintéticos, cliente S3 simulado e consultas,
sem rede ou credenciais reais.  
**Atende:** RF-14 a RF-21, RNF-04, RNF-05.  
**Arquivos:** `tests/gold/test_integration.py`.  
**Pronto quando:** `./.venv/bin/python -m pytest -q tests/gold/test_integration.py`
valida as seis tabelas DuckDB e os Parquets gold.  
**Commit:** `test(T-22): validar reconstrução integrada gold [RF-14 a RF-21]`

### T-23 — Documentar clone até o dashboard

Documentar no README a instalação, configuração local segura, rebuild e
inicialização do dashboard a partir de um clone limpo.  
**Atende:** RF-20, RF-21, RNF-02.  
**Arquivos:** `README.md`.  
**Pronto quando:** `grep -nE 'requirements.txt|.env.example|rebuild --responsavel|streamlit run dashboard/app.py' README.md`
encontra a sequência, sem valores de credenciais.  
**Commit:** `docs(T-23): documentar execução do dashboard [RF-20, RF-21, RNF-02]`

### T-24 — Conferir segredos antes da entrega

Registrar no README o checklist final e revisar os arquivos staged para
confirmar que nenhum segredo foi incluído.  
**Atende:** RNF-02.  
**Arquivos:** `README.md` e arquivos staged (inspeção).  
**Pronto quando:** `git diff --cached --check && git check-ignore -q .env && ! git diff --cached --name-only | grep -Fxq .env`
passa e a revisão do diff confirma ausência de valores secretos; se houver
segredo, interromper antes do commit.  
**Commit:** `docs(T-24): registrar conferência final de segredos [RNF-02]`

### T-25 — Testar gravador raw com MinIO real

Adicionar dependências de Testcontainers e MinIO para testar o gravador do raw
contra um serviço MinIO real iniciado pelo teste.
**Atende:** RF-04.
**Arquivos:** `tests/integration/test_raw_minio.py`, `requirements.txt`.
**Pronto quando:** `pytest tests/integration/test_raw_minio.py` passa e demonstra:
(a) gravação nova; (b) repetição idêntica sem alterar o objeto; (c) conteúdo
diferente recusado com o objeto original preservado; (d) escrita em outro
`group_id` recusada.
**Commit:** `test(T-25): validar gravador raw com MinIO [RF-04]`

### T-26 — Testar cliente TCGCSV com VCR

Adicionar VCR e cassettes para testar o cliente TCGCSV sem depender de rede.
**Atende:** RF-01, RF-02.
**Arquivos:** `tests/integration/test_tcgcsv_vcr.py`, `tests/cassettes/`,
`requirements.txt`.
**Pronto quando:** `pytest tests/integration/test_tcgcsv_vcr.py` passa sem rede
usando a cassette gravada, verificando os três endpoints, o `User-Agent` e que
o corpo devolvido é idêntico ao da cassette.
**Commit:** `test(T-26): validar cliente TCGCSV com VCR [RF-01, RF-02]`

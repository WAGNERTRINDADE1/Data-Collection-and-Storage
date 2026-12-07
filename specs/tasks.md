# Tarefas — POR (groupId 24587)

Cada tarefa corresponde a um commit no formato `tipo(T-xx): descrição [RF-yy]`.

## Coleta e raw

### T-01 — Coletar produtos e preços POR no TCGCSV

Implementar cliente TCGCSV que consulta grupos, produtos e preços POR, com identificação própria, pausa entre requisições e associação de preços a produtos e acabamentos.<br>
**Atende:** RF-01, RF-02.<br>
**Arquivos:** `src/tcg_pipeline/clients/tcgcsv.py`, `tests/unit/test_tcgcsv.py`.<br>
**Pronto quando:** `pytest tests/unit/test_tcgcsv.py` passa, verificando resposta de grupos, `productId`, `User-Agent`, pausa e limite da spec.

### T-02 — Consultar PTAX e janela CDI

Implementar cliente Banco Central que preserve todos os boletins PTAX e consulte CDI em janela de dias.<br>
**Atende:** RF-01, RF-08.<br>
**Arquivos:** `src/tcg_pipeline/clients/bcb.py`, `tests/unit/test_bcb.py`.<br>
**Pronto quando:** `pytest tests/unit/test_bcb.py` passa e valida a preservação dos boletins PTAX e a janela de CDI.

### T-03 — Gravar raw sem sobrescrita

Implementar escrita das respostas originais nas chaves por fonte, `group_id` e data, sem substituir objetos existentes.<br>
**Atende:** RF-03, RF-04, RNF-03.<br>
**Arquivos:** `src/tcg_pipeline/raw.py`, `tests/unit/test_raw.py`.<br>
**Pronto quando:** `pytest tests/unit/test_raw.py` passa; a repetição preserva hash/ETag, mantém um objeto por chave e restringe escrita a `group_id=24587`, sem impedir leituras dos demais.

### T-04 — Orquestrar coleta e repetição segura

Implementar o fluxo dos clientes ao raw, incluindo repetição com espera crescente e retomada sem sobrescrever chaves já gravadas.<br>
**Atende:** RF-01, RF-03, RF-04, RF-05, RF-12.<br>
**Arquivos:** `src/tcg_pipeline/cli.py`, `tests/unit/test_collection.py`.<br>
**Pronto quando:** `pytest tests/unit/test_collection.py` passa com falha simulada, espera crescente, CDI em janela e preservação de lacunas.

### T-05 — Agendar job e configurar secrets

Configurar o workflow diário no GitHub Actions para 21:00 UTC e mapear GitHub Actions Secrets a variáveis de ambiente em execução.<br>
**Atende:** RF-12, RNF-02, RNF-03.<br>
**Arquivos:** `.github/workflows/coleta.yml`, `tests/integration/test_workflow.py`; GitHub Actions Secrets nas configurações do repositório, sem arquivo com valores secretos.<br>
**Pronto quando:** `pytest tests/integration/test_workflow.py` valida cron, referências a secrets e ausência de credenciais versionadas.

## Silver

### T-06 — Registrar origem dos metadados da coleção

Decidir se `colecao` será preenchida a partir de `groups.json` no raw ou de metadados de configuração e registrar alternativas e justificativa em ADR.<br>
**Atende:** RF-06, RF-10, RNF-01.<br>
**Arquivos:** `specs/adr/001-origem-da-colecao.md`.<br>
**Pronto quando:** `grep -E 'Decisão:|Alternativas:|RF-06|RF-10' specs/adr/001-origem-da-colecao.md` encontra a decisão, opções e requisitos relacionados.

### T-07 — Validar modelos da silver

Definir modelos Pydantic para coleção, produto, preço, câmbio e CDI conforme nomes, grãos e tipos contratados.<br>
**Atende:** RF-06, RF-07, RF-08, RNF-01.<br>
**Arquivos:** `src/tcg_pipeline/models.py`, `tests/unit/test_models.py`.<br>
**Pronto quando:** `pytest tests/unit/test_models.py` passa para os registros válidos e rejeita campos ou tipos incompatíveis.

### T-08 — Isolar registros inválidos em quarentena

Enviar registros rejeitados pelo Pydantic a `quarentena/` com motivo e registrar contagens no log.<br>
**Atende:** RF-09.<br>
**Arquivos:** `src/tcg_pipeline/quarantine.py`, `tests/unit/test_quarantine.py`.<br>
**Pronto quando:** `pytest tests/unit/test_quarantine.py` passa e verifica registro, motivo e contagem.

### T-09 — Gerar tabelas silver em Parquet

Transformar raw validado nas cinco tabelas silver, preservar nulos e lacunas e gravar nos caminhos definidos em RF-11.<br>
**Atende:** RF-05 a RF-08, RF-11, RNF-01, RNF-03.<br>
**Arquivos:** `src/tcg_pipeline/silver.py`, `tests/unit/test_silver.py`.<br>
**Pronto quando:** `pytest tests/unit/test_silver.py` passa e confirma esquema, tipos, caminhos, nulos e ausência de preços inventados.

## Reconstrução e testes integrados

### T-10 — Reconstruir silver a partir do raw

Disponibilizar um único comando que reconstrua a silver usando somente dados do raw e permita incluir a gold posteriormente.<br>
**Atende:** RF-10.<br>
**Arquivos:** `src/tcg_pipeline/cli.py`, `tests/integration/test_rebuild.py`.<br>
**Pronto quando:** `pytest tests/integration/test_rebuild.py` executa o comando com raw de teste e valida as saídas silver.

### T-11 — Verificar o fluxo integrado

Testar o percurso de coleta simulada, proteção do raw, validação, quarentena e reconstrução silver.<br>
**Atende:** RF-01 a RF-12, RNF-01 a RNF-03.<br>
**Arquivos:** `tests/integration/test_pipeline.py`.<br>
**Pronto quando:** `pytest tests/integration/test_pipeline.py` passa sem rede ou credenciais reais.

### T-12 — Corrigir cotacao.json PTAX vazia

Implementar a exceção de correção definida em RF-13: substituir a resposta PTAX vazia na mesma chave quando a nova resposta da mesma data contém boletins, sem permitir sobrescrita de outras chaves raw.<br>
**Atende:** RF-03, RF-04, RF-13.<br>
**Arquivos:** `src/tcg_pipeline/raw.py`, `tests/unit/test_raw.py`.<br>
**Pronto quando:** `pytest tests/unit/test_raw.py` passa e verifica a condição de correção, o registro dos hashes antigo e novo e a imutabilidade das demais chaves.

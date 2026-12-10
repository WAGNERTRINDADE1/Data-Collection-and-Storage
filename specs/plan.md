# Plano técnico — POR (groupId 24587)

## Tecnologias e bibliotecas

- **Python no `.venv` existente.** Executa coleta, validação e transformação sem criar outro ambiente. (RF-01–RF-13)
- **requests.** Acessa TCGCSV e APIs do Banco Central, com cabeçalhos, pausa, timeout e resposta HTTP verificáveis. (RF-01, RF-02, RF-12)
- **boto3.** Acessa o armazenamento compatível com S3 para leitura, escrita, correção permitida da PTAX e verificação de chaves. (RF-03, RF-04, RF-11, RF-13, RNF-03)
- **Pydantic.** Valida os modelos da silver e direciona registros inválidos à quarentena com motivo. (RF-06–RF-09, RNF-01)
- **PyArrow.** Escreve tabelas tipadas em Parquet nos caminhos contratados. (RF-06–RF-08, RF-11, RNF-01)
- **python-dotenv.** Carrega `.env` apenas no ambiente local; em automação, credenciais entram por variáveis de ambiente protegidas. (RNF-02)
- **pytest.** Exercita clientes, contrato, quarentena, idempotência/correção restrita do raw e transformação silver. (RF-01–RF-13, RNF-01–RNF-03)

## Estrutura proposta

```text
.github/workflows/coleta.yml
src/tcg_pipeline/
├── config.py
├── clients/{tcgcsv,bcb}.py
├── raw.py
├── models.py
├── quarantine.py
├── silver.py
└── cli.py
tests/
├── unit/
└── integration/
.env.example
```

Separar acesso às fontes, persistência raw, validação e transformação permite testar cada etapa sem acessar o lake. Manter segredos locais em `.env` ignorado pelo Git; versionar apenas `.env.example` sem valores.

## Fluxo diário

1. Iniciar uma vez ao dia às **21:00 UTC**, depois da atualização do TCGCSV, usando `groupId=24587`.
2. Consultar grupos/coleções, produtos e preços POR no TCGCSV, aplicar `User-Agent` próprio, esperar ao menos 100 ms entre requisições e respeitar o limite diário da spec.
3. Consultar a PTAX do dia, preservando todos os boletins no raw; consultar CDI numa janela de dias, pois a taxa diária só é publicada na manhã seguinte.
4. Gravar as respostas originais, sem reserialização, nas chaves `raw/tcgplayer/group_id=24587/data=AAAA-MM-DD/groups.json`, `raw/tcgplayer/group_id=24587/data=AAAA-MM-DD/products.json`, `raw/tcgplayer/group_id=24587/data=AAAA-MM-DD/prices.json`, `raw/bcb_ptax/group_id=24587/data=AAAA-MM-DD/cotacao.json` e `raw/bcb_cdi/group_id=24587/data=AAAA-MM-DD/cdi.json`.
5. Antes de gravar, verificar cada chave. Se já existir, não sobrescrever nem apagar: comparar hash/ETag, manter o objeto existente e continuar apenas com chaves ausentes. A única exceção é a correção definida em RF-13 para `raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json`: quando o objeto existente tem `"value": []` e a nova resposta da mesma data contém boletins, gravar a correção na mesma chave e registrar no log os hashes antigo e novo. Nenhuma outra chave pode ser substituída. Serializar execuções do mesmo grupo no workflow para evitar concorrência.
6. Processar o raw: validar com Pydantic; enviar inválidos à quarentena com motivo e registrar contagens no log. Transformar os válidos respeitando lacunas, nulos, tipos e nomes do contrato.
7. Gravar Parquet nas cinco rotas definidas em RF-11. Disponibilizar um único comando para reconstruir silver a partir do raw e, posteriormente, gold.

Falhas de rede ou fonte devem acionar repetição com espera crescente. A spec não determina quantidade máxima de tentativas nem intervalos; registrar essa política em ADR antes de fixar parâmetros.

## Execução agendada e credenciais

O workflow do GitHub Actions usa `schedule` com cron `0 21 * * *` (UTC) e executa o comando de coleta do pacote. Configurar credenciais como GitHub Actions Secrets e mapeá-las para variáveis de ambiente apenas durante o job. No uso local, carregar `.env`; nunca incluí-lo em commits, logs ou artefatos. Limitar a gravação ao prefixo `group_id=24587`; leituras das demais coleções permanecem permitidas. (RF-12, RNF-02, RNF-03)

## Decisões de arquitetura e ADRs

- **Origem de `colecao`: persistir `groups.json` no raw ou manter metadados da coleção em configuração?** A decisão define como reconstruir essa tabela somente a partir do raw e deve manter o contrato. Alternativas: guardar a resposta de grupos ou registrar os metadados necessários em configuração versionada. (RF-06, RF-10, RNF-01)
- **Política de retry e reexecução parcial do raw.** Definir condição de parada e como retomar chaves já gravadas sem sobrescrita; não fixar parâmetros numéricos antes da decisão. Alternativa descartada: repetir a execução substituindo objetos existentes. (RF-03, RF-04, RF-12)
- **Correção de PTAX vazia:** a exceção única à imutabilidade geral do raw está registrada no ADR-003 e limitada às condições de RF-13. (RF-04, RF-13)

## Ordem de entrega

1. **Coletor e raw:** clientes das fontes, identificação e limites de requisição, gravação imutável, reexecução segura e testes de contrato/hash.
2. **Silver:** modelos Pydantic, quarentena, transformação somente a partir do raw, Parquet nos caminhos definidos e testes de schema/nulos/lacunas.
3. **Automação:** workflow diário, Secrets e teste integrado do fluxo agendado e da reconstrução. A gold permanece limitada à capacidade de reconstrução prevista; seu modelo está fora do escopo desta spec.
4. **Correção de PTAX:** implementar e testar a substituição somente da chave PTAX prevista em RF-13, preservando a imutabilidade de todas as demais chaves raw.

## Arquitetura (C4)

Os diagramas usam apenas componentes que existem em `src/tcg_pipeline/`, `dashboard/` e `.github/workflows/`. As setas indicam o sentido do fluxo de dados ou da chamada. Credenciais e endereços de servidor não aparecem; vêm de variáveis de ambiente (RNF-02).

### Nível 1 — Contexto

```mermaid
C4Context
    title Contexto do pipeline POR (groupId 24587)

    Person(colecionador, "Colecionador", "Persona do projeto: acompanha o valor das cartas em reais")
    System(pipeline, "Pipeline POR", "Coleta, grava raw, transforma silver, constrói gold e exibe o dashboard")

    System_Ext(tcgcsv, "TCGCSV", "Produtos e preços das cartas")
    System_Ext(ptax, "API PTAX do Banco Central", "Cotações do dólar e boletins")
    System_Ext(sgs, "SGS do Banco Central", "Série 12, CDI diário")
    System_Ext(rustfs, "RustFS da turma (S3)", "Data lake: raw, silver, gold e quarentena")
    System_Ext(gha, "GitHub Actions", "Agenda a coleta diária")
    System_Ext(silvers, "Silvers dos colegas", "Não consumidas nesta entrega")

    Rel(colecionador, pipeline, "consulta rankings e gráficos")
    Rel(gha, pipeline, "dispara a coleta às 21:00 UTC")
    Rel(pipeline, tcgcsv, "lê produtos e preços")
    Rel(pipeline, ptax, "lê cotação PTAX")
    Rel(pipeline, sgs, "lê CDI")
    Rel(pipeline, rustfs, "grava raw, silver, gold e quarentena, lê raw e silver da coleção 24587")
    Rel(pipeline, silvers, "não lê nesta entrega")
```

### Nível 2 — Contêineres

```mermaid
C4Container
    title Contêineres do pipeline POR

    Person(colecionador, "Colecionador", "Persona do projeto")

    System_Ext(tcgcsv, "TCGCSV", "Produtos e preços")
    System_Ext(ptax, "API PTAX do Banco Central", "Cotações do dólar")
    System_Ext(sgs, "SGS do Banco Central", "CDI diário")
    System_Ext(gha, "GitHub Actions", "Executa o workflow coleta.yml")

    System_Boundary(pipeline, "Pipeline POR") {
        Container(cli, "Coletor diário (CLI)", "Python, cli.py e clients/", "Comandos collect, rebuild e fix-ptax")
        Container(raw, "Gravador do raw", "Python, raw.py", "Grava respostas originais, recusa sobrescrita")
        Container(silver, "Transformação silver", "Python, Pydantic, silver.py, models.py, quarantine.py", "Valida, envia inválidos à quarentena e grava Parquet")
        Container(gold, "Construção da gold", "Python, DuckDB, gold.py e queries/", "Monta o esquema estrela e as consultas")
        ContainerDb(duckdb, "gold.duckdb", "Arquivo local DuckDB", "Tabelas gold para o dashboard")
        Container(dash, "Dashboard", "Streamlit, dashboard/app.py e dashboard_data.py", "Rankings e gráficos em reais ou dólar")
    }

    System_Boundary(lake, "RustFS da turma (S3)") {
        ContainerDb(bucket, "Bucket do data lake", "Objetos S3", "Prefixos raw/, silver/, gold/ e quarentena/")
    }

    Rel(gha, cli, "executa collect às 21:00 UTC")
    Rel(cli, tcgcsv, "lê produtos e preços")
    Rel(cli, ptax, "lê cotação PTAX")
    Rel(cli, sgs, "lê CDI")
    Rel(cli, raw, "entrega respostas originais")
    Rel(raw, bucket, "grava raw/")
    Rel(cli, silver, "rebuild: aciona silver")
    Rel(silver, bucket, "lê raw/, grava silver/ e quarentena/")
    Rel(cli, gold, "rebuild: aciona gold")
    Rel(gold, bucket, "lê silver/, grava gold/")
    Rel(gold, duckdb, "grava tabelas gold")
    Rel(dash, duckdb, "lê gold")
    Rel(colecionador, dash, "consulta")
```

O comando `fix-ptax` regrava somente `raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json`, nas condições de RF-13; nenhuma outra chave do raw é substituída.

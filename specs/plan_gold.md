# Plano técnico — Gold e dashboard POR

**Escopo:** implementar RF-14 a RF-21 e RNF-04/RNF-05 para POR
(`group_id=24587`), com entrega até 12/12. As hipóteses em `spec_gold.md`
devem ser revisadas antes de se tornarem regras de implementação.

## Decisões técnicas e dependências

- **DuckDB.** Motivo: executar as consultas analíticas e derivar o arquivo
  local das tabelas Parquet gold. Alternativa descartada: manter o banco local
  como fonte primária, divergindo dos Parquets do lake. (RF-14, RF-21)
- **Streamlit.** Motivo: compor o dashboard em Python com controles de moeda,
  tabelas e visualizações. Alternativa descartada: criar uma aplicação web
  separada. (RF-20)
- **Plotly.** Motivo: fornecer linhas para a pergunta 2 e barras empilhadas a
  100% para a pergunta 4. Alternativa descartada: restringir as visualizações
  aos gráficos básicos do Streamlit. (RF-18, RF-19, RF-20)
- **PyArrow e boto3 existentes.** Motivo: reutilizar o contrato Parquet e o
  acesso S3 já usados pela silver; não adicionar cliente de armazenamento.
  (RF-14, RF-21)
- **`requirements.txt`.** Tarefa de implementação: declarar `duckdb`,
  `streamlit` e `plotly`; as versões serão definidas nessa tarefa.

## Estrutura proposta

```text
src/tcg_pipeline/
├── gold.py
└── queries/
    ├── pergunta_1.sql
    ├── pergunta_2.sql
    └── pergunta_4.sql
dashboard/
└── app.py
tests/gold/
├── test_gold.py
├── test_queries.py
└── test_dashboard.py
```

`gold.py` recebe o cliente S3 e o bucket, lê a silver e constrói as seis
tabelas gold. As consultas SQL ficam separadas por pergunta para permitir
testes independentes. `dashboard/app.py` carrega essas consultas e apresenta
os resultados.

## Fluxo de reconstrução

1. `python -m tcg_pipeline.cli rebuild --responsavel "<valor>"` carrega a
   configuração e chama `build_silver`.
2. O fluxo chama `build_gold`, que lê os Parquets silver pelo cliente S3
   existente, usando arquivos temporários locais para processamento DuckDB.
3. Gravar cada uma das seis tabelas em
   `gold/group_id=24587/<tabela>.parquet` no lake.
4. Derivar `gold.duckdb` local dos mesmos Parquets gold; o banco local não é
   fonte independente. Remover os arquivos temporários ao fim.
5. Reportar as chaves silver e gold gravadas. Testes usam cliente S3 simulado
   e verificam schemas, conteúdo Parquet, reconstrução DuckDB e consultas,
   sem rede.

## Dashboard e credenciais

O dashboard lê `gold.duckdb` local em modo somente leitura e não acessa S3.
Valores monetários iniciam em BRL; o controle permite consultar USD, sem
alterar índices e percentuais. A pergunta 1 mostra rankings, imagens e links;
as perguntas 2 e 4 usam, respectivamente, linha e barra empilhada.

No uso local, apenas o comando de reconstrução carrega credenciais de `.env`,
que permanece ignorado pelo Git. Em automação, mapear Secrets para variáveis
de ambiente durante o job. Não passar credenciais ao dashboard, não gravá-las
nos arquivos gold e não imprimi-las em logs. (RNF-04, `AGENTS.md`)

## ADRs e ordem de entrega

- Registrar a decisão de usar `cotacao_venda` na conversão USD→BRL, mantendo
  a PTAX de fechamento ASOF e `data_ptax`. (RF-15)
- Revisar e aceitar a regra candidata do ADR-006 antes das perguntas 2 e 4.
  Confirmar também as hipóteses de corte de raridades, categoria de selados,
  série da coleção e tratamento de preço nulo. (RF-18, RF-19)
- Entregar nesta ordem: gold, schemas e conversão; consulta e validação da
  pergunta 1; pergunta 2; pergunta 4; dashboard e testes de apresentação.
  Manter perguntas 3 e 5 e carteira fora desta entrega. (RF-14–RF-20, RNF-05)

# ADR-008 — Esquema estrela na camada gold

- **Status:** Aceito 
- **Requisitos atendidos:** RF-14, RF-15
- **Objetivos atendidos:** OBJ-01, OBJ-02, OBJ-04

Convenção: o que consta em `docs/enunciado.md` é tratado como requisito e
cita a seção de origem. Só o que o enunciado não define está marcado como
**hipótese**: `categoria_selado`, `serie` e os nomes e tipos exatos das colunas.

## Contexto

O enunciado define o modelo da gold, o motor de consulta, o formato de
armazenamento, a regra de conversão para reais e as cinco perguntas:

- A gold é um esquema estrela lido pelo DuckDB, com Parquet no MinIO e acesso
  pela extensão `httpfs` (seção "Lakehouse e modelagem dimensional").
- A conversão para reais usa a última cotação PTAX de fechamento conhecida,
  escrita com `ASOF JOIN` (seção "Conversão para reais").
- A decomposição da variação em efeito da carta, do câmbio e cruzado exige
  guardar a cotação aplicada (subseção "Quanto veio da carta e quanto veio do
  dólar").
- As perguntas e seus recortes estão nas seções "As cinco perguntas iniciais"
  e "Cinco perguntas e recortes".

Os objetivos dependem de consultas sobre o histórico diário:

- OBJ-01 (valorização e desvalorização das cartas): variação entre o primeiro
  e o último dia, por carta e acabamento, com decomposição entre preço e câmbio.
- OBJ-02 (selados contra cartas avulsas): índice base 100 por tipo de produto.
- OBJ-04 (concentração do valor por raridade): participação por raridade no
  último dia.

## Decisão:

Modelar a gold como esquema estrela, com duas tabelas fato e quatro dimensões
(enunciado, seção "Lakehouse e modelagem dimensional"):

- `fato_preco_diario`: produto × acabamento × dia.
- `fato_cambio_diario`: dia de calendário.
- `dim_produto`, `dim_colecao`, `dim_data` e `dim_acabamento`.

As tabelas são gravadas em Parquet no lake e o DuckDB as consulta. O enunciado
(seção "Lakehouse e modelagem dimensional") prevê a leitura direta do Parquet
pela extensão `httpfs`; a implementação difere disso, como registra a seção
"Desvio em relação ao enunciado". A conversão para reais
segue RF-15, o ADR-007 e a regra da última cotação conhecida (enunciado, seção
"Conversão para reais"): `market_price_brl` fica no fato junto com a cotação
aplicada e `data_ptax`.

Hipóteses desta decisão, porque o enunciado não as define:

- a coluna `categoria_selado` de `dim_produto`;
- a coluna `serie` de `dim_colecao`;
- os nomes e tipos exatos das colunas, que seguem as propostas de RF-14.

## Alternativas:

- **Tabela larga única.** Rejeitada porque repetiria em cada linha os atributos
  de produto, coleção e câmbio, e misturaria dois grãos diferentes (produto ×
  acabamento × dia e dia de calendário).
- **Modelo normalizado sem dimensões.** Rejeitada porque cada consulta teria de
  reconstruir os atributos por junções entre tabelas da silver, sem um desenho
  estável para o dashboard.
- **Uma tabela pronta por pergunta.** Rejeitada porque duplicaria a lógica de
  conversão e de filtros entre tabelas, e uma nova pergunta exigiria uma nova
  tabela.

## Consequências

- A conversão para reais usa `ASOF JOIN` entre o preço diário e a PTAX de
  fechamento, conforme o ADR-007 e o enunciado (seção "Conversão para reais").
  Sábado, domingo e feriado usam a cotação do dia útil anterior mais próximo.
- Os dias desde o lançamento são calculados na consulta, a partir de
  `data_lancamento` em `dim_colecao`, e não armazenados (enunciado, seção
  "Lakehouse e modelagem dimensional").
- As perguntas 3 e 5 usam os dados da turma (enunciado, seção "As cinco
  perguntas iniciais") e dependem da silver de todas as coleções. A carteira
  usa a silver da própria coleção e publica o resultado em
  `gold_turma/carteira`; quem lê o resultado de todos os alunos é o placar da
  turma (enunciado, seção "Desafio: a carteira do colecionador"). Tudo isso
  está fora desta entrega.
- `categoria_selado`, `serie` e os nomes e tipos exatos das colunas são
  hipóteses e podem mudar após a revisão.
- O dashboard depende de rodar o rebuild antes (ver "Desvio em relação ao
  enunciado").

## Desvio em relação ao enunciado

O enunciado (seção "Lakehouse e modelagem dimensional") cita Parquet no lake
lido pelo DuckDB com a extensão `httpfs`. A implementação lê a silver com
boto3 e PyArrow, grava as seis tabelas em Parquet em `gold/group_id=24587/` e
deriva um `gold.duckdb` local, que o dashboard lê em modo somente leitura.

- **Motivo:** o dashboard não recebe credenciais do lake (`specs/plan_gold.md`)
  e a reconstrução é um comando só.
- **Custo:** o dashboard depende de rodar o rebuild antes; sem ele, não há
  `gold.duckdb` para ler.

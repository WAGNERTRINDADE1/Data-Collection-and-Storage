# Especificação — Gold e dashboard POR

**Escopo:** gold DuckDB e dashboard POR (`group_id=24587`), perguntas 1, 2 e
4. Perguntas 3 e 5 e carteira ficam fora.

**Propostas para revisão:** nomes/colunas, uso de `cotacao_venda` para
conversão, regra de acabamento candidata ao ADR-006 e corte de raridades.
`D0` é a primeira data com `market_price` não nulo em `preco_diario`; filtros
de preço mínimo em USD usam D0.

## Requisitos funcionais

### RF-14 — Manter o esquema estrela gold

**Descrição:** Ler silver POR e manter as tabelas e grãos abaixo. Colunas e
tipos são propostas; IDs naturais são chaves de junção.

| Tabela | Grão e colunas propostas |
|---|---|
| `fato_preco_diario` | produto × acabamento × dia: `data DATE`, `product_id BIGINT`, `group_id BIGINT`, `acabamento VARCHAR`, `market_price_usd DOUBLE`, `low_price_usd DOUBLE`, `mid_price_usd DOUBLE`, `high_price_usd DOUBLE`, `market_price_brl DOUBLE`, `cotacao_aplicada DOUBLE`, `data_ptax DATE`, `chave_raw VARCHAR` |
| `fato_cambio_diario` | dia de calendário: `data DATE`, `cotacao_compra DOUBLE`, `cotacao_venda DOUBLE`, `data_ptax DATE`, `data_hora_cotacao TIMESTAMP`, `taxa_cdi DOUBLE`, `chave_ptax_raw VARCHAR`, `chave_cdi_raw VARCHAR` |
| `dim_produto` | `(group_id, product_id)`: `group_id BIGINT`, `product_id BIGINT`, `nome VARCHAR`, `tipo_produto VARCHAR`, `raridade VARCHAR`, `numero VARCHAR`, `image_url VARCHAR`, `url VARCHAR`, `categoria_selado VARCHAR` (hipótese derivada do nome; nulo para cartas/sem classificação) |
| `dim_colecao` | `group_id`: `group_id BIGINT`, `nome VARCHAR`, `sigla VARCHAR`, `data_lancamento DATE`, `responsavel VARCHAR`, `serie VARCHAR` (hipótese derivada de sigla/nome: `Scarlet & Violet` ou `Mega Evolution`) |
| `dim_data` | `data`: `data DATE`, `dia_semana SMALLINT`, `semana SMALLINT`, `mes SMALLINT` (derivados de `data`; proposta ISO-8601) |
| `dim_acabamento` | `acabamento`: `acabamento VARCHAR` |

`fato_preco_diario` referencia produto, coleção, dia e acabamento;
`fato_cambio_diario` referencia dia. `data_ptax` identifica o boletim de
origem. Em `fato_cambio_diario`, as duas cotações são as últimas PTAX de
fechamento disponíveis para cada dia de calendário; `taxa_cdi` é zero sem
taxa publicada. Dias desde o lançamento são calculados na consulta. Cada
tabela gold também é gravada como Parquet em
`gold/group_id=24587/<tabela>.parquet`; o arquivo DuckDB local é derivado
desses Parquets.

**Lacunas de fonte:** `market_price_usd`, `low_price_usd`, `mid_price_usd` e
`high_price_usd` derivam dos campos homônimos da silver sem sufixo `_usd`;
`moeda` identifica USD. No raw de 2026-12-07, 24 produtos não têm `Rarity` e
32 não têm `Number`: manter `raridade`/`numero` nulos, sem inferência.
`responsavel` não vem do TCGCSV; usar somente o valor presente em
`colecao.responsavel` na silver e declarar lacuna se ausente. `serie` e
`categoria_selado` são hipóteses, não atributos fornecidos pela fonte.
`dim_acabamento` contém somente `acabamento`; classificações não fornecidas
pela fonte ficam como lacunas.

**Origem:** `docs/enunciado.md`; OBJ-01, OBJ-02 e OBJ-04.  
**Dado** silver POR, **Quando** `python -m pytest -q tests/gold/test_gold.py -k esquema` é executado, **Então** tabelas, colunas, tipos, grãos e caminhos Parquet propostos são validados, sem chaves duplicadas.

### RF-15 — Converter preços para reais com PTAX de fechamento

**Descrição:** Usar a última PTAX `Fechamento` com data menor ou igual ao
preço (ASOF JOIN). Proposta: `cotacao_venda`;
`market_price_brl = market_price_usd * cotacao_aplicada`. Sem PTAX anterior,
manter o valor convertido nulo. Se `market_price_usd` for nulo,
`market_price_brl` também é nulo, nunca zero.

**Origem:** `docs/enunciado.md`; OBJ-01, OBJ-02 e OBJ-04.  
**Dado** preços e PTAX silver, **Quando** `python -m pytest -q tests/gold/test_gold.py -k conversao` é executado, **Então** dia útil e sábado usam o fechamento mais recente, registram sua data e preservam nulos.

### RF-16 — Decompor a variação em reais

**Descrição:** Para preços USD inicial/final `P0/P1` e cotações `C0/C1`,
calcular em BRL: carta `(P1-P0)*C0`, câmbio `P0*(C1-C0)` e cruzado
`(P1-P0)*(C1-C0)`. Expressar também as parcelas como percentuais do valor
inicial em BRL: carta `P1/P0 - 1`, câmbio `C1/C0 - 1` e cruzado como o
produto dos dois percentuais. As somas reconciliam a variação total.

**Origem:** OBJ-01; `docs/enunciado.md`.  
**Dado** preço inicial/final de US$ 100/US$ 110 e PTAX inicial/final de 5,00/5,25, **Quando** `python -m pytest -q tests/gold/test_gold.py -k decomposicao` roda, **Então** as parcelas percentuais são 10% (carta), 5% (câmbio) e 0,5% (cruzado), totalizando 15,5%.

### RF-17 — Produzir os rankings da pergunta 1

**Descrição:** Exibir dez maiores altas e baixas somente com
`tipo_produto = 'carta'`, por carta/acabamento, pela variação percentual BRL
entre D0 e o último dia com preço. Exigir preço superior a US$ 1 em D0,
excluir `Code Card` e mostrar imagem, valores, decomposição e consulta USD.

**Origem:** OBJ-01; `docs/enunciado.md`.  
**Dado** o período coletado, **Quando** `python -m pytest -q tests/gold/test_gold.py -k pergunta_1` roda, **Então** os rankings respeitam recorte, limite e campos requeridos.

### RF-18 — Produzir a comparação da pergunta 2

**Descrição:** Mostrar índices base 100 desde D0: média BRL dos produtos
`selado` e soma BRL das cartas `Double Rare` ou superior. Cartas são contadas
uma vez, não uma vez por acabamento; valores nulos não entram na média nem na
soma.

**Hipótese de raridades:** no raw de 2026-12-07 (156 produtos), as contagens
são: `Code Card` 8, `Common` 44, `Double Rare` 9, `Illustration Rare` 11,
`Mega Hyper Rare` 1, `Rare` 11, `Special Illustration Rare` 6, `Ultra Rare`
18, `Uncommon` 24 e sem `Rarity` 24. Proposta para “Double Rare em diante”:
incluir `Double Rare`, `Ultra Rare`, `Illustration Rare`,
`Special Illustration Rare` e `Mega Hyper Rare` (45 produtos); excluir
`Rare`, raridades inferiores, `Code Card` e valores ausentes.

**Regra candidata ao ADR-006:** usando somente D0, selecionar para cada
`product_id` o acabamento com maior `market_price` USD não nulo; em empate,
usar o menor `acabamento` em ordem lexicográfica. Fixar essa escolha para
todo o período, sem trocar de acabamento quando faltar preço. Produto sem
preço não nulo em D0 não recebe acabamento selecionado e fica fora dos
cálculos das perguntas 2 e 4; não usar dados futuros para escolher.

**Hipótese para preço nulo após D0:** manter fixa a coorte de produtos e o
acabamento escolhido em D0. Em cada data posterior, calcular a média dos
selados ou a soma das cartas somente se todos os produtos da respectiva coorte
tiverem preço não nulo; caso contrário, deixar o resultado agregado nulo
naquela data. Não excluir itens individualmente, substituir nulo por zero,
carregar preço anterior, interpolar ou gravar valores inventados na silver.

**Origem:** OBJ-02; `docs/enunciado.md`.  
**Dado** um produto da coorte sem preço em dia posterior a D0, **Quando** `python -m pytest -q tests/gold/test_gold.py -k pergunta_2` roda, **Então** a série correspondente fica nula nesse dia, sem mudar a coorte nem criar valor na silver.

### RF-19 — Mostrar concentração por raridade na pergunta 4

**Descrição:** **Hipótese:** no último dia, incluir somente
`tipo_produto = 'carta'` na participação por raridade e na contagem para
atingir 80%, pois selados não têm raridade. Excluir `Code Card`; usar o
acabamento fixado pela regra candidata ao ADR-006 e contar cada `product_id`
uma vez. Se algum preço da coorte estiver nulo, deixar o agregado nulo, sem
alterar a composição.

**Origem:** OBJ-04; `docs/enunciado.md`.  
**Dado** preços do último dia, **Quando** `python -m pytest -q tests/gold/test_gold.py -k pergunta_4` roda, **Então** exclui selados e Code Cards, totaliza 100% quando a coorte tem preço completo e informa a contagem para 80%.

### RF-20 — Exibir as três perguntas no dashboard

**Descrição:** Exibir perguntas 1, 2 e 4 em BRL por padrão, com controle para
consultar preços em USD. Manter imagens e links no ranking da pergunta 1;
índices e percentuais não mudam com a moeda, e a decomposição permanece em BRL.

**Origem:** OBJ-01, OBJ-02 e OBJ-04; `docs/enunciado.md`.  
**Dado** as tabelas gold, **Quando** `python -m pytest -q tests/gold/test_dashboard.py` roda, **Então** valida recortes, moedas, imagens e links.

### RF-21 — Reconstruir gold com um comando

**Descrição:** Reconstruir silver e gold do raw imutável com um comando,
recebendo `--responsavel`, sem depender de tabelas gold anteriores. Comando:
`python -m tcg_pipeline.cli rebuild --responsavel "<valor>"`. Cada tabela gold
é salva em Parquet no lake; o arquivo DuckDB local é derivado desses arquivos.

**Origem:** `docs/enunciado.md` (RF-10).  
**Dado** raw e configuração disponíveis, **Quando** `python -m tcg_pipeline.cli rebuild --responsavel "<valor>"` roda, **Então** reconstrói silver e gold. A verificação usa Python com DuckDB, sem CLI:
`python -c "import duckdb; c=duckdb.connect('gold.duckdb', read_only=True); print(sorted(r[0] for r in c.execute('SHOW TABLES').fetchall()))"`.
O resultado lista `dim_acabamento`, `dim_colecao`, `dim_data`, `dim_produto`,
`fato_cambio_diario` e `fato_preco_diario`.

## Requisitos não funcionais

### RNF-04 — Preservar unidades e rastreabilidade

**Descrição:** Distinguir USD/BRL, guardar cotação e data PTAX e chaves raw.
Nos dados particionados, `data` é a data da partição raw (`data=...`), isto é,
a data de coleta, não o horário de execução. Coletas antes das 20:00 UTC podem
capturar preços do dia anterior; não deslocar nem rebatizar a partição. Para
CDI, preservar a data de referência publicada pela fonte. `taxa_cdi` mantém
o percentual publicado e usa zero sem taxa, conforme resumo.

**Origem:** `docs/enunciado.md`; OBJ-01, OBJ-02 e OBJ-04.  
**Dado** gold reconstruído, **Quando** `python -m pytest -q tests/gold/test_gold.py -k rastreabilidade` roda, **Então** valida unidades, origem e CDI zero sem taxa.

### RNF-05 — Escopo desta entrega

**Descrição:** Esta entrega cobre as perguntas 1, 2 e 4. Perguntas 3 e 5 e
carteira ficam fora do escopo atual, sem impedir sua implementação em outra
entrega.

**Origem:** `docs/enunciado.md`.  
**Dado** esta entrega, **Quando** `python -m pytest -q tests/gold/test_dashboard.py -k escopo` roda, **Então** verifica perguntas 1, 2 e 4, sem requisito que proíba perguntas 3 e 5 ou carteira em entregas futuras.

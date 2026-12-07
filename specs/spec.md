# Especificação — coleta, raw e silver

**Escopo:** coleção POR, ME03: Perfect Order (`groupId=24587`). Abrange a coleta de preços, PTAX e CDI, a gravação bruta e o contrato da silver. Não especifica gold nem dashboard.

## Requisitos funcionais

### RF-01 — Coletar as fontes diariamente

**Descrição:** A coleta diária obtém os produtos e preços da coleção POR no TCGCSV, a PTAX do USD no Banco Central e a taxa CDI da série 12 do SGS. Os preços devem poder ser associados aos produtos por `productId` e acabamento.
**Origem:** `docs/enunciado.md`; OBJ-01 a OBJ-05.
**Dado** o dia de coleta D, **Quando** a coleta diária terminar, **Então** a inspeção dos objetos brutos de D identifica as respostas de produtos, preços, PTAX e CDI para `groupId=24587`.

### RF-02 — Respeitar as regras de requisição

**Descrição:** As requisições ao TCGCSV identificam o coletor com `User-Agent` próprio, aguardam ao menos 100 ms entre chamadas e não excedem 10.000 requisições por dia.
**Origem:** `docs/enunciado.md`.
**Dado** o registro ou execução de chamadas ao TCGCSV, **Quando** a coleta diária é inspecionada, **Então** cada chamada contém o `User-Agent` configurado, o intervalo entre chamadas é de pelo menos 100 ms e a contagem diária não excede 10.000.

### RF-03 — Gravar respostas originais com chaves por coleção e data

**Descrição:** Gravar sem transformação as respostas originais, particionando as chaves por fonte, `group_id=24587` e data da coleta. Usar os nomes `products.json`, `prices.json`, `cotacao.json` e `cdi.json` conforme a fonte. Para a PTAX, preservar a resposta com os boletins do dia; a seleção do boletim `Fechamento` ocorre na silver.
**Origem:** `docs/enunciado.md`.
**Dado** que as fontes responderam no dia D, **Quando** as chaves de D são listadas e os arquivos são comparados às respostas recebidas, **Então** há um objeto original para cada resposta nas chaves `raw/tcgplayer/group_id=24587/data=D/`, `raw/bcb_ptax/group_id=24587/data=D/` e `raw/bcb_cdi/group_id=24587/data=D/`, sem alteração do conteúdo.

### RF-04 — Impedir sobrescrita e duplicação do raw

**Descrição:** Nenhum objeto em `raw/` pode ser sobrescrito ou apagado. Uma repetição da coleta para uma data cujas chaves já existem não pode substituir os objetos nem duplicar dados da série.
**Origem:** `AGENTS.md`; `docs/enunciado.md`.
**Dado** que os objetos de D já existem, **Quando** a coleta para D é repetida, **Então** a inspeção confirma que os objetos originais permanecem inalterados e que não surgiram cópias ou registros duplicados.

### RF-05 — Preservar lacunas e preços ausentes

**Descrição:** Não criar, interpolar ou carregar preços para dias sem coleta. Preço ausente deve permanecer nulo, nunca ser convertido em zero, e não deve participar de médias ou variações.
**Origem:** `AGENTS.md`; `docs/enunciado.md`; OBJ-01 a OBJ-05.
**Dado** um dia sem coleta ou um produto sem preço na origem, **Quando** a silver é inspecionada, **Então** não existe preço inventado para o dia ausente e o preço não informado permanece nulo, sem valor substituto igual a zero.

### RF-06 — Manter o contrato de coleção e produto

**Descrição:** A silver contém:

- `colecao`: `group_id` INTEGER, `nome` VARCHAR, `sigla` VARCHAR, `data_lancamento` DATE, `responsavel` VARCHAR;
- `produto`: `product_id` INTEGER, `group_id` INTEGER, `nome` VARCHAR, `tipo_produto` VARCHAR (`carta` ou `selado`), `raridade` VARCHAR, `numero` VARCHAR, `image_url` VARCHAR, `url` VARCHAR.

**Origem:** `docs/enunciado.md`; OBJ-01 a OBJ-05.
**Dado** um conjunto de produtos da coleção, **Quando** o esquema da silver é inspecionado, **Então** as entidades e colunas acima existem com os nomes e tipos especificados, e cada produto pertence ao `group_id=24587`.

### RF-07 — Manter o contrato de preços diários

**Descrição:** A silver contém `preco_diario`, no grão produto, acabamento e dia, com: `data` DATE, `product_id` INTEGER, `group_id` INTEGER, `acabamento` VARCHAR, `market_price` DOUBLE, `low_price` DOUBLE, `mid_price` DOUBLE, `high_price` DOUBLE, `moeda` VARCHAR, `fonte` VARCHAR e `chave_raw` VARCHAR.
**Origem:** `docs/enunciado.md`; OBJ-01, OBJ-02 e OBJ-05.
**Dado** um preço recebido para um produto e acabamento, **Quando** o esquema e os registros silver são inspecionados, **Então** os campos obrigatórios têm os nomes e tipos especificados, cada registro identifica data, produto e acabamento, e preços não informados são nulos.

### RF-08 — Manter o contrato de câmbio e CDI

**Descrição:** A silver contém:

- `cambio_diario`: `data` DATE, `cotacao_compra` DOUBLE, `cotacao_venda` DOUBLE, `data_hora_cotacao` TIMESTAMP, `boletim` VARCHAR e `chave_raw` VARCHAR; `boletim` deve identificar `Fechamento`;
- `cdi_diario`: `data` DATE, `taxa_dia` DOUBLE (percentual ao dia, como publicada) e `chave_raw` VARCHAR.

**Origem:** `docs/enunciado.md`; OBJ-01 e OBJ-03.
**Dado** que a PTAX e o CDI foram coletados, **Quando** o esquema e os registros silver são inspecionados, **Então** as colunas têm os nomes e tipos especificados, a PTAX selecionada é `Fechamento` e cada taxa CDI corresponde à data publicada.

## Requisitos não funcionais

### RNF-01 — Preservar compatibilidade do contrato

**Descrição:** Os nomes e tipos das colunas mínimas da silver são estáveis para consumo comum; colunas adicionais não podem alterar nem substituir as colunas contratadas.
**Origem:** `docs/enunciado.md`.
**Dado** um esquema silver produzido, **Quando** ele é comparado ao contrato, **Então** todas as colunas mínimas mantêm exatamente seus nomes e tipos, ainda que existam colunas extras.

### RNF-02 — Não versionar segredos

**Descrição:** Credenciais, chaves e outros segredos não podem ser incluídos em arquivos versionados, documentação, logs, testes ou prompts.
**Origem:** `AGENTS.md`.
**Dado** o conjunto de arquivos preparados para versionamento, **Quando** ele é inspecionado, **Então** não contém valores de credenciais, chaves ou outros segredos.

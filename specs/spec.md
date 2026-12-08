# Especificação — coleta, raw e silver

**Escopo:** coleção POR, ME03: Perfect Order (`groupId=24587`). Abrange coleta, raw, silver e reconstrução das camadas; não especifica o modelo gold nem o dashboard.

## Requisitos funcionais

### RF-01 — Coletar as fontes diariamente

**Descrição:** Coletar diariamente grupos/coleções, produtos e preços POR no TCGCSV, PTAX USD e CDI (SGS série 12). Consultar o CDI em uma janela de dias, pois a taxa diária só sai na manhã seguinte; associar preços por `productId` e acabamento.
**Origem:** `docs/enunciado.md`; OBJ-01 a OBJ-05.
**Dado** a coleta do dia D, **Quando** ela terminar, **Então** o raw contém as respostas de grupos, produtos, preços, PTAX e a janela CDI consultada.

### RF-02 — Respeitar as regras de requisição

**Descrição:** Identificar o coletor com `User-Agent` próprio, esperar ao menos 100 ms entre chamadas e limitar a 10.000 requisições diárias ao TCGCSV.
**Origem:** `docs/enunciado.md`.
**Dado** o log de chamadas, **Quando** um comando o verifica, **Então** cada requisição identifica o coletor, os intervalos atendem ao mínimo e a contagem diária não supera o limite.

### RF-03 — Gravar respostas originais com chaves por coleção e data

**Descrição:** Gravar respostas originais sem transformação, sob chaves de fonte, `group_id=24587` e data, com os nomes `groups.json`, `products.json`, `prices.json`, `cotacao.json` e `cdi.json`. Gravar `groups.json` em `raw/tcgplayer/group_id=24587/data=D/groups.json`. Preservar todos os boletins PTAX; selecionar `Fechamento` na silver.
**Origem:** `docs/enunciado.md`.
**Dado** respostas das fontes no dia D, **Quando** um comando compara seus hashes com os objetos e lista as chaves, **Então** os hashes correspondem e há um objeto por resposta em `raw/tcgplayer/group_id=24587/data=D/groups.json`, `raw/tcgplayer/group_id=24587/data=D/products.json`, `raw/tcgplayer/group_id=24587/data=D/prices.json`, `raw/bcb_ptax/group_id=24587/data=D/cotacao.json` e `raw/bcb_cdi/group_id=24587/data=D/cdi.json`.

### RF-04 — Impedir sobrescrita e duplicação do raw

**Descrição:** Não sobrescrever nem apagar objetos em `raw/`, exceto pela correção estrita de PTAX definida em RF-13; repetir uma coleta não pode substituir outros objetos nem duplicar dados.
**Origem:** `AGENTS.md`; `docs/enunciado.md`.
**Dado** objetos de D já gravados, **Quando** a coleta é repetida e comandos comparam hash/ETag antes e depois e contam objetos por chave, **Então** os hashes/ETags permanecem iguais e há um objeto por chave, exceto na correção autorizada por RF-13.

### RF-05 — Preservar lacunas e preços ausentes

**Descrição:** Manter dias sem coleta como lacunas; não inventar nem interpolar preços. Preço ausente fica nulo, nunca zero, e não entra em médias ou variações.
**Origem:** `AGENTS.md`; `docs/enunciado.md`; OBJ-01 a OBJ-05.
**Dado** um dia sem coleta ou preço ausente na origem, **Quando** comandos consultam a silver, **Então** não há linha de preço inventada e o campo ausente é nulo.

### RF-06 — Manter o contrato de coleção e produto

**Descrição:** A silver contém as entidades e campos mínimos:

- `colecao`: `group_id` INTEGER, `nome` VARCHAR, `sigla` VARCHAR, `data_lancamento` DATE, `responsavel` VARCHAR;
- `produto`: `product_id` INTEGER, `group_id` INTEGER, `nome` VARCHAR, `tipo_produto` VARCHAR (`carta` ou `selado`), `raridade` VARCHAR, `numero` VARCHAR, `image_url` VARCHAR, `url` VARCHAR.

**Origem:** `docs/enunciado.md`; OBJ-01 a OBJ-05.
**Dado** produtos da coleção, **Quando** um comando verifica o esquema e os registros, **Então** os campos e tipos listados existem e os produtos têm `group_id=24587`.

### RF-07 — Manter o contrato de preços diários

**Descrição:** `preco_diario` tem grão produto/acabamento/dia e campos: `data` DATE, `product_id` INTEGER, `group_id` INTEGER, `acabamento` VARCHAR, `market_price`, `low_price`, `mid_price`, `high_price` DOUBLE, `moeda`, `fonte`, `chave_raw` VARCHAR.
**Origem:** `docs/enunciado.md`; OBJ-01, OBJ-02 e OBJ-05.
**Dado** um preço recebido, **Quando** um comando valida o esquema e os dados, **Então** os campos/tipos estão corretos e preço ausente é nulo.

### RF-08 — Manter o contrato de câmbio e CDI

**Descrição:** A silver contém:

- `cambio_diario`: `data` DATE, `cotacao_compra` DOUBLE, `cotacao_venda` DOUBLE, `data_hora_cotacao` TIMESTAMP, `boletim` VARCHAR e `chave_raw` VARCHAR; selecionar o boletim de fechamento (tipoBoletim começa com `"Fechamento"`) e gravar `boletim` como `"Fechamento"`;
- `cdi_diario`: `data` DATE, `taxa_dia` DOUBLE (percentual ao dia, como publicada) e `chave_raw` VARCHAR.

**Origem:** `docs/enunciado.md`; OBJ-01 e OBJ-03.
**Dado** PTAX e CDI coletados, **Quando** um comando valida o esquema e os registros, **Então** os campos/tipos estão corretos, o boletim de fechamento com tipoBoletim começando com `"Fechamento"` é gravado como `"Fechamento"` na silver e as taxas correspondem às datas publicadas.

### RF-09 — Colocar registros inválidos em quarentena

**Descrição:** Enviar registros que falham na validação Pydantic para `quarentena/` com o motivo e registrar a contagem no log da execução.
**Origem:** `docs/enunciado.md`.
**Dado** um registro inválido, **Quando** o processamento termina, **Então** comandos localizam registro/motivo em `quarentena/` e a contagem no log.

### RF-10 — Reconstruir camadas derivadas do raw

**Descrição:** Reconstruir silver e, posteriormente, gold a partir do raw com um único comando.
**Origem:** `docs/enunciado.md`.
**Dado** raw disponível, **Quando** o comando único é executado, **Então** gera silver e, quando implementada, gold a partir do raw.

### RF-11 — Gravar tabelas silver nos caminhos contratados

**Descrição:** Usar estes caminhos no lake; `preco_diario` também particiona por data:

| Tabela | Caminho |
|---|---|
| `colecao` | `silver/colecao/group_id=24587/colecao.parquet` |
| `produto` | `silver/produto/group_id=24587/produto.parquet` |
| `preco_diario` | `silver/preco_diario/group_id=24587/data=AAAA-MM-DD/preco.parquet` |
| `cambio_diario` | `silver/cambio_diario/group_id=24587/cambio.parquet` |
| `cdi_diario` | `silver/cdi_diario/group_id=24587/cdi.parquet` |

**Origem:** orientação técnica do projeto, confirmada nesta revisão.
**Dado** uma silver gerada para a coleção e data D, **Quando** um comando lista os objetos silver, **Então** cada tabela está no caminho indicado, com `group_id=24587` e, para `preco_diario`, `data=D`.

### RF-12 — Agendar e repetir a coleta

**Descrição:** Coletar uma vez ao dia, após a atualização do TCGCSV (por volta de 20h UTC). Em caso de falha, repetir com espera crescente, sem fixar tentativas ou intervalos não especificados.
**Origem:** `docs/enunciado.md` e orientação desta revisão.
**Dado** agendamento e falha simulada, **Quando** comandos/logs são verificados, **Então** há uma execução diária após 20h UTC e tentativas com esperas crescentes.

### RF-13 — Corrigir resposta PTAX vazia no raw

**Descrição:** Permitir a correção de `cotacao.json` somente em `raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json` quando o objeto existente tem `"value": []` e a nova resposta PTAX para a mesma data contém pelo menos um boletim de fechamento (`tipoBoletim` começa com `"Fechamento"`). Respostas com somente abertura e intermediários não autorizam a correção. Substituir o objeto na mesma chave e registrar no log os hashes antigo e novo. Nenhuma outra chave pode ser substituída.
**Origem:** ADR-003; regra do projeto de corrigir erro gravando novamente na mesma chave.
**Dado** que o `cotacao.json` PTAX dessa data já existe com `"value": []` e uma nova resposta da fonte contém um boletim de fechamento (`tipoBoletim` começa com `"Fechamento"`), **Quando** a correção é gravada, **Então** o conteúdo da mesma chave é atualizado, os hashes antigo e novo são registrados no log e todos os demais objetos raw permanecem imutáveis.

## Requisitos não funcionais

### RNF-01 — Preservar compatibilidade do contrato

**Descrição:** Manter estáveis os nomes e tipos mínimos da silver; colunas extras não os substituem nem alteram.
**Origem:** `docs/enunciado.md`.
**Dado** um esquema silver, **Quando** comparado ao contrato por comando, **Então** todos os nomes e tipos mínimos correspondem.

### RNF-02 — Não versionar segredos

**Descrição:** Não incluir credenciais, chaves ou segredos em arquivos versionados, docs, logs, testes ou prompts.
**Origem:** `AGENTS.md`.
**Dado** arquivos preparados para versionamento, **Quando** uma busca automatizada é executada, **Então** não são encontrados segredos.

### RNF-03 — Restringir escopo de acesso por coleção

**Descrição:** Gravar somente sob `group_id=24587` e manter leitura dos demais prefixos.
**Origem:** `AGENTS.md`; `docs/enunciado.md`.
**Dado** comandos de leitura e gravação, **Quando** as permissões são verificadas, **Então** gravação limita-se a `group_id=24587` e leituras dos outros grupos são permitidas.

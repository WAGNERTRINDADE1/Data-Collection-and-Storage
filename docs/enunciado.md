# Especificação técnica — POR, ME03: Perfect Order

## Coleta

- Coleção: **POR, ME03: Perfect Order**, `groupId=24587`, lançamento em 27/03/2026.
- Coletar diariamente produtos e preços do TCGCSV, cotações PTAX do dólar e CDI do Banco Central.
- O TCGCSV publica dados JSON/CSV e atualiza os preços por volta de 20h UTC. Uma coleta diária consulta a lista de produtos e preços; os preços se relacionam aos produtos por `productId`. Um produto pode ter linhas distintas por acabamento.
- Enviar um `User-Agent` próprio nas requisições ao TCGCSV, aguardar pelo menos 100 ms entre chamadas e respeitar o limite de 10.000 requisições por dia.
- A PTAX do dia contém todos os boletins; usar o boletim `Fechamento`. O CDI é publicado por dia útil, geralmente na manhã seguinte.
- Gravar as respostas originais sem alteração em `raw/`. Objetos brutos são imutáveis: não sobrescrever nem apagar. Uma coleta repetida no mesmo dia não pode duplicar a série.
- Dias sem coleta permanecem lacunas. Preço ausente é nulo, nunca zero; não interpolar preços faltantes.

## Endpoints e dados de origem

| Fonte | Endpoint | Dados |
|---|---|---|
| TCGCSV — coleções da categoria Pokémon (`categoryId=3`) | `https://tcgcsv.com/tcgplayer/3/groups` | Grupos/coleções |
| TCGCSV — produtos POR | `https://tcgcsv.com/tcgplayer/3/24587/products` | Produtos, incluindo `productId`, nome, imagem, página e dados estendidos como raridade e número |
| TCGCSV — preços POR | `https://tcgcsv.com/tcgplayer/3/24587/prices` | `lowPrice`, `midPrice`, `highPrice` e `marketPrice`, associados a `productId` e acabamento |
| Banco Central — PTAX | `https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoMoedaDia(moeda=@moeda,dataCotacao=@dataCotacao)?@moeda='USD'&@dataCotacao='MM-DD-AAAA'&$format=json` | Cotações de compra e venda do USD e boletins do dia; usar `Fechamento` |
| Banco Central — CDI/SGS, série 12 | `https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=DD/MM/AAAA&dataFinal=DD/MM/AAAA` | Taxa DI diária publicada para dias úteis |

Produtos selados — como booster box, Elite Trainer Box, booster bundle e blisters — são coletados junto com cartas avulsas.

## Estrutura das chaves do raw

Usar a data da coleta na partição `data` e o identificador da coleção na partição `group_id`:

```text
raw/
├── tcgplayer/group_id=24587/data=AAAA-MM-DD/products.json
├── tcgplayer/group_id=24587/data=AAAA-MM-DD/prices.json
├── bcb_ptax/group_id=24587/data=AAAA-MM-DD/cotacao.json
└── bcb_cdi/group_id=24587/data=AAAA-MM-DD/cdi.json
```

Cada arquivo contém a resposta original da respectiva fonte, sem transformação.

## Contrato da silver

Os nomes e tipos abaixo são obrigatórios. Colunas extras são permitidas.

| Entidade | Grão | Colunas mínimas |
|---|---|---|
| `colecao` | Uma coleção | `group_id` INTEGER, `nome` VARCHAR, `sigla` VARCHAR, `data_lancamento` DATE, `responsavel` VARCHAR |
| `produto` | Um produto da coleção | `product_id` INTEGER, `group_id` INTEGER, `nome` VARCHAR, `tipo_produto` VARCHAR (`carta` ou `selado`), `raridade` VARCHAR, `numero` VARCHAR, `image_url` VARCHAR, `url` VARCHAR |
| `preco_diario` | Um produto, acabamento e dia | `data` DATE, `product_id` INTEGER, `group_id` INTEGER, `acabamento` VARCHAR, `market_price` DOUBLE, `low_price` DOUBLE, `mid_price` DOUBLE, `high_price` DOUBLE, `moeda` VARCHAR, `fonte` VARCHAR, `chave_raw` VARCHAR |
| `cambio_diario` | Um dia útil com PTAX | `data` DATE, `cotacao_compra` DOUBLE, `cotacao_venda` DOUBLE, `data_hora_cotacao` TIMESTAMP, `boletim` VARCHAR (`Fechamento`), `chave_raw` VARCHAR |
| `cdi_diario` | Um dia útil com taxa DI | `data` DATE, `taxa_dia` DOUBLE (percentual ao dia, como publicada), `chave_raw` VARCHAR |

Preços do TCGplayer são cotados em USD. Quando não houver preço, manter o campo nulo na silver e excluí-lo dos cálculos de média e variação. Registros que falharem na validação do modelo devem ser enviados para quarentena com o motivo; registrar a contagem na execução.

## Cinco perguntas e recortes

Todos os valores apresentados devem estar em reais, com opção de consulta em dólar. Os filtros de preço mínimo permanecem em USD. Mostrar imagem para as cartas citadas e permitir abrir a página do produto no TCGplayer. As perguntas 1, 2 e 4 usam a coleção do aluno; as perguntas 3 e 5 usam os dados da turma.

| # | Pergunta | Métrica e grão | Apresentação e recortes |
|---|---|---|---|
| 1 | Quais cartas da minha coleção mais valorizaram e quais mais desvalorizaram desde o início da coleta? | Variação percentual em BRL entre o primeiro e o último dia, por carta e acabamento; decompor em efeito da carta, do câmbio e efeito cruzado. | Dois rankings de dez cartas, com imagem, preços inicial e atual em BRL e decomposição da variação. Incluir somente cartas acima de US$ 1 no primeiro dia. Excluir raridade `Code Card`. |
| 2 | Na minha coleção, o produto selado guardou valor melhor que as cartas avulsas? | Índice base 100 no primeiro dia: média dos selados contra a soma dos preços das cartas de raridade Double Rare em diante. | Gráfico de linhas dos dois índices ao longo do período. |
| 3 | Qual coleção da turma valorizou mais no período? | Valor diário em BRL, calculado pela soma do preço de um exemplar de cada carta; índice base 100 por coleção, com PTAX também indexada a 100. | Gráfico de linhas por coleção, destacando a coleção do aluno. Excluir raridade `Code Card`. |
| 4 | Onde está concentrado o valor de cada coleção? | Participação de cada raridade no valor total no último dia e quantidade de cartas que, juntas, somam 80% do valor. | Barras empilhadas a 100% por coleção, com a contagem de cartas ao lado. Excluir raridade `Code Card`. |
| 5 | Quais cartas da turma deram mais retorno para o risco assumido? | Retorno no período versus volatilidade, medida pelo desvio-padrão dos retornos diários. | Dispersão risco × retorno, cor por coleção e imagem no cursor. Incluir cartas acima de US$ 5. |

O preço mínimo em USD evita que variações percentuais de cartas de valor muito baixo dominem os rankings sem representar valor relevante para a coleção.

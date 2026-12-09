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

## Lakehouse e modelagem dimensional

A gold é um esquema estrela lido pelo DuckDB, com Parquet no MinIO por trás e acesso pela extensão `httpfs`, como na Aula 04. O fato central é o preço diário, e cada pergunta do dashboard é uma agregação desse fato por alguma dimensão.

| Tabela gold | Grão ou conteúdo |
|---|---|
| `fato_preco_diario` | um produto, em um acabamento, em um dia: preço de mercado, mínimo, médio e máximo |
| `dim_produto` | nome, tipo (carta ou selado), categoria do selado, raridade, número, URL da imagem e da página |
| `dim_colecao` | nome, sigla, série (Scarlet & Violet ou Mega Evolution), data de lançamento, responsável |
| `dim_data` | data, dia da semana, semana, mês |
| `dim_acabamento` | `Normal`, `Holofoil`, `Reverse Holofoil` e outros que a fonte trouxer |
| `fato_cambio_diario` | um dia de calendário: a PTAX aplicada naquele dia, a data do boletim de origem e o CDI do dia (zero em dia sem taxa) |

A gold de cada aluno é construída sobre a silver de todas as coleções, lida com um curinga como `s3://tcg/silver/preco_diario/*/*/*.parquet`. Os dias desde o lançamento são calculados na consulta, a partir da data do fato e da data de lançamento da coleção, e não ficam guardados em nenhuma dimensão. A escolha do modelo é registrada num ADR que cita as perguntas abaixo.

## Conversão para reais

O TCGplayer publica preço todos os dias, inclusive sábado, domingo e feriado. A PTAX só existe em dia útil. Em 12/10/2026, feriado nacional, não houve boletim, e o mesmo vale para 10/10 e 11/10, sábado e domingo. O preço desses três dias precisa de um câmbio, e a regra para escolhê-lo é a parte difícil da conversão.

A regra do projeto é a da última cotação conhecida: o preço do dia D usa o boletim de fechamento da PTAX do próprio dia D ou, se ele não existir, o do dia útil anterior mais próximo. Os preços de 10/10, 11/10 e 12/10 usam a PTAX de 09/10. Nunca se usa uma cotação posterior ao dia do preço, porque o colecionador não a conhecia naquele dia. No DuckDB, essa junção se escreve com `ASOF JOIN`, que liga cada linha à última linha da outra tabela com data menor ou igual.

```sql
SELECT p.data, p.product_id, p.acabamento, p.market_price,
       c.data AS data_ptax, c.cotacao_venda,
       p.market_price * c.cotacao_venda AS market_price_brl
FROM preco_diario p
ASOF JOIN cambio_diario c ON p.data >= c.data;
```

O fato de preço guarda `market_price_brl`, a cotação aplicada e `data_ptax`, a data do boletim usado. Com isso, qualquer valor em reais no dashboard pode ser refeito à mão, e um teste de unidade com a semana de 09/10 a 13/10 verifica a regra nos dois casos que costumam falhar: o fim de semana e o feriado.

### Quanto veio da carta e quanto veio do dólar

Para quem compra em dólar e mede o patrimônio em reais, a variação em reais junta dois movimentos. Se uma carta passa de US$ 100 para US$ 110 (alta de 10%) enquanto a PTAX passa de R$ 5,00 para R$ 5,25 (alta de 5%), o preço em reais vai de R$ 500,00 para R$ 577,50, uma alta de 15,5%. A conta se decompõe em `(1 + r_brl) = (1 + r_usd) × (1 + r_cambio)`: 10% da carta, 5% do câmbio e 0,5% do efeito cruzado. Os números do exemplo são ilustrativos; no projeto, a decomposição é calculada com os preços e as cotações coletados.

Essa separação muda a leitura do dashboard. Uma carta que subiu 3% em reais pode ter caído em dólar num período de alta do câmbio, e o colecionador que olhar só o número em reais vai atribuir à carta um ganho que veio da moeda.

## As cinco perguntas iniciais

O dashboard precisa responder a estas cinco perguntas, com os valores em reais e uma chave para ver em dólar. Cada painel mostra a imagem das cartas que cita e permite abrir a página do produto no TCGplayer. As perguntas 1, 2 e 4 partem da coleção do aluno e as perguntas 3 e 5 exigem os dados da turma. Os filtros de preço mínimo continuam em dólar, para que a lista de cartas não mude quando o câmbio muda.

| Pergunta | Métrica e grão | Visualização sugerida |
|---|---|---|
| 1. Quais cartas da minha coleção mais valorizaram e quais mais desvalorizaram desde o início da coleta? | Variação percentual em reais entre o primeiro e o último dia, por carta e acabamento, decomposta em efeito da carta, efeito do câmbio e efeito cruzado, considerando só cartas acima de US$ 1 no primeiro dia | Dois rankings de dez cartas, com imagem, preço inicial e atual em reais e a variação dividida nas três partes |
| 2. Na minha coleção, o produto selado guardou valor melhor que as cartas avulsas? | Índice base 100 no primeiro dia: média dos selados contra a soma do preço das cartas de raridade Double Rare em diante | Gráfico de linhas com os dois índices no tempo |
| 3. Qual coleção da turma valorizou mais no período? | Valor da coleção no dia em reais (soma do `market_price_brl` de um exemplar de cada carta) em índice base 100, por coleção, com a PTAX no mesmo gráfico em índice base 100 | Gráfico de linhas com uma linha por coleção, destacando a do aluno |
| 4. Onde está concentrado o valor de cada coleção? | Participação de cada raridade no valor total da coleção no último dia e número de cartas que somam 80% do valor | Barras empilhadas a 100% por coleção, com a contagem ao lado |
| 5. Quais cartas da turma deram mais retorno para o risco assumido? | Retorno no período contra volatilidade (desvio-padrão dos retornos diários), para cartas acima de US$ 5 | Dispersão risco × retorno, cor por coleção, imagem ao passar o cursor |

Os filtros de preço mínimo existem por um motivo de cálculo: uma carta comum que passa de US$ 0,10 para US$ 0,30 aparece com 200% de valorização e domina qualquer ranking, sem que isso tenha valor para quem investe. Cards de código digital (raridade `Code Card`) ficam fora das perguntas 1, 3 e 4, porque não são colecionáveis.

> Depois das cinco perguntas e do desafio, o aluno pode estender o projeto: valor esperado de abrir um booster box contra o preço da caixa fechada; curva de preço pelos dias desde o lançamento, comparando coleções de idades diferentes; diferença entre `low_price` e `market_price` como sinal de liquidez; preço da carta graduada no PriceCharting contra a carta solta; histórico anterior à coleta pelo arquivo do TCGCSV; alertas de variação diária acima de um limite.

## Desafio: a carteira do colecionador

As cinco perguntas descrevem o que aconteceu com os preços. O desafio pergunta o que teria acontecido com o dinheiro de quem comprou. Com R$ 1.000,00 no primeiro dia de coleta, o colecionador teria terminado o período com mais dinheiro em cartas avulsas, em produto selado, em dólar parado ou no CDI?

A resposta exige regras que as perguntas anteriores não pedem. Quem compra carta no TCGplayer compra dólar pela cotação de venda e, ao vender a carta, recebe dólar que volta a reais pela cotação de compra. Ninguém compra 0,37 booster box: as unidades são inteiras, e a sobra fica em caixa. E vender tem custo, porque o marketplace fica com uma parte do preço.

| Carteira | Regra de montagem no primeiro dia |
|---|---|
| `selado` | Unidades inteiras do booster box da coleção; se ele não tiver preço no primeiro dia, o selado de maior preço com preço, escolha registrada em ADR |
| `cesta_raras` | R$ 100,00 em cada uma das dez cartas de maior `market_price` no primeiro dia, em unidades inteiras |
| `propria` | Regra definida pelo aluno, registrada num ADR com commit anterior ao primeiro cálculo da carteira |
| `dolar` | R$ 1.000,00 convertidos pela PTAX de venda do primeiro dia e guardados em dólar |
| `cdi` | R$ 1.000,00 corrigidos pelo CDI de cada dia útil, com juros compostos |

A carteira é avaliada todo dia pelo valor de liquidação: o que o colecionador receberia em reais se vendesse tudo naquele dia. Para as carteiras de cartas e de selados, o valor é a soma de unidades × `market_price` × (1 − taxa de venda) × PTAX de compra, mais a sobra em caixa, que rende CDI. A taxa de venda é um parâmetro do pipeline, com 15% como hipótese declarada no ADR; o dashboard mostra o resultado com a taxa e sem ela, e a diferença entre os dois entra no ATAM como ponto de sensibilidade.

Três armadilhas costumam aparecer. A primeira é usar informação do futuro: a escolha das dez cartas usa só os preços do primeiro dia, e um teste verifica que acrescentar dias posteriores à silver não muda a composição. A segunda é o preço ausente: na avaliação da carteira, um produto sem preço no dia usa o último preço observado, e o painel marca esses dias, sem gravar nada inventado na silver. A terceira é o calendário do CDI: ele só rende em dia útil, então sábado, domingo e feriado não acrescentam juros.

| Métrica | Definição |
|---|---|
| Retorno acumulado | valor de liquidação no último dia dividido por R$ 1.000,00, menos 1 |
| Excesso sobre o CDI | retorno acumulado da carteira menos o retorno acumulado da carteira `cdi` |
| Perda máxima | a maior queda, em %, entre um pico do valor da carteira e o ponto mais baixo depois dele |
| Dias com preço carregado | número de dias em que algum item da carteira usou o último preço observado |

O resultado de cada aluno vai para `tcg/gold_turma/carteira/`, num segundo contrato comum: `data` DATE, `group_id` INTEGER, `carteira` VARCHAR (os cinco nomes da tabela acima), `valor_brl` DOUBLE, `retorno_acumulado` DOUBLE, `taxa_venda` DOUBLE. Com ele, o dashboard ganha um placar da turma: em quantas coleções o selado ganhou do CDI, em quantas a cesta de raras ganhou do dólar parado, e qual coleção teve a carteira com menor perda máxima.

## Limites do dado

O `market_price` do TCGplayer é calculado a partir de vendas recentes nos Estados Unidos, em dólar, e não separa a condição da carta: o TCGCSV não publica preço por SKU, que é a combinação de produto, idioma, acabamento e condição. Também não inclui frete, taxas do marketplace nem o preço praticado no Brasil. Uma valorização no dashboard indica que o preço de venda subiu no marketplace, e não quanto um colecionador ganharia ao vender a carta.

A PTAX é uma taxa de referência calculada pelo Banco Central a partir das operações do mercado interbancário. Quem paga com cartão internacional paga outra cotação, com spread do banco e IOF, então o valor em reais do dashboard é uma aproximação do custo real, e o desafio compara as carteiras sob a mesma aproximação. O CDI entra como referência de renda fixa, sem imposto de renda e sem taxas de corretora.

A série vai de outubro a dezembro de 2026, cerca de sete semanas. Esse intervalo sustenta descrever o que aconteceu no período e comparar coleções na mesma janela; não sustenta previsão de preço nem recomendação de compra, e uma carteira que ganhou do CDI em sete semanas não diz nada sobre o semestre seguinte. O dashboard mostra evidência, e quem decide é o colecionador.

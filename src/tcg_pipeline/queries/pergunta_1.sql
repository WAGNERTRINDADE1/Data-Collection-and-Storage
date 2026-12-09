WITH ranked_prices AS (
    SELECT
        price.data,
        price.group_id,
        price.product_id,
        price.acabamento,
        price.market_price_usd,
        price.market_price_brl,
        price.cotacao_aplicada,
        price.data_ptax,
        ROW_NUMBER() OVER (
            PARTITION BY price.group_id, price.product_id, price.acabamento
            ORDER BY price.data ASC
        ) AS first_price_rank,
        ROW_NUMBER() OVER (
            PARTITION BY price.group_id, price.product_id, price.acabamento
            ORDER BY price.data DESC
        ) AS last_price_rank
    FROM fato_preco_diario AS price
    WHERE price.market_price_usd IS NOT NULL
),
price_periods AS (
    SELECT
        first_price.group_id,
        first_price.product_id,
        first_price.acabamento,
        first_price.data AS data_inicial,
        last_price.data AS data_final,
        first_price.market_price_usd AS preco_inicial_usd,
        last_price.market_price_usd AS preco_final_usd,
        first_price.market_price_brl AS preco_inicial_brl,
        last_price.market_price_brl AS preco_final_brl,
        first_price.cotacao_aplicada AS cotacao_inicial,
        last_price.cotacao_aplicada AS cotacao_final,
        first_price.data_ptax AS data_ptax_inicial,
        last_price.data_ptax AS data_ptax_final,
        product.nome,
        product.raridade,
        product.image_url,
        product.url
    FROM ranked_prices AS first_price
    JOIN ranked_prices AS last_price
        ON last_price.group_id = first_price.group_id
        AND last_price.product_id = first_price.product_id
        AND last_price.acabamento = first_price.acabamento
        AND last_price.last_price_rank = 1
    JOIN dim_produto AS product
        ON product.group_id = first_price.group_id
        AND product.product_id = first_price.product_id
    WHERE first_price.first_price_rank = 1
        AND product.tipo_produto = 'carta'
        AND product.raridade IS DISTINCT FROM 'Code Card'
        AND first_price.market_price_usd > 1
        AND first_price.market_price_brl IS NOT NULL
        AND last_price.market_price_brl IS NOT NULL
        AND first_price.cotacao_aplicada > 0
        AND last_price.cotacao_aplicada > 0
),
decomposed AS (
    SELECT
        *,
        preco_final_brl - preco_inicial_brl AS variacao_total_brl,
        (preco_final_usd - preco_inicial_usd) * cotacao_inicial
            AS variacao_carta_brl,
        preco_inicial_usd * (cotacao_final - cotacao_inicial)
            AS variacao_cambio_brl,
        (preco_final_usd - preco_inicial_usd)
            * (cotacao_final - cotacao_inicial)
            AS variacao_cruzado_brl,
        100.0 * (preco_final_brl / preco_inicial_brl - 1)
            AS variacao_total_percentual,
        100.0 * (preco_final_usd / preco_inicial_usd - 1)
            AS variacao_carta_percentual,
        100.0 * (cotacao_final / cotacao_inicial - 1)
            AS variacao_cambio_percentual,
        100.0
            * (preco_final_usd / preco_inicial_usd - 1)
            * (cotacao_final / cotacao_inicial - 1)
            AS variacao_cruzado_percentual
    FROM price_periods
    WHERE preco_inicial_brl > 0
),
highs AS (
    SELECT
        'alta' AS ranking,
        ROW_NUMBER() OVER (
            ORDER BY variacao_total_percentual DESC, nome, acabamento, product_id
        ) AS posicao,
        *
    FROM decomposed
    WHERE variacao_total_percentual > 0
    QUALIFY posicao <= 10
),
lows AS (
    SELECT
        'baixa' AS ranking,
        ROW_NUMBER() OVER (
            ORDER BY variacao_total_percentual ASC, nome, acabamento, product_id
        ) AS posicao,
        *
    FROM decomposed
    WHERE variacao_total_percentual < 0
    QUALIFY posicao <= 10
)
SELECT * FROM highs
UNION ALL
SELECT * FROM lows
ORDER BY ranking, posicao

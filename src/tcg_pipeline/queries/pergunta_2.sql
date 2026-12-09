WITH d0 AS (
    SELECT MIN(data) AS data
    FROM fato_preco_diario
    WHERE market_price_usd IS NOT NULL
),
ranked_d0_finishes AS (
    SELECT
        price.group_id,
        price.product_id,
        price.acabamento,
        ROW_NUMBER() OVER (
            PARTITION BY price.group_id, price.product_id
            ORDER BY price.market_price_usd DESC, price.acabamento ASC
        ) AS finish_rank
    FROM fato_preco_diario AS price
    CROSS JOIN d0
    WHERE price.data = d0.data
        AND price.market_price_usd IS NOT NULL
),
selected_products AS (
    SELECT
        product.group_id,
        product.product_id,
        selected.acabamento,
        CASE
            WHEN product.tipo_produto = 'selado' THEN 'selados'
            ELSE 'cartas_double_rare_ou_superior'
        END AS serie
    FROM ranked_d0_finishes AS selected
    JOIN dim_produto AS product
        ON product.group_id = selected.group_id
        AND product.product_id = selected.product_id
    WHERE selected.finish_rank = 1
        AND (
            product.tipo_produto = 'selado'
            OR (
                product.tipo_produto = 'carta'
                AND product.raridade IN (
                    'Double Rare',
                    'Ultra Rare',
                    'Illustration Rare',
                    'Special Illustration Rare',
                    'Mega Hyper Rare'
                )
            )
        )
),
series AS (
    SELECT 'selados' AS serie
    UNION ALL
    SELECT 'cartas_double_rare_ou_superior'
),
calendar AS (
    SELECT data
    FROM dim_data
    WHERE data >= (SELECT data FROM d0)
),
daily_products AS (
    SELECT
        series.serie,
        calendar.data,
        selected.product_id,
        price.market_price_brl
    FROM series
    CROSS JOIN calendar
    LEFT JOIN selected_products AS selected
        ON selected.serie = series.serie
    LEFT JOIN fato_preco_diario AS price
        ON price.group_id = selected.group_id
        AND price.product_id = selected.product_id
        AND price.acabamento = selected.acabamento
        AND price.data = calendar.data
),
daily_values AS (
    SELECT
        serie,
        data,
        COUNT(product_id) AS quantidade_coorte,
        CASE
            WHEN COUNT(market_price_brl) = COUNT(product_id)
                AND COUNT(product_id) > 0
            THEN CASE
                WHEN serie = 'selados' THEN AVG(market_price_brl)
                ELSE SUM(market_price_brl)
            END
            ELSE NULL
        END AS valor_brl
    FROM daily_products
    GROUP BY serie, data
),
base_values AS (
    SELECT serie, valor_brl AS valor_base_brl
    FROM daily_values
    WHERE data = (SELECT data FROM d0)
)
SELECT
    daily_values.serie,
    daily_values.data,
    daily_values.quantidade_coorte,
    daily_values.valor_brl,
    CASE
        WHEN daily_values.valor_brl IS NOT NULL
            AND base_values.valor_base_brl > 0
        THEN 100.0 * daily_values.valor_brl / base_values.valor_base_brl
        ELSE NULL
    END AS indice_base_100
FROM daily_values
LEFT JOIN base_values
    ON base_values.serie = daily_values.serie
ORDER BY daily_values.data, daily_values.serie
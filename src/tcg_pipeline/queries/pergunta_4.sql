WITH d0 AS (
    SELECT MIN(data) AS data
    FROM fato_preco_diario
    WHERE market_price_usd IS NOT NULL
),
last_day AS (
    SELECT MAX(data) AS data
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
selected_cards AS (
    SELECT
        product.group_id,
        product.product_id,
        product.raridade,
        selected.acabamento
    FROM ranked_d0_finishes AS selected
    JOIN dim_produto AS product
        ON product.group_id = selected.group_id
        AND product.product_id = selected.product_id
    WHERE selected.finish_rank = 1
        AND product.tipo_produto = 'carta'
        AND product.raridade IS NOT NULL
        AND product.raridade <> 'Code Card'
),
last_day_prices AS (
    SELECT
        selected.product_id,
        selected.raridade,
        price.market_price_brl AS valor_brl
    FROM selected_cards AS selected
    CROSS JOIN last_day
    JOIN fato_preco_diario AS price
        ON price.group_id = selected.group_id
        AND price.product_id = selected.product_id
        AND price.acabamento = selected.acabamento
        AND price.data = last_day.data
    WHERE price.market_price_brl IS NOT NULL
),
totals AS (
    SELECT
        COUNT(*) AS total_cartas_consideradas,
        SUM(valor_brl) AS valor_total_brl
    FROM last_day_prices
),
rarity_values AS (
    SELECT raridade, SUM(valor_brl) AS valor_brl
    FROM last_day_prices
    GROUP BY raridade
),
ranked_cards AS (
    SELECT
        price.product_id,
        price.raridade,
        price.valor_brl,
        ROW_NUMBER() OVER (
            ORDER BY price.valor_brl DESC, price.product_id ASC
        ) AS posicao_valor,
        SUM(price.valor_brl) OVER (
            ORDER BY price.valor_brl DESC, price.product_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS valor_acumulado_brl
    FROM last_day_prices AS price
),
threshold AS (
    SELECT MIN(ranked.posicao_valor) AS cartas_necessarias_80
    FROM ranked_cards AS ranked
    CROSS JOIN totals
    WHERE totals.valor_total_brl > 0
        AND ranked.valor_acumulado_brl >= 0.8 * totals.valor_total_brl
),
rarity_results AS (
    SELECT
        'participacao_raridade' AS resultado,
        rarity.raridade,
        NULL::BIGINT AS product_id,
        rarity.valor_brl,
        100.0 * rarity.valor_brl / NULLIF(totals.valor_total_brl, 0)
            AS participacao_percentual,
        NULL::BIGINT AS posicao_valor,
        NULL::DOUBLE AS percentual_acumulado,
        threshold.cartas_necessarias_80,
        totals.total_cartas_consideradas,
        totals.valor_total_brl
    FROM rarity_values AS rarity
    CROSS JOIN totals
    CROSS JOIN threshold
),
needed_cards AS (
    SELECT
        'carta_80' AS resultado,
        ranked.raridade,
        ranked.product_id,
        ranked.valor_brl,
        100.0 * ranked.valor_brl / NULLIF(totals.valor_total_brl, 0)
            AS participacao_percentual,
        ranked.posicao_valor,
        100.0 * ranked.valor_acumulado_brl
            / NULLIF(totals.valor_total_brl, 0) AS percentual_acumulado,
        threshold.cartas_necessarias_80,
        totals.total_cartas_consideradas,
        totals.valor_total_brl
    FROM ranked_cards AS ranked
    CROSS JOIN totals
    CROSS JOIN threshold
    WHERE ranked.posicao_valor <= threshold.cartas_necessarias_80
),
summary_result AS (
    SELECT
        'resumo_80' AS resultado,
        NULL::VARCHAR AS raridade,
        NULL::BIGINT AS product_id,
        totals.valor_total_brl AS valor_brl,
        NULL::DOUBLE AS participacao_percentual,
        NULL::BIGINT AS posicao_valor,
        NULL::DOUBLE AS percentual_acumulado,
        threshold.cartas_necessarias_80,
        totals.total_cartas_consideradas,
        totals.valor_total_brl
    FROM totals
    CROSS JOIN threshold
)
SELECT * FROM rarity_results
UNION ALL
SELECT * FROM needed_cards
UNION ALL
SELECT * FROM summary_result
ORDER BY
    CASE resultado
        WHEN 'participacao_raridade' THEN 1
        WHEN 'carta_80' THEN 2
        ELSE 3
    END,
    posicao_valor,
    raridade,
    product_id
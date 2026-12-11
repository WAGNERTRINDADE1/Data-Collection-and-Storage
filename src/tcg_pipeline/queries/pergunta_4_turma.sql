-- Pergunta 4 por coleção (RF-29): participação de cada raridade no valor do
-- último dia da coleção e menor número de cartas que alcança 80%.
-- Continuação do WITH que começa com selecao_turma.sql (não repete o WITH).
-- Não usa a coorte da pergunta 3.
ultimo_dia AS (
    SELECT group_id, MAX(data) AS dia
    FROM fato_preco_turma
    GROUP BY group_id
),
-- Cartas com raridade e preço não nulo no último dia, no acabamento fixado
-- em D0, sem Code Card.
cartas_p4 AS (
    SELECT
        f.group_id,
        f.product_id,
        p.raridade,
        f.market_price_brl AS valor_brl,
        f.market_price_usd AS valor_usd
    FROM fato_preco_turma AS f
    JOIN ultimo_dia AS u ON u.group_id = f.group_id AND u.dia = f.data
    JOIN acabamento_fixo AS a
        ON a.group_id = f.group_id
        AND a.product_id = f.product_id
        AND a.acabamento = f.acabamento
    JOIN dim_produto_turma AS p
        ON p.group_id = f.group_id AND p.product_id = f.product_id
    WHERE f.market_price_brl IS NOT NULL
        AND f.market_price_usd IS NOT NULL
        AND p.raridade IS NOT NULL
        AND TRIM(p.raridade) <> ''
        AND p.raridade <> 'Code Card'
),
-- Ordem decrescente de valor; empate decidido por product_id.
ranqueadas AS (
    SELECT
        group_id,
        product_id,
        ROW_NUMBER() OVER (
            PARTITION BY group_id ORDER BY valor_brl DESC, product_id ASC
        ) AS posicao,
        SUM(valor_brl) OVER (
            PARTITION BY group_id
            ORDER BY valor_brl DESC, product_id ASC
            ROWS UNBOUNDED PRECEDING
        ) AS acumulado,
        SUM(valor_brl) OVER (PARTITION BY group_id) AS total_brl
    FROM cartas_p4
),
necessarias AS (
    SELECT group_id, MIN(posicao) AS cartas_necessarias_80
    FROM ranqueadas
    -- acumulado >= 80% do total, sem a imprecisão de multiplicar por 0,8
    WHERE acumulado * 5 >= total_brl * 4
    GROUP BY group_id
),
por_raridade AS (
    SELECT
        group_id,
        raridade,
        SUM(valor_brl) AS valor_brl,
        SUM(valor_usd) AS valor_usd,
        COUNT(*) AS cartas_raridade
    FROM cartas_p4
    GROUP BY group_id, raridade
),
totais AS (
    SELECT group_id, SUM(valor_brl) AS total_brl, COUNT(*) AS total_cartas
    FROM cartas_p4
    GROUP BY group_id
),
-- Cartas (sem Code Card) que ficaram fora por falta de preço ou de raridade.
fora AS (
    SELECT p.group_id, COUNT(*) - COUNT(c.product_id) AS cartas_fora
    FROM dim_produto_turma AS p
    LEFT JOIN cartas_p4 AS c
        ON c.group_id = p.group_id AND c.product_id = p.product_id
    WHERE COALESCE(p.raridade, '') <> 'Code Card'
    GROUP BY p.group_id
)
SELECT
    r.group_id,
    col.sigla,
    col.e_aluno,
    r.raridade,
    r.valor_brl,
    r.valor_usd,
    r.valor_brl / t.total_brl * 100 AS participacao_percentual,
    r.cartas_raridade,
    n.cartas_necessarias_80,
    t.total_cartas AS total_cartas_consideradas,
    COALESCE(fo.cartas_fora, 0) AS cartas_fora
FROM por_raridade AS r
JOIN totais AS t ON t.group_id = r.group_id
JOIN necessarias AS n ON n.group_id = r.group_id
JOIN dim_colecao_turma AS col ON col.group_id = r.group_id
LEFT JOIN fora AS fo ON fo.group_id = r.group_id
WHERE t.total_brl > 0
ORDER BY r.group_id, r.valor_brl DESC, r.raridade

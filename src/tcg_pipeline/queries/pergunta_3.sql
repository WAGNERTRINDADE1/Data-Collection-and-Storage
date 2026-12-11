-- Pergunta 3 (RF-28): valor diário da coorte por coleção, índice base 100
-- no primeiro dia da coleção e PTAX base 100 no primeiro dia da janela.
-- Continuação do WITH que começa com selecao_turma.sql (não repete o WITH).
colecoes_p3 AS (
    SELECT group_id, sigla, e_aluno
    FROM dim_colecao_turma
    WHERE situacao = 'incluida' AND motivo_exclusao_p3 IS NULL
),
total_cartas AS (
    SELECT group_id, COUNT(*) AS cartas
    FROM dim_produto_turma
    GROUP BY group_id
),
-- Um exemplar de cada carta da coorte, no acabamento fixado em D0.
valor_diario AS (
    SELECT
        f.group_id,
        f.data,
        CASE WHEN COUNT(f.market_price_brl) = COUNT(*)
             THEN SUM(f.market_price_brl) END AS valor_brl,
        SUM(f.market_price_usd) AS valor_usd,
        COUNT(DISTINCT f.product_id) AS cartas_coorte
    FROM fato_preco_turma AS f
    JOIN coorte_p3 AS c
        ON c.group_id = f.group_id AND c.product_id = f.product_id
    JOIN acabamento_fixo AS a
        ON a.group_id = f.group_id
        AND a.product_id = f.product_id
        AND a.acabamento = f.acabamento
    GROUP BY f.group_id, f.data
),
ptax_dia AS (
    SELECT data, MIN(cotacao_aplicada) AS ptax_cotacao
    FROM fato_preco_turma
    GROUP BY data
),
ptax_base AS (
    SELECT ptax_cotacao AS base
    FROM ptax_dia
    ORDER BY data
    LIMIT 1
)
SELECT
    v.group_id,
    c.sigla,
    c.e_aluno,
    v.data,
    v.valor_brl,
    v.valor_usd,
    CASE WHEN FIRST_VALUE(v.valor_brl) OVER w > 0
         THEN v.valor_brl / FIRST_VALUE(v.valor_brl) OVER w * 100 END
        AS indice_base_100,
    p.ptax_cotacao,
    CASE WHEN b.base > 0 THEN p.ptax_cotacao / b.base * 100 END
        AS indice_ptax_base_100,
    v.cartas_coorte,
    t.cartas - v.cartas_coorte AS cartas_fora_coorte
FROM valor_diario AS v
JOIN colecoes_p3 AS c ON c.group_id = v.group_id
JOIN total_cartas AS t ON t.group_id = v.group_id
LEFT JOIN ptax_dia AS p ON p.data = v.data
CROSS JOIN ptax_base AS b
WINDOW w AS (PARTITION BY v.group_id ORDER BY v.data)
ORDER BY v.group_id, v.data

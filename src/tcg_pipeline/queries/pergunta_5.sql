-- Pergunta 5 (RF-30): retorno do período e volatilidade por carta.
-- Continuação do WITH que começa com selecao_turma.sql (não repete o WITH).
-- Retornos e volatilidades saem em percentual (como nas outras queries).
-- Code Card NÃO é excluído aqui: só a coorte da pergunta 3 e a pergunta 4
-- (fragmento e pergunta_4_turma.sql) o excluem.
--
-- Carta elegível: preço do acabamento fixado em D0 acima de US$ 5 em D0.
elegiveis AS (
    SELECT a.group_id, a.product_id, a.acabamento
    FROM acabamento_fixo AS a
    JOIN d0_turma AS d ON d.group_id = a.group_id
    JOIN fato_preco_turma AS f
        ON f.group_id = a.group_id
        AND f.product_id = a.product_id
        AND f.acabamento = a.acabamento
        AND f.data = d.d0
    WHERE f.market_price_usd > 5
),
serie AS (
    SELECT
        f.group_id,
        f.product_id,
        f.acabamento,
        f.data,
        f.market_price_usd AS usd,
        f.market_price_brl AS brl
    FROM fato_preco_turma AS f
    JOIN elegiveis AS e
        ON e.group_id = f.group_id
        AND e.product_id = f.product_id
        AND e.acabamento = f.acabamento
    WHERE f.market_price_usd IS NOT NULL AND f.market_price_brl IS NOT NULL
),
-- Retorno diário só entre datas consecutivas de calendário com preço nas
-- duas: a data anterior tem de ser exatamente o dia anterior.
retornos AS (
    SELECT
        s.group_id,
        s.product_id,
        s.acabamento,
        s.brl / NULLIF(p.brl, 0) - 1 AS retorno_brl,
        s.usd / NULLIF(p.usd, 0) - 1 AS retorno_usd
    FROM serie AS s
    JOIN serie AS p
        ON p.group_id = s.group_id
        AND p.product_id = s.product_id
        AND p.acabamento = s.acabamento
        AND p.data = s.data - INTERVAL 1 DAY
),
risco AS (
    SELECT
        group_id,
        product_id,
        acabamento,
        COUNT(*) AS retornos_diarios,
        STDDEV_SAMP(retorno_brl) * 100 AS volatilidade_brl,
        STDDEV_SAMP(retorno_usd) * 100 AS volatilidade_usd
    FROM retornos
    GROUP BY group_id, product_id, acabamento
),
periodo AS (
    SELECT
        group_id,
        product_id,
        acabamento,
        COUNT(*) AS observacoes,
        ARG_MIN(brl, data) AS brl_inicial,
        ARG_MAX(brl, data) AS brl_final,
        ARG_MIN(usd, data) AS preco_inicial_usd,
        ARG_MAX(usd, data) AS preco_final_usd
    FROM serie
    GROUP BY group_id, product_id, acabamento
)
SELECT
    q.group_id,
    c.sigla,
    c.e_aluno,
    q.product_id,
    q.acabamento,
    p.nome,
    p.raridade,
    p.image_url,
    p.url,
    q.preco_inicial_usd,
    q.preco_final_usd,
    (q.brl_final / NULLIF(q.brl_inicial, 0) - 1) * 100 AS retorno_brl,
    r.volatilidade_brl,
    (q.preco_final_usd / NULLIF(q.preco_inicial_usd, 0) - 1) * 100
        AS retorno_usd,
    r.volatilidade_usd,
    q.observacoes,
    r.retornos_diarios
FROM periodo AS q
JOIN risco AS r
    ON r.group_id = q.group_id
    AND r.product_id = q.product_id
    AND r.acabamento = q.acabamento
JOIN dim_produto_turma AS p
    ON p.group_id = q.group_id AND p.product_id = q.product_id
JOIN dim_colecao_turma AS c ON c.group_id = q.group_id
WHERE q.observacoes >= 3 AND r.retornos_diarios >= 2
ORDER BY q.group_id, q.product_id, q.acabamento

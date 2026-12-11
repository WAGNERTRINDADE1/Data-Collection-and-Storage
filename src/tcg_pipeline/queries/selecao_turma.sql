-- Fragmento compartilhado das perguntas da turma (RF-27, RF-28, ADR-006).
-- Não começa com WITH: quem usa escreve `WITH <este fragmento>, outra AS (...)`.
-- Espera as tabelas fato_preco_turma e dim_produto_turma.

-- D0: primeiro dia de cada coleção incluída na janela.
d0_turma AS (
    SELECT group_id, MIN(data) AS d0
    FROM fato_preco_turma
    GROUP BY group_id
),
-- Acabamento fixado em D0 da própria coleção: maior market_price_usd não
-- nulo e, em empate, o menor acabamento em ordem lexicográfica. Nada
-- posterior a D0 entra aqui. Carta sem preço em D0 não tem acabamento.
acabamento_fixo AS (
    SELECT group_id, product_id, acabamento
    FROM (
        SELECT
            f.group_id,
            f.product_id,
            f.acabamento,
            ROW_NUMBER() OVER (
                PARTITION BY f.group_id, f.product_id
                ORDER BY f.market_price_usd DESC, f.acabamento ASC
            ) AS posicao
        FROM fato_preco_turma AS f
        JOIN d0_turma AS d ON d.group_id = f.group_id AND d.d0 = f.data
        JOIN dim_produto_turma AS p
            ON p.group_id = f.group_id AND p.product_id = f.product_id
        WHERE f.market_price_usd IS NOT NULL
            AND p.tipo_produto = 'carta'
    )
    WHERE posicao = 1
),
datas_colecao AS (
    SELECT group_id, COUNT(DISTINCT data) AS total_datas
    FROM fato_preco_turma
    GROUP BY group_id
),
-- Coorte da pergunta 3: cartas com preço não nulo em todas as datas da
-- coleção na janela, sem Code Card.
coorte_p3 AS (
    SELECT a.group_id, a.product_id
    FROM acabamento_fixo AS a
    JOIN dim_produto_turma AS p
        ON p.group_id = a.group_id AND p.product_id = a.product_id
    JOIN fato_preco_turma AS f
        ON f.group_id = a.group_id
        AND f.product_id = a.product_id
        AND f.acabamento = a.acabamento
    JOIN datas_colecao AS n ON n.group_id = a.group_id
    WHERE COALESCE(p.raridade, '') <> 'Code Card'
        AND f.market_price_usd IS NOT NULL
    GROUP BY a.group_id, a.product_id, n.total_datas
    HAVING COUNT(DISTINCT f.data) = n.total_datas
)

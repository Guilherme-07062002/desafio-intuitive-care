-- Etapa 3 - Queries analíticas (PostgreSQL > 10)
SET search_path TO intuitive_care;

-- Query 1: 5 operadoras com maior crescimento percentual entre o 1º e o último trimestre analisado.
-- Estratégia: considerar apenas operadoras com valores nos dois extremos (evita distorções por ausência de dados).
WITH quarters AS (
    SELECT DISTINCT ano, trimestre,
           ROW_NUMBER() OVER (ORDER BY ano, trimestre) AS ord
    FROM despesas_consolidadas
),
limits AS (
    SELECT
        (SELECT MIN(ord) FROM quarters) AS first_ord,
        (SELECT MAX(ord) FROM quarters) AS last_ord
),
per_op AS (
    SELECT
        COALESCE(cnpj, razao_social) AS op_key,
        razao_social,
        ano,
        trimestre,
        SUM(valor_despesas) AS total
    FROM despesas_consolidadas
    GROUP BY COALESCE(cnpj, razao_social), razao_social, ano, trimestre
),
with_ord AS (
    SELECT p.*, q.ord
    FROM per_op p
    JOIN quarters q USING (ano, trimestre)
),
first_last AS (
    SELECT
        op_key,
        MAX(CASE WHEN ord = (SELECT first_ord FROM limits) THEN total END) AS total_first,
        MAX(CASE WHEN ord = (SELECT last_ord FROM limits) THEN total END) AS total_last
    FROM with_ord
    GROUP BY op_key
)
SELECT
    f.op_key,
    f.total_first,
    f.total_last,
    ROUND(((f.total_last - f.total_first) / NULLIF(f.total_first, 0)) * 100, 2) AS crescimento_percentual
FROM first_last f
WHERE f.total_first IS NOT NULL AND f.total_last IS NOT NULL
ORDER BY crescimento_percentual DESC
LIMIT 5;

-- Query 2: distribuição de despesas por UF (top 5) + média por operadora
SELECT
    uf,
    SUM(total_despesas) AS total_uf,
    AVG(total_despesas) AS media_por_operadora
FROM despesas_agregadas
GROUP BY uf
ORDER BY total_uf DESC
LIMIT 5;

-- Query 3: operadoras com despesas acima da média geral em >= 2 dos 3 trimestres
-- Estratégia: considerar apenas operadoras com dados nos 3 trimestres analisados.
WITH media_geral AS (
    SELECT AVG(valor_despesas) AS media
    FROM despesas_consolidadas
),
quarters AS (
    SELECT DISTINCT ano, trimestre
    FROM despesas_consolidadas
),
por_trimestre AS (
    SELECT
        COALESCE(cnpj, razao_social) AS op_key,
        ano,
        trimestre,
        SUM(valor_despesas) AS total
    FROM despesas_consolidadas
    GROUP BY COALESCE(cnpj, razao_social), ano, trimestre
),
completo AS (
    SELECT p.*
    FROM por_trimestre p
    JOIN quarters q USING (ano, trimestre)
),
completo_3 AS (
    SELECT op_key
    FROM completo
    GROUP BY op_key
    HAVING COUNT(*) = 3
),
marcado AS (
    SELECT
        p.*, (p.total > m.media) AS acima_media
    FROM completo p
    JOIN completo_3 c3 ON c3.op_key = p.op_key
    CROSS JOIN media_geral m
),
contagem AS (
    SELECT op_key, COUNT(*) FILTER (WHERE acima_media) AS qtd_acima
    FROM marcado
    GROUP BY op_key
)
SELECT COUNT(*) AS operadoras_acima_media_em_2_trimestres
FROM contagem
WHERE qtd_acima >= 2;

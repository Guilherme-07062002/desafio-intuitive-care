-- Etapa 3 - Importação (PostgreSQL > 10)
-- Ajuste os caminhos locais dos CSVs antes de executar.

SET search_path TO intuitive_care;

-- Limpar staging
TRUNCATE stg_consolidado_despesas;
TRUNCATE stg_despesas_agregadas;
TRUNCATE stg_operadoras_cadastro;

-- 1) Importar CSVs (UTF-8)
-- Consolidado (etapa 1.3)
COPY stg_consolidado_despesas (cnpj, razao_social, trimestre, ano, valor_despesas)
FROM '/abs/path/1-integracao-api/data/normalized/consolidado_despesas.csv'
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');

-- Agregado (etapa 2.3)
COPY stg_despesas_agregadas (razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas)
FROM '/abs/path/2-transformacao-validacao/data/output/despesas_agregadas.csv'
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');

-- Cadastro (etapa 2.2) - arquivo CSV baixado da ANS
COPY stg_operadoras_cadastro (cnpj, registro_ans, modalidade, uf)
FROM '/abs/path/operadoras_ativas.csv'
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');

-- 2) Tratar inconsistências e carregar tabelas finais

-- Operadoras: cnpj obrigatório, uf válida opcional
INSERT INTO rejeitados_operadoras (motivo, cnpj, registro_ans, modalidade, uf)
SELECT
    CASE
        WHEN cnpj IS NULL OR regexp_replace(cnpj, '\\D', '', 'g') = '' THEN 'CNPJ_AUSENTE'
        WHEN length(regexp_replace(cnpj, '\\D', '', 'g')) <> 14 THEN 'CNPJ_INVALIDO'
        ELSE 'OUTRO'
    END,
    cnpj, registro_ans, modalidade, uf
FROM stg_operadoras_cadastro
WHERE cnpj IS NULL OR length(regexp_replace(cnpj, '\\D', '', 'g')) <> 14;

INSERT INTO operadoras_cadastro (cnpj, registro_ans, modalidade, uf)
SELECT DISTINCT ON (cnpj)
    regexp_replace(cnpj, '\\D', '', 'g') AS cnpj,
    NULLIF(registro_ans, ''),
    NULLIF(modalidade, ''),
    CASE WHEN uf ~ '^[A-Za-z]{2}$' THEN UPPER(uf) ELSE NULL END AS uf
FROM stg_operadoras_cadastro
WHERE cnpj IS NOT NULL
  AND length(regexp_replace(cnpj, '\\D', '', 'g')) = 14
ORDER BY cnpj;

-- Consolidado: razao_social obrigatória e valores numéricos
INSERT INTO rejeitados_consolidadas (motivo, cnpj, razao_social, trimestre, ano, valor_despesas)
SELECT
    CASE
        WHEN razao_social IS NULL OR trim(razao_social) = '' THEN 'RAZAO_SOCIAL_VAZIA'
        WHEN trimestre !~ '^\\d+$' OR ano !~ '^\\d+$' THEN 'TRIMESTRE_OU_ANO_INVALIDO'
        WHEN valor_despesas !~ '^[-]?\\d+(\\.\\d+)?$' AND valor_despesas !~ '^[-]?\\d+(,\\d+)?$'
            THEN 'VALOR_NAO_NUMERICO'
        ELSE 'OUTRO'
    END,
    cnpj, razao_social, trimestre, ano, valor_despesas
FROM stg_consolidado_despesas
WHERE razao_social IS NULL
   OR trim(razao_social) = ''
   OR trimestre !~ '^\\d+$'
   OR ano !~ '^\\d+$'
   OR (valor_despesas !~ '^[-]?\\d+(\\.\\d+)?$' AND valor_despesas !~ '^[-]?\\d+(,\\d+)?$');

INSERT INTO despesas_consolidadas (cnpj, razao_social, trimestre, ano, valor_despesas)
SELECT
    NULLIF(regexp_replace(cnpj, '\\D', '', 'g'), ''),
    trim(razao_social),
    CAST(trimestre AS SMALLINT),
    CAST(ano AS SMALLINT),
    CAST(replace(valor_despesas, ',', '.') AS NUMERIC(18,2))
FROM stg_consolidado_despesas
WHERE razao_social IS NOT NULL
  AND trim(razao_social) <> ''
  AND trimestre ~ '^\\d+$'
  AND ano ~ '^\\d+$'
  AND (valor_despesas ~ '^[-]?\\d+(\\.\\d+)?$' OR valor_despesas ~ '^[-]?\\d+(,\\d+)?$');

-- Agregadas: valores numéricos
INSERT INTO rejeitados_agregadas (motivo, razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas)
SELECT
    CASE
        WHEN razao_social IS NULL OR trim(razao_social) = '' THEN 'RAZAO_SOCIAL_VAZIA'
        WHEN total_despesas !~ '^[-]?\\d+(\\.\\d+)?$' AND total_despesas !~ '^[-]?\\d+(,\\d+)?$'
            THEN 'TOTAL_NAO_NUMERICO'
        ELSE 'OUTRO'
    END,
    razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas
FROM stg_despesas_agregadas
WHERE razao_social IS NULL
   OR trim(razao_social) = ''
   OR (total_despesas !~ '^[-]?\\d+(\\.\\d+)?$' AND total_despesas !~ '^[-]?\\d+(,\\d+)?$');

INSERT INTO despesas_agregadas (razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas)
SELECT
    trim(razao_social),
    CASE WHEN uf ~ '^[A-Za-z]{2}$' THEN UPPER(uf) ELSE NULL END AS uf,
    CAST(replace(total_despesas, ',', '.') AS NUMERIC(18,2)),
    CAST(replace(media_despesas_trimestre, ',', '.') AS NUMERIC(18,2)),
    CAST(replace(desvio_padrao_despesas, ',', '.') AS NUMERIC(18,2))
FROM stg_despesas_agregadas
WHERE razao_social IS NOT NULL
  AND trim(razao_social) <> ''
  AND (total_despesas ~ '^[-]?\\d+(\\.\\d+)?$' OR total_despesas ~ '^[-]?\\d+(,\\d+)?$');

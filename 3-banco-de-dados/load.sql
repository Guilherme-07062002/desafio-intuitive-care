-- Etapa 3 - Importação (PostgreSQL > 10)
-- Ajuste os caminhos locais dos CSVs antes de executar.

SET search_path TO intuitive_care;

-- Limpar staging
TRUNCATE intuitive_care.stg_consolidado_despesas;
TRUNCATE intuitive_care.stg_despesas_agregadas;
TRUNCATE intuitive_care.stg_operadoras_cadastro;

-- Limpar tabelas finais (idempotência)
TRUNCATE intuitive_care.despesas_consolidadas;
TRUNCATE intuitive_care.despesas_agregadas;
TRUNCATE intuitive_care.operadoras_cadastro;
TRUNCATE intuitive_care.rejeitados_consolidadas;
TRUNCATE intuitive_care.rejeitados_agregadas;
TRUNCATE intuitive_care.rejeitados_operadoras;

-- 1) Importar CSVs (UTF-8)
-- Consolidado (etapa 1.3)
COPY intuitive_care.stg_consolidado_despesas (cnpj, razao_social, trimestre, ano, valor_despesas)
FROM '/abs/path/1-integracao-api/data/normalized/consolidado_despesas.csv'
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');

-- Agregado (etapa 2.3)
COPY intuitive_care.stg_despesas_agregadas (razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas)
FROM '/abs/path/2-transformacao-validacao/data/output/despesas_agregadas.csv'
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');

-- Cadastro (etapa 2.2) - arquivo CSV baixado da ANS
COPY intuitive_care.stg_operadoras_cadastro (
    registro_ans,
    cnpj,
    razao_social,
    nome_fantasia,
    modalidade,
    logradouro,
    numero,
    complemento,
    bairro,
    cidade,
    uf,
    cep,
    ddd,
    telefone,
    fax,
    email,
    representante,
    cargo_representante,
    regiao_comercializacao,
    data_registro_ans
)
FROM '/abs/path/operadoras_ativas.csv'
WITH (FORMAT csv, HEADER true, ENCODING 'UTF8', DELIMITER ';');

-- 2) Tratar inconsistências e carregar tabelas finais

-- Operadoras: cnpj obrigatório, uf válida opcional
INSERT INTO intuitive_care.rejeitados_operadoras (motivo, cnpj, registro_ans, modalidade, uf)
SELECT
    CASE
        WHEN cnpj IS NULL OR regexp_replace(cnpj, '\\D', '', 'g') = '' THEN 'CNPJ_AUSENTE'
        WHEN length(regexp_replace(cnpj, '\\D', '', 'g')) <> 14 THEN 'CNPJ_INVALIDO'
        ELSE 'OUTRO'
    END,
    cnpj, registro_ans, modalidade, uf
FROM intuitive_care.stg_operadoras_cadastro
WHERE cnpj IS NULL OR length(regexp_replace(cnpj, '\\D', '', 'g')) <> 14;

INSERT INTO intuitive_care.operadoras_cadastro (cnpj, registro_ans, modalidade, uf)
SELECT DISTINCT ON (cnpj)
    regexp_replace(cnpj, '\\D', '', 'g') AS cnpj,
    NULLIF(registro_ans, ''),
    NULLIF(modalidade, ''),
    CASE WHEN uf ~ '^[A-Za-z]{2}$' THEN UPPER(uf) ELSE NULL END AS uf
FROM intuitive_care.stg_operadoras_cadastro
WHERE cnpj IS NOT NULL
  AND length(regexp_replace(cnpj, '\\D', '', 'g')) = 14
ORDER BY cnpj;

-- Consolidado: razao_social obrigatória e valores numéricos
INSERT INTO intuitive_care.rejeitados_consolidadas (motivo, cnpj, razao_social, trimestre, ano, valor_despesas)
SELECT
    CASE
        WHEN razao_social IS NULL OR trim(razao_social) = '' THEN 'RAZAO_SOCIAL_VAZIA'
        WHEN regexp_replace(trimestre, '\\D', '', 'g') = '' OR regexp_replace(ano, '\\D', '', 'g') = '' THEN 'TRIMESTRE_OU_ANO_INVALIDO'
        WHEN regexp_replace(valor_despesas, '[^0-9,\\.-]', '', 'g') = ''
            THEN 'VALOR_NAO_NUMERICO'
        ELSE 'OUTRO'
    END,
    cnpj, razao_social, trimestre, ano, valor_despesas
FROM intuitive_care.stg_consolidado_despesas
WHERE razao_social IS NULL
   OR trim(razao_social) = ''
    OR regexp_replace(trimestre, '\\D', '', 'g') = ''
    OR regexp_replace(ano, '\\D', '', 'g') = ''
    OR regexp_replace(valor_despesas, '[^0-9,\\.-]', '', 'g') = '';

INSERT INTO intuitive_care.despesas_consolidadas (cnpj, razao_social, trimestre, ano, valor_despesas)
SELECT
    NULLIF(regexp_replace(cnpj, '\\D', '', 'g'), ''),
    trim(razao_social),
    CAST(regexp_replace(trimestre, '\\D', '', 'g') AS SMALLINT),
    CAST(regexp_replace(ano, '\\D', '', 'g') AS SMALLINT),
    CAST(replace(regexp_replace(valor_despesas, '[^0-9,\\.-]', '', 'g'), ',', '.') AS NUMERIC(18,2))
FROM intuitive_care.stg_consolidado_despesas
WHERE razao_social IS NOT NULL
  AND trim(razao_social) <> ''
    AND regexp_replace(trimestre, '\\D', '', 'g') <> ''
    AND regexp_replace(ano, '\\D', '', 'g') <> ''
    AND regexp_replace(valor_despesas, '[^0-9,\\.-]', '', 'g') <> '';

-- Agregadas: valores numéricos
INSERT INTO intuitive_care.rejeitados_agregadas (motivo, razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas)
SELECT
    CASE
        WHEN razao_social IS NULL OR trim(razao_social) = '' THEN 'RAZAO_SOCIAL_VAZIA'
        WHEN regexp_replace(total_despesas, '[^0-9,\\.-]', '', 'g') = ''
            THEN 'TOTAL_NAO_NUMERICO'
        ELSE 'OUTRO'
    END,
    razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas
FROM intuitive_care.stg_despesas_agregadas
WHERE razao_social IS NULL
   OR trim(razao_social) = ''
    OR regexp_replace(total_despesas, '[^0-9,\\.-]', '', 'g') = '';

INSERT INTO intuitive_care.despesas_agregadas (razao_social, uf, total_despesas, media_despesas_trimestre, desvio_padrao_despesas)
SELECT
    trim(razao_social),
    CASE WHEN uf ~ '^[A-Za-z]{2}$' THEN UPPER(uf) ELSE NULL END AS uf,
    CAST(replace(regexp_replace(total_despesas, '[^0-9,\\.-]', '', 'g'), ',', '.') AS NUMERIC(18,2)),
    CAST(replace(regexp_replace(media_despesas_trimestre, '[^0-9,\\.-]', '', 'g'), ',', '.') AS NUMERIC(18,2)),
    CAST(replace(regexp_replace(desvio_padrao_despesas, '[^0-9,\\.-]', '', 'g'), ',', '.') AS NUMERIC(18,2))
FROM intuitive_care.stg_despesas_agregadas
WHERE razao_social IS NOT NULL
  AND trim(razao_social) <> ''
    AND regexp_replace(total_despesas, '[^0-9,\\.-]', '', 'g') <> '';

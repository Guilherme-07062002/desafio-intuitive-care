-- Etapa 3 - Banco de Dados (PostgreSQL > 10)
-- Escolha: modelo NORMALIZADO (tabelas separadas)

CREATE SCHEMA IF NOT EXISTS intuitive_care;
SET search_path TO intuitive_care;

-- =========================
-- TABELAS FINAIS (NORMALIZADAS)
-- =========================

CREATE TABLE IF NOT EXISTS operadoras_cadastro (
    id BIGSERIAL PRIMARY KEY,
    cnpj VARCHAR(14),
    registro_ans VARCHAR(20),
    modalidade TEXT,
    uf CHAR(2),
    CONSTRAINT operadoras_cnpj_uk UNIQUE (cnpj),
    CONSTRAINT operadoras_uf_ck CHECK (uf IS NULL OR uf ~ '^[A-Z]{2}$')
);

CREATE TABLE IF NOT EXISTS despesas_consolidadas (
    id BIGSERIAL PRIMARY KEY,
    cnpj VARCHAR(14),
    razao_social TEXT NOT NULL,
    trimestre SMALLINT NOT NULL,
    ano SMALLINT NOT NULL,
    valor_despesas NUMERIC(18,2) NOT NULL,
    CONSTRAINT despesas_tri_ck CHECK (trimestre BETWEEN 1 AND 4),
    CONSTRAINT despesas_ano_ck CHECK (ano BETWEEN 2000 AND 2100)
);

CREATE INDEX IF NOT EXISTS despesas_consolidadas_idx1
    ON despesas_consolidadas (cnpj, ano, trimestre);

CREATE INDEX IF NOT EXISTS despesas_consolidadas_idx2
    ON despesas_consolidadas (razao_social);

CREATE TABLE IF NOT EXISTS despesas_agregadas (
    id BIGSERIAL PRIMARY KEY,
    razao_social TEXT NOT NULL,
    uf CHAR(2),
    total_despesas NUMERIC(18,2) NOT NULL,
    media_despesas_trimestre NUMERIC(18,2) NOT NULL,
    desvio_padrao_despesas NUMERIC(18,2) NOT NULL
);

CREATE INDEX IF NOT EXISTS despesas_agregadas_idx1
    ON despesas_agregadas (uf, total_despesas DESC);

-- =========================
-- TABELAS DE STAGING (IMPORTAÇÃO)
-- =========================

CREATE TABLE IF NOT EXISTS stg_consolidado_despesas (
    cnpj TEXT,
    razao_social TEXT,
    trimestre TEXT,
    ano TEXT,
    valor_despesas TEXT
);

CREATE TABLE IF NOT EXISTS stg_despesas_agregadas (
    razao_social TEXT,
    uf TEXT,
    total_despesas TEXT,
    media_despesas_trimestre TEXT,
    desvio_padrao_despesas TEXT
);

CREATE TABLE IF NOT EXISTS stg_operadoras_cadastro (
    registro_ans TEXT,
    cnpj TEXT,
    razao_social TEXT,
    nome_fantasia TEXT,
    modalidade TEXT,
    logradouro TEXT,
    numero TEXT,
    complemento TEXT,
    bairro TEXT,
    cidade TEXT,
    uf TEXT,
    cep TEXT,
    ddd TEXT,
    telefone TEXT,
    fax TEXT,
    email TEXT,
    representante TEXT,
    cargo_representante TEXT,
    regiao_comercializacao TEXT,
    data_registro_ans TEXT
);

-- Rejeitados para auditoria
CREATE TABLE IF NOT EXISTS rejeitados_consolidadas (
    motivo TEXT,
    cnpj TEXT,
    razao_social TEXT,
    trimestre TEXT,
    ano TEXT,
    valor_despesas TEXT
);

CREATE TABLE IF NOT EXISTS rejeitados_agregadas (
    motivo TEXT,
    razao_social TEXT,
    uf TEXT,
    total_despesas TEXT,
    media_despesas_trimestre TEXT,
    desvio_padrao_despesas TEXT
);

CREATE TABLE IF NOT EXISTS rejeitados_operadoras (
    motivo TEXT,
    cnpj TEXT,
    registro_ans TEXT,
    modalidade TEXT,
    uf TEXT
);

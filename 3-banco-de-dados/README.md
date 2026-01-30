# Banco de Dados e Análise (Etapa 3)

Implementação em **PostgreSQL > 10** com scripts SQL para criação de tabelas, importação e análises.

## Arquivos
- `schema.sql`: DDL das tabelas finais e de staging
- `load.sql`: importação dos CSVs e tratamento de inconsistências
- `load_docker.sql`: importação usando paths de /workspace (Docker)
- `analytics.sql`: queries analíticas solicitadas

## Trade-offs (documentação)

### Normalização
**Escolha:** Tabelas **normalizadas** (`despesas_consolidadas`, `operadoras_cadastro`, `despesas_agregadas`).
- **Prós:** menor redundância, melhor manutenção e facilidade para atualizações parciais.
- **Contras:** queries analíticas podem exigir joins.

### Tipos de dados
- **Valores monetários:** `NUMERIC(18,2)` para precisão decimal.
- **Datas/Períodos:** `ano` e `trimestre` como `SMALLINT` (não há datas completas no CSV).

### Importação e inconsistências
Estratégia: carregar CSVs em tabelas **staging** (TEXT), validar e inserir nas tabelas finais.
- **NULL em campos obrigatórios:** movidos para tabelas `rejeitados_*`.
- **Strings em campos numéricos:** rejeitadas.
- **Formatos numéricos com vírgula/ponto:** convertidos com `replace`.

### Join cadastro x consolidado
O cadastro é carregado e **deduplicado por CNPJ** (primeira ocorrência). Registros sem match ficam com colunas nulas no join (na etapa 2).

### Ordenação (etapa 2.3)
Ordenação em memória no pandas (adequado ao volume atual). Para volumes grandes, considerar sort externo.

## Como executar

> **Atalho (recomendado):** para gerar os CSVs e subir a interface automaticamente, use o script principal na raiz:
>
> **Windows**
> `powershell -ExecutionPolicy Bypass -File run_all.ps1`
>
> **Linux/macOS**
> `chmod +x run_all.sh && ./run_all.sh`

1) Execute `schema.sql`
2) Ajuste os caminhos dos CSVs em `load.sql` e execute
3) Execute `analytics.sql`

## Docker (opcional)

Há um `docker-compose.yml` na raiz que sobe um PostgreSQL já inicializado com o schema.

Fluxo sugerido:
1) Subir o container
2) O load e as queries analíticas são executados automaticamente na primeira subida (arquivos em `3-banco-de-dados/init/`).
3) Se precisar reexecutar manualmente, use `load_docker.sql` e depois `analytics.sql`.

Observação: o cadastro de operadoras é esperado em
`/workspace/2-transformacao-validacao/data/input/Relatorio_cadop.csv`.
Se o arquivo tiver outro nome, ajuste o path no `load_docker.sql`.

## Observações das queries

**Query 1:** considera apenas operadoras com dados no primeiro e no último trimestre analisado (evita distorções por ausência de dados).

**Query 2:** usa `despesas_agregadas` para total por UF e média por operadora.

**Query 3:** considera apenas operadoras com dados nos 3 trimestres analisados; compara a soma por operadora/trimestre com a média geral global e conta quem ficou acima em pelo menos 2 trimestres.

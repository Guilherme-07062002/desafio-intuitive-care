# Teste Intuitive Care – Estágio

Este repositório contém a implementação das etapas **1**, **2** e **3** do teste em Python.

## Requisitos atendidos
- Python (3.10+) para integração com a API pública.
- Download dos 3 últimos trimestres, extração e processamento incremental.
- Normalização de dados de Despesas com Eventos/Sinistros.
- Consolidação e geração de consolidado.
- Registro de inconsistências.
- Validação, enriquecimento e agregação da etapa 2.

## Como executar

## Execução completa (recomendado)

Para rodar **todas as etapas** e iniciar **backend + frontend** automaticamente no Windows, use o script principal:

```powershell
powershell -ExecutionPolicy Bypass -File run_all.ps1
```

No Linux/macOS:

```bash
chmod +x run_all.sh
./run_all.sh
```

Ao final, abra `http://localhost:5173`.

### Exemplo de configuração (opcional)

Para melhorar a identificação de despesas por códigos contábeis, você pode configurar os prefixos:

**Windows (PowerShell)**
`$env:SINISTRO_CODE_PREFIXES="411,412,413"`

**Linux/macOS**
`export SINISTRO_CODE_PREFIXES="411,412,413"`

- Etapas 1.1–1.3: veja [1-integracao-api/README.md](1-integracao-api/README.md)
- Etapa 2: veja [2-transformacao-validacao/README.md](2-transformacao-validacao/README.md)
- Etapa 3: veja [3-banco-de-dados/README.md](3-banco-de-dados/README.md)
- Etapa 4: veja [4-interface-e-api/README.md](4-interface-e-api/README.md)

## Docker (opcional)

Há um `docker-compose.yml` na raiz para subir PostgreSQL e inicializar o schema e a carga da etapa 3 automaticamente.
Detalhes em [3-banco-de-dados/README.md](3-banco-de-dados/README.md).

## Saídas geradas
- 1-integracao-api/data/normalized/despesas_sinistros.csv
- 1-integracao-api/data/normalized/consolidado_despesas.csv
- 1-integracao-api/data/normalized/consolidado_despesas.zip
- 1-integracao-api/data/normalized/consolidado_despesas_issues.csv
- 2-transformacao-validacao/data/output/consolidado_enriquecido.csv
- 2-transformacao-validacao/data/output/despesas_agregadas.csv
- 3-banco-de-dados/schema.sql
- 3-banco-de-dados/load.sql
- 3-banco-de-dados/analytics.sql

## Empacotamento final

Para cumprir o requisito de compactar todos os arquivos em um único ZIP nomeado como `Teste_{seu_nome}.zip`, use o script na raiz:

1) Gere todos os arquivos das etapas 1, 2 e 3.
2) Execute o empacotamento:

```bash
python package_test.py --nome SeuNome
```

O ZIP será criado na raiz do projeto. O script ignora apenas pastas de ambiente e cache (`.venv`, `.git`, `__pycache__`).

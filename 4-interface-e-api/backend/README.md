# API (FastAPI)

## Como executar

```bash
# dentro da pasta 4-interface-e-api/backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Variáveis de ambiente (opcionais)
- `CONSOLIDADO_CSV` (padrão: `../1-integracao-api/data/normalized/consolidado_despesas.csv`)
- `OPERADORAS_CSV` (padrão: `../2-transformacao-validacao/data/input/Relatorio_cadop.csv`)
- `AGREGADAS_CSV` (padrão: `../2-transformacao-validacao/data/output/despesas_agregadas.csv`)
- `CACHE_TTL_SECONDS` (padrão: `600`)

## Endpoints
- `GET /api/operadoras?page=1&limit=20&q=...`
- `GET /api/operadoras/{cnpj}`
- `GET /api/operadoras/{cnpj}/despesas`
- `GET /api/estatisticas`

## Trade-offs (backend)
- **Framework:** FastAPI. Simples para APIs REST, validação nativa e ótima performance assíncrona.
- **Paginação:** offset-based (page/limit). Adequada ao volume esperado e fácil no frontend.
- **Cache de estatísticas:** cache em memória com TTL de 10 min. Dados mudam pouco e evita recomputação constante.
- **Estrutura de resposta:** dados + metadados (total, page, limit, pages) para facilitar paginação no frontend.

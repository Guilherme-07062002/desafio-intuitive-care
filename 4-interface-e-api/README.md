# Teste 4 – API e Interface Web

> **Atalho (recomendado):** para rodar **todas as etapas** e iniciar **backend + frontend** automaticamente, use o script principal na raiz:
>
> **Windows**
> `powershell -ExecutionPolicy Bypass -File run_all.ps1`
>
> **Linux/macOS**
> `chmod +x run_all.sh && ./run_all.sh`

Este módulo usa os **CSVs gerados nas etapas 1 e 2** como fonte de dados. Se preferir usar banco, basta apontar as variáveis de ambiente para outros arquivos CSV exportados do banco.

## Backend (FastAPI)

```bash
cd 4-interface-e-api/backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

## Frontend (Vue 3 + Vite)

```bash
cd 4-interface-e-api/frontend
npm install
npm run dev
```

A aplicação abrirá em `http://localhost:5173` e a API em `http://localhost:8000`.

## Coleção do Postman

Importe o arquivo:
- `4-interface-e-api/postman_collection.json`

## Trade-offs técnicos (documentação)

### Backend
- **Framework:** FastAPI (performance e tipagem simples; ótima DX para APIs).
- **Paginação:** offset-based (`page/limit`). Mais simples e suficiente para o volume esperado.
- **Cache em /api/estatisticas:** cache em memória com TTL de 10 minutos, reduz custo de agregações.
- **Resposta com metadados:** `{ data, total, page, limit, pages }` para simplificar paginação no frontend.

### Frontend
- **Busca/filtro:** servidor (query param `q`). Evita carregar tudo no cliente.
- **Gerenciamento de estado:** composables simples locais (estado por componente) por baixa complexidade.
- **Performance da tabela:** paginação server-side evita renderização excessiva.
- **Erros e loading:** mensagens específicas por contexto e loading por seção; estado vazio com mensagem clara.

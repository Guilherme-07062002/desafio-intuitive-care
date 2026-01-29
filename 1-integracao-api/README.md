# Integração ANS – Etapa 1.2

Este módulo baixa os últimos trimestres disponíveis no diretório de Demonstrações Contábeis da ANS, extrai os ZIPs, identifica arquivos com dados de Despesas com Eventos/Sinistros (por nome e por conteúdo), e normaliza os dados para um CSV único.

## Como rodar

1) Preparar ambiente:

```bash
# Criar e ativar venv local
python -m venv .venv
1-integracao-api\.venv\Scripts\Activate

# Instalar dependências
pip install -r requirements.txt
```

2) Executar o pipeline:

```bash
python main.py
```

Arquivos gerados em `1-integracao-api/data/`:
- `1-integracao-api/data/raw/<ano>-<T>/...zip`: ZIPs baixados
- `1-integracao-api/data/extract/<ano>-<T>/...`: conteúdo extraído
- `1-integracao-api/data/normalized/despesas_sinistros.csv`: dados normalizados consolidados

## Configuração

Variáveis de ambiente opcionais:
- `HTTP_TIMEOUT` (padrão 10)
- `HTTP_VERIFY` (true/false, padrão false)
- `HTTP_RETRIES` (padrão 3)
- `HTTP_BACKOFF` (padrão 0.5)
- `HTTP_USER_AGENT` (padrão `intuitive-care-bot/1.0 (+requests)`)
- `DEBUG_LOG` (true/false): imprime amostras e colunas quando não há correspondência

## Estratégia de identificação

A identificação ocorre em duas camadas:
1. Nome do arquivo: palavras-chave no nome ("despesa(s)", "evento(s)", "sinistro(s)").
2. Conteúdo/tabular: se o nome não corresponder, abrimos os arquivos tabulares (CSV/TXT/XLSX) e filtramos as LINHAS cujo texto contenha as palavras-chave em qualquer coluna textual.

Isso captura casos onde o arquivo é genérico (ex.: `3T2025.csv`), mas a coluna `DESCRICAO` contém itens como "DESPESAS COM EVENTOS/SINISTROS".

Se você souber códigos contábeis de referência (ex.: prefixos de `CD_CONTA_CONTABIL` que identifiquem sinistros), adicione-os facilmente na função `_filter_rows_by_keywords` para filtrar por código além de palavras.

## Normalização

A saída normalizada contém as colunas:
- `ano`, `trimestre`: extraídos da URL do ZIP
- `registro_ans` (se existir)
- `descricao` (mapeada de `DESCRICAO`/`CONTA`/`ITEM`)
- `valor` (primeira coluna de valor: `VALOR`, `VL`, `DESPESA`, `TOTAL`, ou primeira numérica)
- `competencia` (se existir)
- `arquivo`: nome do arquivo de origem

Heurísticas resilientes foram usadas para lidar com variações de nomes/acentos e formatação de números (vírgula/ponto).

## Trade-off técnico

- Escolha: processamento incremental (file-by-file, em chunks para CSV/TXT) vs. carregar tudo na memória.
- Decisão: processamento incremental.
- Justificativa:
  - Volumes de dados potencialmente grandes; evita picos de memória.
  - Uso de `chunksize` em CSV/TXT e escrita incremental em `despesas_sinistros.csv`.
  - Falhas por arquivo não interrompem o pipeline completo, com logs por trimestre.

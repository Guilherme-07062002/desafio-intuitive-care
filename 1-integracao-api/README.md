# Integração ANS – Etapas 1.2 e 1.3

Este módulo baixa os últimos trimestres disponíveis no diretório de Demonstrações Contábeis da ANS, extrai os ZIPs, identifica arquivos com dados de Despesas com Eventos/Sinistros (por nome e por conteúdo), normaliza e consolida resultados, e gera o ZIP final do consolidado com checagens de inconsistência.

## Como rodar

> **Atalho (recomendado):** você pode executar **todas as etapas** usando o script principal na raiz do projeto:
>
> **Windows**
> `powershell -ExecutionPolicy Bypass -File run_all.ps1`
>
> **Linux/macOS**
> `chmod +x run_all.sh && ./run_all.sh`

1) Preparar ambiente (dentro da pasta `1-integracao-api/`):

```bash
# Criar e ativar venv local
python -m venv .venv
.\.venv\Scripts\Activate

# Instalar dependências
pip install -r requirements.txt
```

2) Executar o pipeline (a partir de `1-integracao-api/`):

```bash
python main.py
```

Arquivos gerados em `data/` (dentro desta pasta):
- `data/raw/<ano>-<T>/...zip`: ZIPs baixados
- `data/extract/<ano>-<T>/...`: conteúdo extraído
- `data/normalized/despesas_sinistros.csv`: dados normalizados consolidados (1.2)
- `data/normalized/consolidado_despesas.csv`: consolidado (CNPJ, RazaoSocial, Trimestre, Ano, ValorDespesas) (1.3)
- `data/normalized/consolidado_despesas.zip`: ZIP do consolidado (1.3)
- `data/normalized/consolidado_despesas_issues.csv`: inconsistências encontradas (1.3)

## Configuração

Variáveis de ambiente opcionais:
- `HTTP_TIMEOUT` (padrão 10)
- `HTTP_VERIFY` (true/false, padrão false)
- `HTTP_RETRIES` (padrão 3)
- `HTTP_BACKOFF` (padrão 0.5)
- `HTTP_USER_AGENT` (padrão `intuitive-care-bot/1.0 (+requests)`)
- `DEBUG_LOG` (true/false): imprime amostras e colunas quando não há correspondência
- `SINISTRO_CODE_PREFIXES`: prefixos de códigos contábeis para classificar eventos/sinistros (ex.: `411,412,413`)
 - `OPERADORAS_CSV_URL`: URL de um CSV com cadastro de operadoras (deve conter `Registro ANS`, `CNPJ`, `Razão Social` ou equivalentes)
 - `OPERADORAS_CSV_PATH`: caminho local para o mesmo CSV (caso não use URL)

Se nenhuma variável for fornecida, o sistema usa automaticamente o cadastro padrão da ANS (operadoras ativas + canceladas).

## Estratégia de identificação

A identificação ocorre em duas camadas:
1. Nome do arquivo: palavras-chave no nome ("despesa(s)", "evento(s)", "sinistro(s)").
2. Conteúdo/tabular: se o nome não corresponder, abrimos os arquivos tabulares (CSV/TXT/XLSX) e filtramos as LINHAS cujo texto contenha as palavras-chave em qualquer coluna textual.

Isso captura casos onde o arquivo é genérico (ex.: `3T2025.csv`), mas a coluna `DESCRICAO` contém itens como "DESPESAS COM EVENTOS/SINISTROS".

Se você souber códigos contábeis de referência (ex.: prefixos de `CD_CONTA_CONTABIL` que identifiquem sinistros), adicione-os facilmente na função `_filter_rows_by_keywords` para filtrar por código além de palavras.

## Resiliência a múltiplos arquivos por trimestre

- A coleta dos últimos 3 trimestres retorna **todos os arquivos ZIP** associados a cada trimestre, mesmo quando:
  - os ZIPs estão diretamente no diretório do ano (ex.: `2025/1T2025.zip`), ou
  - há pastas de trimestre (ex.: `2025/1T2025/`) com múltiplos ZIPs internos.
- Isso garante aderência ao requisito de “múltiplos arquivos/estruturas diferentes”.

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

  ## Consolidação e análise (1.3)

  - Consolidamos os 3 trimestres somando `valor` por (`CNPJ`, `RazaoSocial`, `Ano`, `Trimestre`) e gravando em `consolidado_despesas.csv`. O ZIP `consolidado_despesas.zip` contém o CSV final.
  - `CNPJ` e `RazaoSocial` são obtidos por join do `registro_ans` com um cadastro de operadoras fornecido via `OPERADORAS_CSV_URL` ou `OPERADORAS_CSV_PATH`. Se indisponível, os campos permanecem vazios e isso é sinalizado em logs.

  Tratamento de inconsistências (registrado em `consolidado_despesas_issues.csv`):
  - CNPJ com múltiplas razões sociais: mantemos a razão social mais frequente para o CNPJ e marcamos ocorrência (`CNPJ_MULTIPLAS_RAZOES`).
  - Valores zerados/negativos: mantemos no consolidado (podem ser estornos/ajustes) e marcamos (`VALOR_NAO_POSITIVO`).
  - Competência inconsistente: quando `competencia` indica mês/ano incompatíveis com (`Ano`,`Trimestre`), marcamos (`COMPETENCIA_INCONSISTENTE`). O consolidado usa (`Ano`,`Trimestre`) extraídos da origem e considerados fonte de verdade.

  Observação: se houver regras/códigos contábeis oficiais para identificar “Despesas com Eventos/Sinistros”, recomenda-se incluí-los no filtro para elevar a precisão.

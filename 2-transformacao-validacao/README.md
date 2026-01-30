# Transformação e Validação (Etapa 2)

Este módulo executa validações, enriquecimento e agregações a partir do `consolidado_despesas.csv` gerado na etapa 1.

## Como executar

> **Atalho (recomendado):** você pode executar **todas as etapas** usando o script principal na raiz do projeto:
>
> **Windows**
> `powershell -ExecutionPolicy Bypass -File run_all.ps1`
>
> **Linux/macOS**
> `chmod +x run_all.sh && ./run_all.sh`

1) Ative o ambiente e instale dependências (se ainda não estiver):

- Use as mesmas dependências da etapa 1 (pandas, requests, beautifulsoup4).

2) Execute:

```bash
python main.py
```

Parâmetros opcionais:
- `--input` para apontar outro consolidado
- `--out-dir` para trocar a pasta de saída
- `--operadoras-url` para passar a URL direta do CSV de operadoras

## Saídas
- `data/output/consolidado_enriquecido.csv`
- `data/output/despesas_agregadas.csv`

## Validações implementadas (2.1)
- `CNPJ` válido (formato e dígitos verificadores)
- `ValorDespesas` positivo
- `RazaoSocial` não vazia

### Trade-off: CNPJ inválido
**Estratégia escolhida:** manter o registro, marcar `cnpj_valido=false` e **tentar o join** usando o CNPJ normalizado (apenas dígitos).
- **Prós:** aumenta o enriquecimento com `UF`, `Modalidade` e `RegistroANS` quando há inconsistências de validação no consolidado.
- **Contras:** pode gerar *matches* incorretos se o CNPJ estiver realmente errado; ainda assim o flag `cnpj_valido` permite auditar.

## Enriquecimento (2.2)
- O CSV de operadoras ativas é baixado do diretório da ANS.
- É feito join por CNPJ e adicionadas as colunas `RegistroANS`, `Modalidade`, `UF`.

### Tratamento de falhas
- **Sem match no cadastro:** mantém o registro e deixa `RegistroANS`, `Modalidade`, `UF` vazios. Na agregação, `UF` vira `SEM_CADASTRO`.
- **CNPJ duplicado no cadastro:** seleciona a combinação mais frequente de (`RegistroANS`, `Modalidade`, `UF`) por CNPJ.

### Trade-off do join
**Estratégia:** carregar o cadastro em memória e deduplicar por frequência.
- **Prós:** simples e rápido para o tamanho atual do cadastro.
- **Contras:** se o cadastro crescer muito, pode exigir processamento incremental.

## Agregação (2.3)
Agrupamento por `RazaoSocial` e `UF`:
- Total de despesas
- Média por trimestre
- Desvio padrão (ddof=0) para variabilidade

### Trade-off de ordenação
**Estratégia:** ordenar em memória via pandas.
- **Prós:** simples e suficiente para o volume atual.
- **Contras:** para volumes muito grandes, seria necessário sort externo.

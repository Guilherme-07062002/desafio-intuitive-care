# Teste Intuitive Care – Estágio

Este repositório contém a implementação do **Teste de Integração com API Pública (1.1–1.3)** em Python.

## Requisitos atendidos
- Python (3.10+) para integração com a API pública.
- Download dos 3 últimos trimestres, extração e processamento incremental.
- Normalização de dados de Despesas com Eventos/Sinistros.
- Consolidação e geração de `consolidado_despesas.csv` e `consolidado_despesas.zip`.
- Registro de inconsistências em `consolidado_despesas_issues.csv`.

## Como executar (Etapas 1.1–1.3)

Siga o passo a passo em [1-integracao-api/README.md](1-integracao-api/README.md).

## Saídas geradas
- `1-integracao-api/data/normalized/despesas_sinistros.csv`
- `1-integracao-api/data/normalized/consolidado_despesas.csv`
- `1-integracao-api/data/normalized/consolidado_despesas.zip`
- `1-integracao-api/data/normalized/consolidado_despesas_issues.csv`

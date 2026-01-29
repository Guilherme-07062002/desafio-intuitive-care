# Teste Intuitive Care – Estágio

Este repositório contém a implementação das etapas **1** e **2** do teste em Python.

## Requisitos atendidos
- Python (3.10+) para integração com a API pública.
- Download dos 3 últimos trimestres, extração e processamento incremental.
- Normalização de dados de Despesas com Eventos/Sinistros.
- Consolidação e geração de consolidado.
- Registro de inconsistências.
- Validação, enriquecimento e agregação da etapa 2.

## Como executar

- Etapas 1.1–1.3: veja [1-integracao-api/README.md](1-integracao-api/README.md)
- Etapa 2: veja [2-transformacao-validacao/README.md](2-transformacao-validacao/README.md)

## Saídas geradas
- 1-integracao-api/data/normalized/despesas_sinistros.csv
- 1-integracao-api/data/normalized/consolidado_despesas.csv
- 1-integracao-api/data/normalized/consolidado_despesas.zip
- 1-integracao-api/data/normalized/consolidado_despesas_issues.csv
- 2-transformacao-validacao/data/output/consolidado_enriquecido.csv
- 2-transformacao-validacao/data/output/despesas_agregadas.csv

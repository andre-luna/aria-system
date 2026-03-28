# ADR 006: Stack de MLOps e Observabilidade (V2)

## Status
Aceito

## Contexto
Na V1 do ARIA, o treinamento do modelo era um processo manual (one-shot) e não havia monitoramento contínuo da performance do modelo em produção ou da saúde da infraestrutura. Para a V2, precisamos evoluir para uma arquitetura "production-grade" que suporte retreinamento automatizado, rastreamento de experimentos, detecção de drift de dados e observabilidade completa do sistema.

## Decisão

Decidimos adotar a seguinte stack para MLOps e Observabilidade na V2:

1. **MLflow para Model Registry e Tracking:**
   - **Por que:** É o padrão da indústria para rastreamento de experimentos. Permite versionar modelos, registrar métricas (F1, Precision, Recall) e gerenciar o ciclo de vida (Staging -> Production).
   - **Integração:** O backend FastAPI carregará o modelo diretamente do MLflow Model Registry ou do artefato versionado.

2. **Apache Airflow para Orquestração:**
   - **Por que:** Precisamos de pipelines agendados e baseados em dependências para qualidade de dados e retreinamento. O Airflow fornece DAGs em Python, retry logic e monitoramento visual.
   - **Pipelines:** Criamos duas DAGs principais: `aria_data_quality_pipeline` (a cada 30 min) e `aria_retraining_pipeline` (diário).

3. **Evidently AI (via custom scripts) para Drift Detection:**
   - **Por que:** O desempenho de modelos de ML degrada com o tempo devido a mudanças na distribuição dos dados (Data Drift). Implementamos testes estatísticos (KS Test) para comparar a distribuição atual com uma baseline histórica.
   - **Ação:** Se o drift ultrapassar um limite (ex: 25% das features), a DAG do Airflow aciona o retreinamento automaticamente.

4. **Prometheus + Grafana para Observabilidade:**
   - **Por que:** Precisamos monitorar a saúde da API (latência, taxa de erros), uso de recursos e métricas de negócio (anomalias detectadas por hora).
   - **Integração:** O FastAPI expõe um endpoint `/metrics` no formato Prometheus. O Grafana consome esses dados para dashboards operacionais em tempo real.

## Consequências

### Positivas
- **Automação:** O ciclo de vida do modelo (treinamento, avaliação, deploy) agora é automatizado.
- **Confiabilidade:** A detecção de drift garante que o modelo não opere com dados obsoletos.
- **Visibilidade:** Dashboards no Grafana e MLflow fornecem visibilidade total sobre o sistema e os modelos.

### Negativas
- **Complexidade de Infraestrutura:** O número de containers no `docker-compose.yml` aumentou significativamente (adicionando MLflow, Prometheus, Grafana, Airflow Webserver, Scheduler, Init).
- **Consumo de Recursos:** Rodar toda essa stack localmente exige mais memória RAM (recomendado 8GB+).

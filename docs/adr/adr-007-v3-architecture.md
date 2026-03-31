# ADR 007: Arquitetura V3 (Streaming, RAG e Kubernetes)

## Status
Aceito

## Contexto
A V2 do ARIA estabeleceu uma base sólida de MLOps, Forecasting e Observabilidade usando TimescaleDB, MLflow e Airflow. No entanto, para atingir o nível máximo de maturidade (enterprise-grade) e resolver problemas complexos de operação industrial, precisamos evoluir em três frentes:
1. **Ingestão em Tempo Real:** A comunicação direta via HTTP (REST) entre o simulador e o backend pode gargalar em cenários de alta volumetria.
2. **Apoio à Decisão:** Operadores precisam de ajuda para interpretar anomalias e manuais técnicos complexos de refrigeração.
3. **Escalabilidade e Deploy:** O Docker Compose é excelente para desenvolvimento, mas ambientes de produção exigem orquestração de containers distribuídos.

## Decisão

Para a V3, decidimos adotar as seguintes tecnologias e padrões arquiteturais:

1. **Apache Kafka para Event Streaming:**
   - **Por que:** Desacopla a ingestão de dados do processamento. O simulador atuará como um *Producer*, enviando leituras para o tópico `sensor_readings`. O backend atuará como um *Consumer*, processando os eventos de forma assíncrona.
   - **Benefício:** Alta resiliência, capacidade de lidar com picos de dados (backpressure) e facilidade para adicionar novos consumidores no futuro.

2. **RAG (Retrieval-Augmented Generation) + LLM:**
   - **Por que:** Para criar um "Copiloto Operacional". Quando uma anomalia ocorre, o operador pode perguntar ao sistema o que fazer.
   - **Stack:** LangChain para orquestração, OpenAI/Anthropic (via API) para geração, e `pgvector` (extensão do PostgreSQL/TimescaleDB) para armazenamento de embeddings de manuais técnicos de chillers de amônia.

3. **Modelos LSTM (Long Short-Term Memory) com PyTorch:**
   - **Por que:** O Prophet (usado na V2) é bom para tendências univariadas, mas chillers possuem dinâmicas multivariadas complexas (ex: relação não-linear entre pressão de sucção e temperatura da água). Redes neurais recorrentes (LSTM) capturam essas dependências temporais multivariadas com maior precisão.

4. **Kubernetes (K8s) e Helm:**
   - **Por que:** Para demonstrar capacidade de deploy em nuvem (AWS EKS, GCP EKS).
   - **Implementação:** Criaremos Helm charts para todos os componentes (Backend, Frontend, Kafka, TimescaleDB, MLflow, etc.), permitindo deploys parametrizados e escalabilidade horizontal.

## Consequências

### Positivas
- **Resiliência:** O Kafka garante que nenhum dado de sensor seja perdido se o backend estiver temporariamente indisponível.
- **Inteligência:** O RAG transforma dados brutos em recomendações acionáveis em linguagem natural.
- **Prontidão para Produção:** Helm charts tornam o projeto "deployable" em qualquer cluster Kubernetes corporativo.

### Negativas
- **Complexidade Operacional:** A curva de aprendizado e a complexidade de manutenção aumentam significativamente com Kafka e Kubernetes.
- **Custo Computacional:** Rodar Kafka (com Zookeeper/KRaft), pgvector e modelos LSTM exige ainda mais recursos de infraestrutura.

# ADR-008 — Kubernetes & Helm Deployment Strategy

**Status:** Accepted  
**Date:** 2026-03-31  
**Author:** André Leardine  
**Deciders:** Platform Engineering Team

---

## Context

With V3, ARIA evolves from a single-host Docker Compose deployment to a
cloud-native, horizontally scalable platform. We need to define the
container orchestration and packaging strategy that:

1. Supports zero-downtime deployments
2. Enables horizontal auto-scaling under variable load
3. Provides environment-specific configuration management
4. Integrates with cloud provider managed services (RDS, MSK, EKS)
5. Follows GitOps principles for auditability

## Decision

We adopt **Kubernetes** as the container orchestration platform and **Helm v3**
as the package manager, with the following architectural decisions:

### 1. Helm Chart Structure

A single umbrella chart (`aria-system`) with sub-charts for each service.
Bitnami charts are used as dependencies for commodity services (PostgreSQL,
Kafka, Prometheus, Grafana) to avoid reinventing well-tested configurations.

**Rationale:** Umbrella charts enable atomic upgrades across all services
while maintaining independent versioning. Bitnami charts are battle-tested
and receive regular security patches.

### 2. Auto-Scaling Strategy

- **HPA (Horizontal Pod Autoscaler)** on CPU + Memory for backend and frontend
- **Scale-down stabilization window** of 300s to prevent flapping
- **PodDisruptionBudget** ensures `minAvailable: 1` during cluster maintenance
- **Pod Anti-Affinity** distributes replicas across nodes for fault tolerance

**Rationale:** The ML inference workload has variable latency characteristics.
CPU-based HPA with a 70% threshold provides sufficient headroom for burst
inference requests without over-provisioning.

### 3. Zero-Downtime Deployments

```
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Combined with `terminationGracePeriodSeconds: 30` to allow in-flight requests
to complete before pod termination.

### 4. Secret Management

Secrets are **never** stored in Helm values or Git. In production:
- **AWS**: External Secrets Operator + AWS Secrets Manager
- **GCP**: External Secrets Operator + GCP Secret Manager
- **Self-hosted**: HashiCorp Vault + Vault Agent Injector

The `values.yaml` contains only placeholder references; actual secret
injection happens at deploy time via the CI/CD pipeline.

### 5. Network Policies

Strict ingress/egress rules enforce the principle of least privilege:
- Backend → Database (port 5432)
- Backend → Kafka (port 9092)
- Backend → MLflow (port 5000)
- Frontend → Backend (port 8000)
- Ingress → Frontend + Backend only

### 6. Observability Integration

All pods expose Prometheus metrics via annotations:
```yaml
prometheus.io/scrape: "true"
prometheus.io/port: "8000"
prometheus.io/path: "/metrics"
```

This enables automatic service discovery without manual scrape config updates.

## Alternatives Considered

| Option | Pros | Cons | Decision |
|--------|------|------|----------|
| Docker Swarm | Simple, familiar | Limited ecosystem, no HPA | Rejected |
| Nomad | Lightweight, multi-workload | Smaller community | Rejected |
| Raw Kubernetes manifests | Full control | No templating, hard to manage | Rejected |
| Helm v3 | Industry standard, rich ecosystem | Learning curve | **Accepted** |
| Kustomize | Native kubectl integration | Less reusable than Helm | Considered for overlays |

## Consequences

**Positive:**
- Industry-standard deployment tooling recognized by any DevOps/Platform team
- Enables GitOps workflows (ArgoCD / Flux integration ready)
- Auto-scaling handles production load spikes automatically
- Helm chart serves as living infrastructure documentation

**Negative:**
- Kubernetes adds operational complexity vs. Docker Compose
- Requires a Kubernetes cluster (mitigated by local development using Docker Compose)
- Helm chart maintenance overhead

## Related Decisions

- ADR-001: V1 Architecture
- ADR-005: V2 Architecture
- ADR-007: V3 Architecture

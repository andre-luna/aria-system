# ARIA — Kubernetes Helm Chart Structure (V3)

The entire ARIA platform is packaged as a single Helm umbrella chart (`aria-system`) for deployment on any Kubernetes cluster (EKS, GKE, AKS).

---

## Chart Structure

```
infra/helm/aria-system/
├── Chart.yaml                          # Chart metadata + dependencies
├── values.yaml                         # Default configuration (all overridable)
├── templates/
│   ├── _helpers.tpl                    # Template helpers and named templates
│   ├── NOTES.txt                       # Post-install instructions
│   ├── backend/
│   │   ├── deployment.yaml             # FastAPI backend Deployment
│   │   ├── service.yaml                # ClusterIP Service
│   │   ├── hpa.yaml                    # HorizontalPodAutoscaler (CPU/memory)
│   │   └── configmap.yaml              # Environment configuration
│   ├── frontend/
│   │   ├── deployment.yaml             # React/Nginx frontend Deployment
│   │   └── service.yaml                # LoadBalancer Service
│   ├── ingress/
│   │   └── ingress.yaml                # NGINX Ingress with TLS
│   └── monitoring/
│       ├── servicemonitor.yaml         # Prometheus ServiceMonitor
│       └── prometheusrule.yaml         # Alert rules
└── charts/                             # Dependency charts (auto-downloaded)
    ├── timescaledb/
    ├── kafka/
    └── mlflow/
```

---

## Deploy Commands

```bash
# Add required Helm repos
helm repo add timescale https://charts.timescale.com
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo update

# Install ARIA on a Kubernetes cluster
helm install aria-system ./infra/helm/aria-system \
  --namespace aria \
  --create-namespace \
  --set backend.image.tag=v1.3.0 \
  --set backend.env.OPENAI_API_KEY=$OPENAI_API_KEY \
  --set timescaledb.replicaCount=1 \
  --set kafka.replicaCount=1

# Upgrade to a new version
helm upgrade aria-system ./infra/helm/aria-system \
  --namespace aria \
  --set backend.image.tag=v1.4.0 \
  --atomic \
  --timeout 5m

# Check rollout status
kubectl rollout status deployment/aria-backend -n aria
kubectl get pods -n aria
```

---

## Auto-Scaling Configuration (HPA)

```yaml
# templates/backend/hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: aria-backend-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: aria-backend
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
```

---

## Multi-Site Deployment Pattern

ARIA supports multi-site deployments via Helm values overrides. Each industrial site (plant) can run its own ARIA namespace while sharing a central MLflow registry and Grafana dashboard.

```bash
# Site A — Plant São Paulo
helm install aria-plant-a ./infra/helm/aria-system \
  --namespace aria-plant-a \
  --set global.siteId=plant-a \
  --set global.siteName="São Paulo Plant" \
  --set backend.env.SITE_ID=plant-a

# Site B — Plant Campinas
helm install aria-plant-b ./infra/helm/aria-system \
  --namespace aria-plant-b \
  --set global.siteId=plant-b \
  --set global.siteName="Campinas Plant" \
  --set backend.env.SITE_ID=plant-b

# Central MLflow (shared across sites)
helm install aria-mlflow ./infra/helm/aria-system \
  --namespace aria-central \
  --set deployMode=mlflow-only
```

This pattern enables:
- **Consolidated monitoring** across all sites in a single Grafana dashboard
- **Federated model training** where each site contributes data to a shared model
- **Site-specific anomaly thresholds** via values overrides
- **Independent scaling** per site based on chiller count and data volume

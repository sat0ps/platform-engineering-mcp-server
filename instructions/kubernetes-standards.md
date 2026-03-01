# Kubernetes Deployment Standards

> Instructions for AI agents creating or reviewing Kubernetes manifests.
> Read this file before writing any Kubernetes YAML.

---

## Required Elements for Every Deployment

### 1. Resource Limits (Mandatory)
Every container must have requests AND limits:
```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

### 2. Required Labels (Mandatory)
```yaml
metadata:
  labels:
    app: product-api           # Application name
    team: api-team             # Owning team
    environment: production    # Environment
    version: v2.14.3           # Current version
```

### 3. Health Probes (Mandatory for Deployments)
```yaml
readinessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 15
  periodSeconds: 20
```

### 4. Security Context (Mandatory)
```yaml
securityContext:
  runAsNonRoot: true
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
```

### 5. Image Policy
- Never use `:latest` tag
- Use specific version tags: `cluk.azurecr.io/product-api:v2.14.3`
- Only pull from approved registries: `cluk.azurecr.io`, `ghcr.io/canada-life`

---

## Anti-Vendor-Lock-In Policy

When choosing Kubernetes components, prefer cloud-agnostic solutions:

| Function | ❌ Azure-Native | ✅ Cloud-Agnostic |
|----------|-----------------|-------------------|
| Policy | Azure Policy | **Kyverno** |
| Ingress | Azure App Gateway | **Envoy (Gateway API)** |
| GitOps | Azure DevOps | **ArgoCD** |
| Secrets | Azure Key Vault CSI only | **External Secrets Operator** + Key Vault |
| Service Mesh | Azure-specific | **Istio / Linkerd** (if needed) |

> "The decisions we make for Kubernetes specifically need to be made
> as if it's not just Azure." — Lift and shift must be possible.

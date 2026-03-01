"""
Infrastructure Inventory Query Tool
======================================
Provides a queryable view of the platform infrastructure inventory.
In production, this would aggregate data from Azure Resource Graph,
Kubernetes API, Datadog, and GitHub.
"""

from datetime import datetime, timezone


INVENTORY = {
    "clusters": [
        {
            "name": "prod-uksouth-001",
            "provider": "AKS",
            "region": "uksouth",
            "version": "1.29.2",
            "node_count": 4,
            "environment": "production",
            "status": "running",
            "managed_by": "terraform",
            "gitops": "argocd",
            "cost_monthly_gbp": 1240,
        },
        {
            "name": "staging-uksouth-001",
            "provider": "AKS",
            "region": "uksouth",
            "version": "1.30.0",
            "node_count": 2,
            "environment": "staging",
            "status": "running",
            "managed_by": "terraform",
            "gitops": "argocd",
            "cost_monthly_gbp": 520,
        },
    ],
    "namespaces": [
        {"name": "product-web", "cluster": "prod-uksouth-001", "team": "web-team", "pods": 6, "environment": "production"},
        {"name": "product-api", "cluster": "prod-uksouth-001", "team": "api-team", "pods": 8, "environment": "production"},
        {"name": "platform-observability", "cluster": "prod-uksouth-001", "team": "platform", "pods": 4, "environment": "production"},
        {"name": "platform-ingress", "cluster": "prod-uksouth-001", "team": "platform", "pods": 3, "environment": "production"},
        {"name": "argocd", "cluster": "prod-uksouth-001", "team": "platform", "pods": 5, "environment": "production"},
        {"name": "product-web", "cluster": "staging-uksouth-001", "team": "web-team", "pods": 2, "environment": "staging"},
        {"name": "product-api", "cluster": "staging-uksouth-001", "team": "api-team", "pods": 3, "environment": "staging"},
        {"name": "platform-observability", "cluster": "staging-uksouth-001", "team": "platform", "pods": 2, "environment": "staging"},
    ],
    "services": [
        {"name": "product-web", "type": "frontend", "team": "web-team", "language": "React/Node", "replicas_prod": 6, "replicas_staging": 2},
        {"name": "product-api", "type": "backend", "team": "api-team", "language": "C#/.NET", "replicas_prod": 8, "replicas_staging": 3},
        {"name": "product-auth", "type": "backend", "team": "api-team", "language": "C#/.NET", "replicas_prod": 3, "replicas_staging": 1},
        {"name": "envoy-gateway", "type": "ingress", "team": "platform", "language": "Envoy", "replicas_prod": 3, "replicas_staging": 1},
        {"name": "datadog-agent", "type": "observability", "team": "platform", "language": "Go", "replicas_prod": 4, "replicas_staging": 2},
    ],
    "nodes": [
        {"name": "node-pool-1-abc", "cluster": "prod-uksouth-001", "vm_size": "Standard_D4s_v3", "cpu": 4, "memory_gb": 16, "status": "Ready"},
        {"name": "node-pool-1-def", "cluster": "prod-uksouth-001", "vm_size": "Standard_D4s_v3", "cpu": 4, "memory_gb": 16, "status": "Ready"},
        {"name": "node-pool-1-ghi", "cluster": "prod-uksouth-001", "vm_size": "Standard_D4s_v3", "cpu": 4, "memory_gb": 16, "status": "Ready"},
        {"name": "node-pool-sys-001", "cluster": "prod-uksouth-001", "vm_size": "Standard_D2s_v3", "cpu": 2, "memory_gb": 8, "status": "Ready"},
        {"name": "node-pool-1-xyz", "cluster": "staging-uksouth-001", "vm_size": "Standard_D2s_v3", "cpu": 2, "memory_gb": 8, "status": "Ready"},
        {"name": "node-pool-1-uvw", "cluster": "staging-uksouth-001", "vm_size": "Standard_D2s_v3", "cpu": 2, "memory_gb": 8, "status": "NotReady"},
    ],
}


def _apply_filter(items: list, filter_expr: str) -> list:
    """Apply a simple key=value filter to a list of dicts."""
    if not filter_expr or "=" not in filter_expr:
        return items

    key, _, value = filter_expr.partition("=")
    key = key.strip()
    value = value.strip()

    return [item for item in items if str(item.get(key, "")).lower() == value.lower()]


def query_infrastructure(
    resource_type: str = "summary",
    filter: str = "",
) -> dict:
    """
    Query infrastructure inventory.

    Returns structured data about the platform landscape. Use this
    to understand the current state before making changes.
    """
    now = datetime.now(timezone.utc)

    if resource_type == "summary":
        clusters = INVENTORY["clusters"]
        return {
            "queried_at": now.isoformat(),
            "resource_type": "summary",
            "platform_overview": {
                "total_clusters": len(clusters),
                "total_namespaces": len(INVENTORY["namespaces"]),
                "total_services": len(INVENTORY["services"]),
                "total_nodes": len(INVENTORY["nodes"]),
                "environments": list(set(c["environment"] for c in clusters)),
                "regions": list(set(c["region"] for c in clusters)),
                "total_monthly_cost_gbp": sum(c["cost_monthly_gbp"] for c in clusters),
                "kubernetes_versions": list(set(c["version"] for c in clusters)),
                "gitops_engine": "ArgoCD",
                "ingress_controller": "Envoy (Gateway API)",
                "policy_engine": "Kyverno",
                "observability": "Datadog",
                "source_control": "GitHub",
            },
        }

    items = INVENTORY.get(resource_type, [])
    if not items:
        return {
            "queried_at": now.isoformat(),
            "error": f"Unknown resource type: {resource_type}",
            "available_types": ["clusters", "namespaces", "services", "nodes", "summary"],
        }

    if filter:
        items = _apply_filter(items, filter)

    return {
        "queried_at": now.isoformat(),
        "resource_type": resource_type,
        "filter": filter or "none",
        "count": len(items),
        "results": items,
    }

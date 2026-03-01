"""
Kubernetes Cluster Health Check Tool
=====================================
Assesses cluster health by checking node status, pod health, resource
utilisation, and recent events. In production, this would connect to the
Kubernetes API via kubeconfig or in-cluster service account.

Design Pattern:
  This tool follows the "small context, precise output" principle —
  it returns only actionable health data rather than dumping raw
  kubectl output. This keeps the AI agent's context window lean and
  reduces hallucination risk from information overload.
"""

from datetime import datetime, timezone, timedelta
import random


# ─── Simulated Cluster Data ──────────────────────────────────────────────────
# In production, replace with kubernetes.client API calls
CLUSTERS = {
    "prod-uksouth-001": {
        "provider": "AKS",
        "region": "uksouth",
        "version": "1.29.2",
        "nodes": [
            {"name": "node-pool-1-abc", "status": "Ready", "cpu_pct": 67, "mem_pct": 72, "pods": 23, "max_pods": 30},
            {"name": "node-pool-1-def", "status": "Ready", "cpu_pct": 54, "mem_pct": 61, "pods": 19, "max_pods": 30},
            {"name": "node-pool-1-ghi", "status": "Ready", "cpu_pct": 81, "mem_pct": 78, "pods": 27, "max_pods": 30},
            {"name": "node-pool-sys-001", "status": "Ready", "cpu_pct": 45, "mem_pct": 52, "pods": 12, "max_pods": 30},
        ],
        "namespaces": {
            "product-web": {"pods_running": 6, "pods_pending": 0, "pods_failed": 0, "restarts_24h": 2},
            "product-api": {"pods_running": 8, "pods_pending": 1, "pods_failed": 0, "restarts_24h": 5},
            "platform-observability": {"pods_running": 4, "pods_pending": 0, "pods_failed": 0, "restarts_24h": 0},
            "platform-ingress": {"pods_running": 3, "pods_pending": 0, "pods_failed": 0, "restarts_24h": 1},
            "argocd": {"pods_running": 5, "pods_pending": 0, "pods_failed": 0, "restarts_24h": 0},
        },
    },
    "staging-uksouth-001": {
        "provider": "AKS",
        "region": "uksouth",
        "version": "1.30.0",
        "nodes": [
            {"name": "node-pool-1-xyz", "status": "Ready", "cpu_pct": 32, "mem_pct": 41, "pods": 14, "max_pods": 30},
            {"name": "node-pool-1-uvw", "status": "NotReady", "cpu_pct": 0, "mem_pct": 0, "pods": 0, "max_pods": 30},
        ],
        "namespaces": {
            "product-web": {"pods_running": 2, "pods_pending": 3, "pods_failed": 1, "restarts_24h": 12},
            "product-api": {"pods_running": 3, "pods_pending": 0, "pods_failed": 0, "restarts_24h": 1},
            "platform-observability": {"pods_running": 2, "pods_pending": 0, "pods_failed": 0, "restarts_24h": 0},
        },
    },
}

RECENT_EVENTS = {
    "prod-uksouth-001": [
        {"timestamp": "2026-02-28T14:23:00Z", "type": "Warning", "reason": "HighMemoryPressure", "object": "node/node-pool-1-ghi", "message": "Memory utilisation exceeded 75% threshold"},
        {"timestamp": "2026-02-28T13:15:00Z", "type": "Normal", "reason": "ScaledUp", "object": "hpa/product-api", "message": "Scaled deployment product-api from 6 to 8 replicas"},
        {"timestamp": "2026-02-28T11:02:00Z", "type": "Normal", "reason": "Pulled", "object": "pod/product-api-7f8d9-x2k", "message": "Container image pulled successfully"},
    ],
    "staging-uksouth-001": [
        {"timestamp": "2026-02-28T15:01:00Z", "type": "Warning", "reason": "NodeNotReady", "object": "node/node-pool-1-uvw", "message": "Node condition Ready changed to False"},
        {"timestamp": "2026-02-28T14:58:00Z", "type": "Warning", "reason": "FailedScheduling", "object": "pod/product-web-abc-pending", "message": "Insufficient cpu on available nodes"},
        {"timestamp": "2026-02-28T14:30:00Z", "type": "Warning", "reason": "CrashLoopBackOff", "object": "pod/product-web-abc-failed", "message": "Back-off restarting failed container"},
    ],
}


def check_cluster_health(
    cluster_name: str,
    namespace: str = "all",
    include_events: bool = True,
) -> dict:
    """
    Assess Kubernetes cluster health.

    Returns a structured health report with:
      - Overall health score (0-100)
      - Node status summary
      - Pod health by namespace
      - Resource utilisation warnings
      - Recent events (if requested)
      - Recommended actions
    """
    cluster = CLUSTERS.get(cluster_name)
    if not cluster:
        available = list(CLUSTERS.keys())
        return {
            "error": f"Cluster '{cluster_name}' not found",
            "available_clusters": available,
            "hint": "Use query_infrastructure tool with resource_type='clusters' to list all clusters",
        }

    now = datetime.now(timezone.utc)

    # ── Node Health Assessment ────────────────────────────────────────────
    nodes = cluster["nodes"]
    nodes_ready = sum(1 for n in nodes if n["status"] == "Ready")
    nodes_total = len(nodes)
    node_health = nodes_ready / nodes_total if nodes_total > 0 else 0

    high_cpu_nodes = [n["name"] for n in nodes if n["cpu_pct"] > 75]
    high_mem_nodes = [n["name"] for n in nodes if n["mem_pct"] > 75]
    not_ready_nodes = [n["name"] for n in nodes if n["status"] != "Ready"]

    # ── Pod Health Assessment ─────────────────────────────────────────────
    namespaces = cluster["namespaces"]
    if namespace != "all":
        namespaces = {k: v for k, v in namespaces.items() if k == namespace}

    total_running = sum(ns["pods_running"] for ns in namespaces.values())
    total_pending = sum(ns["pods_pending"] for ns in namespaces.values())
    total_failed = sum(ns["pods_failed"] for ns in namespaces.values())
    total_restarts = sum(ns["restarts_24h"] for ns in namespaces.values())
    total_pods = total_running + total_pending + total_failed

    pod_health = total_running / total_pods if total_pods > 0 else 1.0

    # ── Health Score Calculation ──────────────────────────────────────────
    # Weighted: node availability (40%), pod health (35%), resource pressure (25%)
    resource_score = 1.0
    if high_cpu_nodes:
        resource_score -= 0.15 * len(high_cpu_nodes)
    if high_mem_nodes:
        resource_score -= 0.15 * len(high_mem_nodes)
    resource_score = max(0, resource_score)

    health_score = int(
        (node_health * 40 + pod_health * 35 + resource_score * 25)
    )

    # ── Severity Rating ───────────────────────────────────────────────────
    if health_score >= 90:
        severity = "healthy"
    elif health_score >= 70:
        severity = "warning"
    elif health_score >= 50:
        severity = "degraded"
    else:
        severity = "critical"

    # ── Build Recommendations ─────────────────────────────────────────────
    recommendations = []
    if not_ready_nodes:
        recommendations.append({
            "priority": "high",
            "action": f"Investigate NotReady nodes: {', '.join(not_ready_nodes)}",
            "command": f"kubectl describe node {not_ready_nodes[0]}",
        })
    if total_pending > 0:
        recommendations.append({
            "priority": "high",
            "action": f"{total_pending} pods pending — check resource availability",
            "command": "kubectl get events --sort-by='.lastTimestamp' | grep -i scheduling",
        })
    if total_failed > 0:
        recommendations.append({
            "priority": "high",
            "action": f"{total_failed} pods in failed state — check logs",
            "command": "kubectl get pods --field-selector=status.phase=Failed --all-namespaces",
        })
    if high_cpu_nodes:
        recommendations.append({
            "priority": "medium",
            "action": f"High CPU on: {', '.join(high_cpu_nodes)} — consider scaling node pool",
            "command": "kubectl top nodes",
        })
    if high_mem_nodes:
        recommendations.append({
            "priority": "medium",
            "action": f"High memory on: {', '.join(high_mem_nodes)}",
            "command": "kubectl top nodes --sort-by=memory",
        })
    if total_restarts > 10:
        recommendations.append({
            "priority": "medium",
            "action": f"{total_restarts} pod restarts in 24h — investigate stability",
            "command": "kubectl get pods --all-namespaces --sort-by='.status.containerStatuses[0].restartCount'",
        })

    # ── Compile Report ────────────────────────────────────────────────────
    report = {
        "cluster": cluster_name,
        "provider": cluster["provider"],
        "region": cluster["region"],
        "kubernetes_version": cluster["version"],
        "assessed_at": now.isoformat(),
        "health_score": health_score,
        "severity": severity,
        "node_summary": {
            "total": nodes_total,
            "ready": nodes_ready,
            "not_ready": not_ready_nodes,
            "high_cpu": high_cpu_nodes,
            "high_memory": high_mem_nodes,
        },
        "pod_summary": {
            "namespace_scope": namespace,
            "running": total_running,
            "pending": total_pending,
            "failed": total_failed,
            "restarts_24h": total_restarts,
        },
        "namespace_breakdown": {
            name: {
                "running": ns["pods_running"],
                "pending": ns["pods_pending"],
                "failed": ns["pods_failed"],
                "restarts_24h": ns["restarts_24h"],
                "status": "healthy" if ns["pods_failed"] == 0 and ns["pods_pending"] == 0 else "degraded",
            }
            for name, ns in namespaces.items()
        },
        "recommendations": recommendations,
    }

    if include_events:
        events = RECENT_EVENTS.get(cluster_name, [])
        report["recent_events"] = events[:10]  # Cap to avoid context bloat

    return report

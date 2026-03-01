"""
Incident Investigation Tool
==============================
Assists with P1/P2 incident response by correlating infrastructure
signals, building timelines, and suggesting investigation paths.

Context: During the interview, Kevin was pulled away to handle a live
P1 incident. This tool demonstrates how AI agents can accelerate
incident response — exactly the workflow Canada Life is building.

Design:
  Returns structured investigation data that keeps the AI agent
  focused on root cause analysis rather than data gathering.
  Follows the "small context" principle — only relevant signals
  are returned, not raw log dumps.
"""

from datetime import datetime, timezone, timedelta
import random


# ─── Simulated Infrastructure Signals ─────────────────────────────────────────
DEPLOYMENT_HISTORY = [
    {"timestamp": "2026-02-28T14:45:00Z", "service": "product-api", "action": "deploy", "version": "v2.14.3", "author": "ci-bot", "status": "success"},
    {"timestamp": "2026-02-28T14:30:00Z", "service": "product-web", "action": "deploy", "version": "v3.8.1", "author": "ci-bot", "status": "success"},
    {"timestamp": "2026-02-28T13:15:00Z", "service": "product-api", "action": "config-change", "version": "n/a", "author": "platform-bot", "status": "success"},
    {"timestamp": "2026-02-28T12:00:00Z", "service": "platform-ingress", "action": "helm-upgrade", "version": "envoy-1.4.2", "author": "argocd", "status": "success"},
    {"timestamp": "2026-02-28T10:30:00Z", "service": "product-api", "action": "deploy", "version": "v2.14.2", "author": "ci-bot", "status": "success"},
]

ALERT_HISTORY = [
    {"timestamp": "2026-02-28T14:52:00Z", "alert": "HighErrorRate", "service": "product-api", "severity": "critical", "metric": "error_rate_5xx", "value": "12.4%", "threshold": "5%"},
    {"timestamp": "2026-02-28T14:50:00Z", "alert": "LatencySpike", "service": "product-api", "severity": "warning", "metric": "p99_latency_ms", "value": "2340", "threshold": "500"},
    {"timestamp": "2026-02-28T14:48:00Z", "alert": "PodCrashLoop", "service": "product-api", "severity": "critical", "metric": "restart_count", "value": "5", "threshold": "3"},
    {"timestamp": "2026-02-28T14:30:00Z", "alert": "MemoryPressure", "service": "product-web", "severity": "warning", "metric": "memory_utilisation", "value": "87%", "threshold": "80%"},
    {"timestamp": "2026-02-28T12:15:00Z", "alert": "CertExpiringSoon", "service": "platform-ingress", "severity": "info", "metric": "cert_expiry_days", "value": "14", "threshold": "30"},
]

RESOURCE_CHANGES = [
    {"timestamp": "2026-02-28T14:44:00Z", "type": "ConfigMap", "name": "product-api-config", "namespace": "product-api", "action": "updated", "changed_keys": ["DATABASE_POOL_SIZE", "CACHE_TTL"]},
    {"timestamp": "2026-02-28T14:30:00Z", "type": "Deployment", "name": "product-web", "namespace": "product-web", "action": "updated", "changed_keys": ["image", "replicas"]},
    {"timestamp": "2026-02-28T12:00:00Z", "type": "HelmRelease", "name": "envoy-gateway", "namespace": "platform-ingress", "action": "upgraded", "changed_keys": ["chart_version"]},
]


def investigate_incident(
    severity: str,
    affected_service: str,
    symptoms: str,
    incident_id: str = "",
    time_window_minutes: int = 60,
) -> dict:
    """
    Investigate an incident by correlating infrastructure signals.

    Process:
      1. Identify recent deployments to the affected service
      2. Pull alert history for correlation
      3. Check for recent config/resource changes
      4. Build a timeline of events
      5. Suggest investigation paths ranked by probability

    Returns structured investigation data for the AI agent to
    analyze and present to the incident commander.
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=time_window_minutes)
    cutoff_str = cutoff.isoformat()

    # ── Filter Relevant Signals ───────────────────────────────────────────
    relevant_deployments = [
        d for d in DEPLOYMENT_HISTORY
        if d["service"] == affected_service or d["service"] == "platform-ingress"
    ]

    relevant_alerts = [
        a for a in ALERT_HISTORY
        if a["service"] == affected_service
    ]

    relevant_changes = [
        c for c in RESOURCE_CHANGES
        if c["namespace"] == affected_service or c["namespace"] == "platform-ingress"
    ]

    # ── Build Unified Timeline ────────────────────────────────────────────
    timeline = []

    for d in relevant_deployments:
        timeline.append({
            "timestamp": d["timestamp"],
            "category": "deployment",
            "summary": f"Deployed {d['service']} {d['version']} ({d['action']})",
            "detail": d,
        })

    for a in relevant_alerts:
        timeline.append({
            "timestamp": a["timestamp"],
            "category": "alert",
            "summary": f"[{a['severity'].upper()}] {a['alert']}: {a['metric']}={a['value']} (threshold: {a['threshold']})",
            "detail": a,
        })

    for c in relevant_changes:
        timeline.append({
            "timestamp": c["timestamp"],
            "category": "change",
            "summary": f"{c['type']} '{c['name']}' {c['action']} — keys: {', '.join(c['changed_keys'])}",
            "detail": c,
        })

    # Sort by timestamp descending (most recent first)
    timeline.sort(key=lambda x: x["timestamp"], reverse=True)

    # ── Generate Investigation Hypotheses ─────────────────────────────────
    hypotheses = []

    # Check for recent deployment correlation
    recent_deploys = [d for d in relevant_deployments if d["action"] == "deploy"]
    if recent_deploys:
        latest = recent_deploys[0]
        hypotheses.append({
            "rank": 1,
            "hypothesis": f"Recent deployment of {latest['version']} may have introduced a regression",
            "evidence": [
                f"Deployment of {latest['version']} at {latest['timestamp']}",
                f"Alerts started firing shortly after deployment",
            ],
            "investigation_steps": [
                f"Compare error rates before and after {latest['timestamp']}",
                f"Check diff between {latest['version']} and previous version",
                f"Review deployment logs: kubectl logs -l app={affected_service} --since={time_window_minutes}m",
                f"Consider rollback: kubectl rollout undo deployment/{affected_service}",
            ],
            "confidence": "high",
        })

    # Check for config changes
    config_changes = [c for c in relevant_changes if c["type"] == "ConfigMap"]
    if config_changes:
        latest_config = config_changes[0]
        hypotheses.append({
            "rank": 2,
            "hypothesis": f"Configuration change to {', '.join(latest_config['changed_keys'])} may have caused the issue",
            "evidence": [
                f"ConfigMap '{latest_config['name']}' updated at {latest_config['timestamp']}",
                f"Changed keys: {', '.join(latest_config['changed_keys'])}",
            ],
            "investigation_steps": [
                f"Review previous ConfigMap values: kubectl get configmap {latest_config['name']} -o yaml",
                "Check if DATABASE_POOL_SIZE change is causing connection exhaustion",
                "Verify CACHE_TTL change hasn't caused cache stampede",
            ],
            "confidence": "medium",
        })

    # Check for infrastructure-level issues
    crash_alerts = [a for a in relevant_alerts if a["alert"] == "PodCrashLoop"]
    if crash_alerts:
        hypotheses.append({
            "rank": 3 if hypotheses else 1,
            "hypothesis": "Application crash loop — possible OOM kill or unhandled exception",
            "evidence": [
                f"CrashLoopBackOff detected with {crash_alerts[0]['value']} restarts",
            ],
            "investigation_steps": [
                f"Check pod logs: kubectl logs {affected_service}-<pod> --previous",
                f"Check OOM kills: kubectl describe pod -l app={affected_service} | grep -i oom",
                "Review Datadog APM traces for the error window",
                "Check resource limits vs actual usage in Datadog",
            ],
            "confidence": "high",
        })

    # Default hypothesis if nothing obvious
    if not hypotheses:
        hypotheses.append({
            "rank": 1,
            "hypothesis": "No obvious correlation found — deeper investigation required",
            "evidence": ["No recent deployments or config changes to this service"],
            "investigation_steps": [
                "Check upstream dependencies for failures",
                "Review Datadog service map for dependency health",
                "Check Azure platform status for region-level issues",
                "Review network policies for recent changes",
            ],
            "confidence": "low",
        })

    # ── Compile Investigation Report ──────────────────────────────────────
    return {
        "incident_id": incident_id or f"INC-{now.strftime('%Y%m%d%H%M')}",
        "investigated_at": now.isoformat(),
        "severity": severity,
        "affected_service": affected_service,
        "reported_symptoms": symptoms,
        "time_window": f"Last {time_window_minutes} minutes",
        "signal_summary": {
            "deployments_found": len(relevant_deployments),
            "alerts_found": len(relevant_alerts),
            "config_changes_found": len(relevant_changes),
        },
        "timeline": timeline[:15],  # Cap to prevent context bloat
        "hypotheses": hypotheses,
        "immediate_actions": [
            f"Assess blast radius: kubectl get pods -n {affected_service} -o wide",
            "Open Datadog dashboard for real-time metrics",
            "Notify on-call lead if not already paged",
            f"Consider feature flag disable if available for {affected_service}",
        ],
        "escalation": {
            "should_escalate": severity in ("P1", "P2"),
            "reason": f"{severity} incident affecting {affected_service}",
            "escalation_path": "Platform Lead → Engineering Manager → Head of Engineering",
        },
    }

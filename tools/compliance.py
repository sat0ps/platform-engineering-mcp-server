"""
Policy Compliance Validation Tool
===================================
Validates infrastructure resources against platform policies, similar
to how Kyverno enforces policies inside Kubernetes clusters.

This tool acts as a pre-deployment gate — AI agents use it to validate
manifests BEFORE applying them, catching violations early in the SDLC.

Policy Design:
  Policies are structured as cloud-agnostic rules. This aligns with
  the anti-vendor-lock-in philosophy: policies should work regardless
  of whether the cluster runs on AKS, EKS, or GKE.
"""

import json
import re
from datetime import datetime, timezone


# ─── Policy Definitions ──────────────────────────────────────────────────────
# Structured as Kyverno-style validate rules
POLICIES = {
    "baseline": [
        {
            "id": "POL-001",
            "name": "require-resource-limits",
            "severity": "high",
            "description": "All containers must have CPU and memory limits defined",
            "check": "resource_limits",
        },
        {
            "id": "POL-002",
            "name": "require-labels",
            "severity": "high",
            "description": "Resources must have required labels: app, team, environment",
            "required_labels": ["app", "team", "environment"],
            "check": "required_labels",
        },
        {
            "id": "POL-003",
            "name": "deny-privileged-containers",
            "severity": "critical",
            "description": "Containers must not run in privileged mode",
            "check": "no_privileged",
        },
        {
            "id": "POL-004",
            "name": "require-probes",
            "severity": "medium",
            "description": "Deployments must define readiness and liveness probes",
            "check": "health_probes",
        },
        {
            "id": "POL-005",
            "name": "deny-latest-tag",
            "severity": "high",
            "description": "Container images must not use the 'latest' tag",
            "check": "no_latest_tag",
        },
    ],
    "restricted": [
        # Includes all baseline policies plus:
        {
            "id": "POL-006",
            "name": "require-network-policy",
            "severity": "high",
            "description": "Namespaces must have a default-deny NetworkPolicy",
            "check": "network_policy",
        },
        {
            "id": "POL-007",
            "name": "require-pod-disruption-budget",
            "severity": "medium",
            "description": "Deployments with 2+ replicas must have a PodDisruptionBudget",
            "check": "pdb_exists",
        },
        {
            "id": "POL-008",
            "name": "deny-host-network",
            "severity": "critical",
            "description": "Pods must not use host networking",
            "check": "no_host_network",
        },
        {
            "id": "POL-009",
            "name": "require-security-context",
            "severity": "high",
            "description": "Pods must run as non-root with read-only root filesystem",
            "check": "security_context",
        },
        {
            "id": "POL-010",
            "name": "require-image-registry",
            "severity": "high",
            "description": "Images must be pulled from approved registries only",
            "approved_registries": ["cluk.azurecr.io", "ghcr.io/canada-life"],
            "check": "approved_registry",
        },
    ],
}


def _parse_manifest(raw: str) -> dict:
    """Attempt to parse YAML-like or JSON manifest."""
    # Try JSON first
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        pass

    # Basic YAML-like parsing for common fields
    # (In production, use PyYAML — keeping zero-dependency here)
    manifest = {"metadata": {"labels": {}}, "spec": {}}

    lines = raw.strip().split("\n") if isinstance(raw, str) else []
    for line in lines:
        line = line.strip()
        if "image:" in line:
            manifest.setdefault("_images", []).append(line.split("image:")[-1].strip())
        if "privileged:" in line and "true" in line.lower():
            manifest["_privileged"] = True
        if "hostNetwork:" in line and "true" in line.lower():
            manifest["_host_network"] = True
        if "readinessProbe:" in line:
            manifest["_has_readiness"] = True
        if "livenessProbe:" in line:
            manifest["_has_liveness"] = True
        if "limits:" in line:
            manifest["_has_limits"] = True
        if "runAsNonRoot:" in line and "true" in line.lower():
            manifest["_non_root"] = True
        if "readOnlyRootFilesystem:" in line and "true" in line.lower():
            manifest["_readonly_fs"] = True
        if "replicas:" in line:
            try:
                manifest["_replicas"] = int(line.split(":")[-1].strip())
            except ValueError:
                pass

        # Parse labels
        if ": " in line and not line.startswith("#"):
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key in ("app", "team", "environment"):
                manifest["metadata"]["labels"][key] = value

    return manifest


def _check_policy(policy: dict, manifest: dict, resource_type: str) -> dict:
    """Check a single policy against a manifest."""
    result = {
        "policy_id": policy["id"],
        "policy_name": policy["name"],
        "severity": policy["severity"],
        "description": policy["description"],
    }

    check = policy["check"]

    if check == "resource_limits":
        passed = manifest.get("_has_limits", False)
        result["status"] = "pass" if passed else "fail"
        if not passed:
            result["remediation"] = (
                "Add resource limits to all containers:\n"
                "  resources:\n"
                "    limits:\n"
                "      cpu: '500m'\n"
                "      memory: '256Mi'\n"
                "    requests:\n"
                "      cpu: '100m'\n"
                "      memory: '128Mi'"
            )

    elif check == "required_labels":
        required = policy.get("required_labels", [])
        labels = manifest.get("metadata", {}).get("labels", {})
        missing = [l for l in required if l not in labels]
        result["status"] = "pass" if not missing else "fail"
        if missing:
            result["missing_labels"] = missing
            result["remediation"] = f"Add required labels: {', '.join(missing)}"

    elif check == "no_privileged":
        is_privileged = manifest.get("_privileged", False)
        result["status"] = "fail" if is_privileged else "pass"
        if is_privileged:
            result["remediation"] = "Set securityContext.privileged to false"

    elif check == "health_probes":
        if resource_type not in ("deployment", "pod"):
            result["status"] = "skip"
            result["reason"] = f"Not applicable to {resource_type}"
        else:
            has_both = manifest.get("_has_readiness", False) and manifest.get("_has_liveness", False)
            result["status"] = "pass" if has_both else "fail"
            if not has_both:
                missing_probes = []
                if not manifest.get("_has_readiness"):
                    missing_probes.append("readinessProbe")
                if not manifest.get("_has_liveness"):
                    missing_probes.append("livenessProbe")
                result["missing_probes"] = missing_probes
                result["remediation"] = f"Add {' and '.join(missing_probes)} to container spec"

    elif check == "no_latest_tag":
        images = manifest.get("_images", [])
        bad_images = [i for i in images if i.endswith(":latest") or ":" not in i]
        result["status"] = "fail" if bad_images else "pass"
        if bad_images:
            result["violating_images"] = bad_images
            result["remediation"] = "Pin images to specific version tags (e.g., v1.2.3 or sha256 digest)"

    elif check == "no_host_network":
        uses_host = manifest.get("_host_network", False)
        result["status"] = "fail" if uses_host else "pass"
        if uses_host:
            result["remediation"] = "Remove hostNetwork: true — use Envoy/Gateway API for ingress instead"

    elif check == "security_context":
        non_root = manifest.get("_non_root", False)
        readonly = manifest.get("_readonly_fs", False)
        result["status"] = "pass" if (non_root and readonly) else "fail"
        if not (non_root and readonly):
            fixes = []
            if not non_root:
                fixes.append("runAsNonRoot: true")
            if not readonly:
                fixes.append("readOnlyRootFilesystem: true")
            result["remediation"] = f"Add to securityContext: {', '.join(fixes)}"

    elif check == "approved_registry":
        images = manifest.get("_images", [])
        approved = policy.get("approved_registries", [])
        violations = [i for i in images if not any(i.startswith(r) for r in approved)]
        result["status"] = "fail" if violations else "pass"
        if violations:
            result["violating_images"] = violations
            result["approved_registries"] = approved
            result["remediation"] = f"Use images from approved registries: {', '.join(approved)}"

    else:
        result["status"] = "skip"
        result["reason"] = "Check not implemented in this version"

    return result


def validate_policy_compliance(
    resource_type: str,
    resource_manifest: str,
    policy_set: str = "baseline",
) -> dict:
    """
    Validate a resource manifest against platform policies.

    Returns:
      - Overall compliance status (compliant/non-compliant)
      - Individual policy results with remediation guidance
      - Compliance score
    """
    now = datetime.now(timezone.utc)
    manifest = _parse_manifest(resource_manifest)

    # Build combined policy list
    policies = list(POLICIES.get("baseline", []))
    if policy_set == "restricted":
        policies.extend(POLICIES.get("restricted", []))

    results = []
    for policy in policies:
        result = _check_policy(policy, manifest, resource_type)
        results.append(result)

    # Calculate compliance score
    applicable = [r for r in results if r["status"] != "skip"]
    passed = [r for r in applicable if r["status"] == "pass"]
    failed = [r for r in applicable if r["status"] == "fail"]

    score = int((len(passed) / len(applicable) * 100)) if applicable else 100

    critical_failures = [r for r in failed if r["severity"] == "critical"]
    high_failures = [r for r in failed if r["severity"] == "high"]

    return {
        "assessed_at": now.isoformat(),
        "resource_type": resource_type,
        "policy_set": policy_set,
        "overall_status": "non-compliant" if failed else "compliant",
        "compliance_score": score,
        "summary": {
            "total_policies": len(applicable),
            "passed": len(passed),
            "failed": len(failed),
            "skipped": len(results) - len(applicable),
            "critical_failures": len(critical_failures),
            "high_failures": len(high_failures),
        },
        "blocking": len(critical_failures) > 0,
        "policy_results": results,
        "recommendation": (
            "BLOCKED: Critical policy violations must be resolved before deployment"
            if critical_failures
            else "WARNING: High severity violations should be resolved"
            if high_failures
            else "All policies passed — ready for deployment"
        ),
    }

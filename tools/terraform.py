"""
Terraform Module Analysis Tool
================================
Analyzes Terraform modules against platform engineering standards.

This directly implements the pattern Jarred described:
  "We tell the agent — this is what a good terraform module looks like.
   This is what a bad module looks like."

The tool codifies those standards into automated checks, so AI agents
can validate their own Terraform output before submitting PRs.
"""

import re
from datetime import datetime, timezone


# ─── Platform Standards ───────────────────────────────────────────────────────
REQUIRED_TAGS = ["environment", "team", "cost-centre", "managed-by"]
APPROVED_PROVIDERS = ["azurerm", "kubernetes", "helm", "github", "datadog"]
NAMING_PATTERN = r"^[a-z][a-z0-9_]*$"  # snake_case only
BACKEND_TYPE = "azurerm"  # Remote state in Azure Storage


def analyze_terraform_module(
    module_path: str = "",
    module_content: str = "",
    check_level: str = "standard",
) -> dict:
    """
    Analyze Terraform module quality and standards compliance.

    Checks:
      - Naming conventions (snake_case, descriptive)
      - Required tags on all taggable resources
      - Backend configuration
      - Provider version constraints
      - Variable descriptions and types
      - Output declarations
      - Module structure
      - Security anti-patterns

    Returns quality score with specific recommendations.
    """
    now = datetime.now(timezone.utc)
    content = module_content or ""
    findings = []
    score = 100

    # ── Check: Provider Version Constraints ───────────────────────────────
    if "required_providers" in content:
        if ">=" in content and "~>" not in content and "<" not in content:
            findings.append({
                "check": "provider-version-constraint",
                "severity": "high",
                "status": "fail",
                "message": "Use pessimistic constraint (~>) instead of >= for provider versions",
                "example": 'version = "~> 3.0"',
                "deduction": 10,
            })
            score -= 10
        else:
            findings.append({
                "check": "provider-version-constraint",
                "severity": "high",
                "status": "pass",
                "message": "Provider version constraints properly defined",
                "deduction": 0,
            })
    else:
        findings.append({
            "check": "provider-version-constraint",
            "severity": "high",
            "status": "fail",
            "message": "Missing required_providers block with version constraints",
            "remediation": (
                'terraform {\n'
                '  required_providers {\n'
                '    azurerm = {\n'
                '      source  = "hashicorp/azurerm"\n'
                '      version = "~> 3.0"\n'
                '    }\n'
                '  }\n'
                '}'
            ),
            "deduction": 15,
        })
        score -= 15

    # ── Check: Backend Configuration ──────────────────────────────────────
    if "backend" in content:
        if BACKEND_TYPE in content:
            findings.append({
                "check": "backend-configuration",
                "severity": "high",
                "status": "pass",
                "message": f"Backend correctly configured as {BACKEND_TYPE}",
                "deduction": 0,
            })
        else:
            findings.append({
                "check": "backend-configuration",
                "severity": "high",
                "status": "fail",
                "message": f"Backend should use {BACKEND_TYPE} for remote state",
                "deduction": 10,
            })
            score -= 10
    elif check_level in ("standard", "strict"):
        findings.append({
            "check": "backend-configuration",
            "severity": "medium",
            "status": "fail",
            "message": "No backend configuration found — state will be local",
            "remediation": (
                'backend "azurerm" {\n'
                '  resource_group_name  = "rg-terraform-state"\n'
                '  storage_account_name = "stterraformstate"\n'
                '  container_name       = "tfstate"\n'
                '  key                  = "module-name.tfstate"\n'
                '}'
            ),
            "deduction": 10,
        })
        score -= 10

    # ── Check: Required Tags ──────────────────────────────────────────────
    if "tags" in content:
        missing_tags = [t for t in REQUIRED_TAGS if t not in content]
        if missing_tags:
            findings.append({
                "check": "required-tags",
                "severity": "high",
                "status": "fail",
                "message": f"Missing required tags: {', '.join(missing_tags)}",
                "required_tags": REQUIRED_TAGS,
                "deduction": 5 * len(missing_tags),
            })
            score -= 5 * len(missing_tags)
        else:
            findings.append({
                "check": "required-tags",
                "severity": "high",
                "status": "pass",
                "message": "All required tags present",
                "deduction": 0,
            })
    elif check_level in ("standard", "strict"):
        findings.append({
            "check": "required-tags",
            "severity": "high",
            "status": "fail",
            "message": "No tags found — all resources must be tagged",
            "required_tags": REQUIRED_TAGS,
            "deduction": 20,
        })
        score -= 20

    # ── Check: Variable Descriptions ──────────────────────────────────────
    variables = re.findall(r'variable\s+"(\w+)"', content)
    described = re.findall(r'description\s*=', content)
    if variables:
        if len(described) < len(variables):
            findings.append({
                "check": "variable-descriptions",
                "severity": "medium",
                "status": "fail",
                "message": f"{len(variables)} variables found but only {len(described)} have descriptions",
                "deduction": 5,
            })
            score -= 5
        else:
            findings.append({
                "check": "variable-descriptions",
                "severity": "medium",
                "status": "pass",
                "message": f"All {len(variables)} variables have descriptions",
                "deduction": 0,
            })

    # ── Check: Variable Types ─────────────────────────────────────────────
    typed_vars = re.findall(r'type\s*=', content)
    if variables and len(typed_vars) < len(variables):
        findings.append({
            "check": "variable-types",
            "severity": "medium",
            "status": "fail",
            "message": "Not all variables have explicit type declarations",
            "deduction": 5,
        })
        score -= 5

    # ── Check: Naming Conventions ─────────────────────────────────────────
    resource_names = re.findall(r'resource\s+"[^"]+"\s+"(\w+)"', content)
    bad_names = [n for n in resource_names if not re.match(NAMING_PATTERN, n)]
    if bad_names:
        findings.append({
            "check": "naming-conventions",
            "severity": "medium",
            "status": "fail",
            "message": f"Non-compliant resource names (must be snake_case): {', '.join(bad_names)}",
            "deduction": 5,
        })
        score -= 5
    elif resource_names:
        findings.append({
            "check": "naming-conventions",
            "severity": "medium",
            "status": "pass",
            "message": "All resource names follow snake_case convention",
            "deduction": 0,
        })

    # ── Check: Outputs ────────────────────────────────────────────────────
    outputs = re.findall(r'output\s+"(\w+)"', content)
    if not outputs and check_level in ("standard", "strict"):
        findings.append({
            "check": "output-declarations",
            "severity": "low",
            "status": "fail",
            "message": "No outputs declared — modules should expose key resource attributes",
            "deduction": 5,
        })
        score -= 5

    # ── Check: Security Anti-Patterns ─────────────────────────────────────
    security_issues = []
    if re.search(r'cidr_blocks\s*=\s*\["0\.0\.0\.0/0"\]', content):
        security_issues.append("Open CIDR block (0.0.0.0/0) detected — restrict access")
    if re.search(r'password\s*=\s*"[^"]*"', content):
        security_issues.append("Hardcoded password detected — use Key Vault references")
    if re.search(r'access_key\s*=\s*"[^"]*"', content):
        security_issues.append("Hardcoded access key — use managed identity or Key Vault")
    if "disable_password_authentication = false" in content:
        security_issues.append("Password authentication enabled on VM — use SSH keys")

    if security_issues:
        findings.append({
            "check": "security-anti-patterns",
            "severity": "critical",
            "status": "fail",
            "issues": security_issues,
            "deduction": 15 * len(security_issues),
        })
        score -= 15 * len(security_issues)
    else:
        findings.append({
            "check": "security-anti-patterns",
            "severity": "critical",
            "status": "pass",
            "message": "No security anti-patterns detected",
            "deduction": 0,
        })

    # ── Clamp Score ───────────────────────────────────────────────────────
    score = max(0, min(100, score))

    if score >= 90:
        grade = "A"
        verdict = "Excellent — module meets platform standards"
    elif score >= 75:
        grade = "B"
        verdict = "Good — minor improvements recommended"
    elif score >= 60:
        grade = "C"
        verdict = "Acceptable — several issues to address before merge"
    elif score >= 40:
        grade = "D"
        verdict = "Below standard — significant rework needed"
    else:
        grade = "F"
        verdict = "Failing — does not meet minimum platform requirements"

    return {
        "analyzed_at": now.isoformat(),
        "module_path": module_path or "(inline content)",
        "check_level": check_level,
        "quality_score": score,
        "grade": grade,
        "verdict": verdict,
        "summary": {
            "total_checks": len(findings),
            "passed": sum(1 for f in findings if f["status"] == "pass"),
            "failed": sum(1 for f in findings if f["status"] == "fail"),
            "critical": sum(1 for f in findings if f["status"] == "fail" and f["severity"] == "critical"),
        },
        "findings": findings,
    }

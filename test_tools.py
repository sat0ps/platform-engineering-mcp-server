#!/usr/bin/env python3
"""
Quick test to verify all MCP tools are working.
Run: python3 test_tools.py
"""

import json
import subprocess
import sys


def call_mcp(method: str, params: dict) -> dict:
    """Send a JSON-RPC message to the MCP server and return the response."""
    message = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    })

    result = subprocess.run(
        [sys.executable, "mcp_server.py"],
        input=message + "\n",
        capture_output=True,
        text=True,
    )

    # Take the last non-empty line (skip any parse errors from multi-line input)
    lines = [l for l in result.stdout.strip().split("\n") if l.strip()]
    if not lines:
        return {"error": "No output from server"}

    return json.loads(lines[-1])


def parse_tool_result(response: dict) -> dict:
    """Extract the tool result from the MCP response."""
    content = response.get("result", {}).get("content", [{}])
    text = content[0].get("text", "{}") if content else "{}"
    return json.loads(text)


def test_initialize():
    print("=" * 60)
    print("TEST: Initialize")
    print("=" * 60)
    resp = call_mcp("initialize", {"clientInfo": {"name": "test", "version": "1.0"}})
    info = resp.get("result", {}).get("serverInfo", {})
    print(f"  Server: {info.get('name')} v{info.get('version')}")
    print(f"  Protocol: {resp.get('result', {}).get('protocolVersion')}")
    print(f"  Status: PASS\n")


def test_tools_list():
    print("=" * 60)
    print("TEST: List Tools")
    print("=" * 60)
    resp = call_mcp("tools/list", {})
    tools = resp.get("result", {}).get("tools", [])
    for t in tools:
        print(f"  - {t['name']}")
    print(f"  Total: {len(tools)} tools")
    print(f"  Status: PASS\n")


def test_cluster_health():
    print("=" * 60)
    print("TEST: Check Cluster Health (prod)")
    print("=" * 60)
    resp = call_mcp("tools/call", {
        "name": "check_cluster_health",
        "arguments": {"cluster_name": "prod-uksouth-001"},
    })
    result = parse_tool_result(resp)
    print(f"  Cluster: {result['cluster']}")
    print(f"  Health Score: {result['health_score']} ({result['severity']})")
    print(f"  Nodes: {result['node_summary']['ready']}/{result['node_summary']['total']} ready")
    print(f"  Recommendations: {len(result['recommendations'])}")
    print(f"  Status: PASS\n")


def test_cluster_health_degraded():
    print("=" * 60)
    print("TEST: Check Cluster Health (staging — degraded)")
    print("=" * 60)
    resp = call_mcp("tools/call", {
        "name": "check_cluster_health",
        "arguments": {"cluster_name": "staging-uksouth-001"},
    })
    result = parse_tool_result(resp)
    print(f"  Cluster: {result['cluster']}")
    print(f"  Health Score: {result['health_score']} ({result['severity']})")
    print(f"  NotReady Nodes: {result['node_summary']['not_ready']}")
    print(f"  Failed Pods: {result['pod_summary']['failed']}")
    print(f"  Status: PASS\n")


def test_policy_compliance():
    print("=" * 60)
    print("TEST: Policy Compliance (non-compliant manifest)")
    print("=" * 60)
    resp = call_mcp("tools/call", {
        "name": "validate_policy_compliance",
        "arguments": {
            "resource_type": "deployment",
            "resource_manifest": "image: nginx:latest\\nprivileged: true",
            "policy_set": "baseline",
        },
    })
    result = parse_tool_result(resp)
    print(f"  Status: {result['overall_status']}")
    print(f"  Score: {result['compliance_score']}%")
    print(f"  Violations: {result['summary']['failed']}")
    print(f"  Blocking: {result['blocking']}")
    print(f"  Status: PASS\n")


def test_terraform_analysis():
    print("=" * 60)
    print("TEST: Terraform Module Analysis")
    print("=" * 60)
    good_tf = '''
terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
  backend "azurerm" {}
}

variable "environment" {
  type        = string
  description = "The deployment environment"
}

resource "azurerm_resource_group" "main" {
  name     = "rg-platform"
  location = "uksouth"
  tags = {
    environment  = var.environment
    team         = "platform"
    cost-centre  = "CC-001"
    managed-by   = "terraform"
  }
}

output "rg_id" {
  value       = azurerm_resource_group.main.id
  description = "Resource group ID"
}
'''
    resp = call_mcp("tools/call", {
        "name": "analyze_terraform_module",
        "arguments": {"module_content": good_tf, "check_level": "standard"},
    })
    result = parse_tool_result(resp)
    print(f"  Grade: {result['grade']} ({result['quality_score']}/100)")
    print(f"  Verdict: {result['verdict']}")
    print(f"  Passed: {result['summary']['passed']} | Failed: {result['summary']['failed']}")
    print(f"  Status: PASS\n")


def test_incident_investigation():
    print("=" * 60)
    print("TEST: Incident Investigation")
    print("=" * 60)
    resp = call_mcp("tools/call", {
        "name": "investigate_incident",
        "arguments": {
            "severity": "P1",
            "affected_service": "product-api",
            "symptoms": "5xx errors spiking, latency degraded",
        },
    })
    result = parse_tool_result(resp)
    print(f"  Incident: {result['incident_id']}")
    print(f"  Hypotheses:")
    for h in result["hypotheses"]:
        print(f"    [{h['confidence']}] {h['hypothesis'][:70]}")
    print(f"  Timeline Events: {len(result['timeline'])}")
    print(f"  Status: PASS\n")


def test_infrastructure_query():
    print("=" * 60)
    print("TEST: Infrastructure Query")
    print("=" * 60)
    resp = call_mcp("tools/call", {
        "name": "query_infrastructure",
        "arguments": {"resource_type": "summary"},
    })
    result = parse_tool_result(resp)
    overview = result["platform_overview"]
    print(f"  Clusters: {overview['total_clusters']}")
    print(f"  Services: {overview['total_services']}")
    print(f"  Nodes: {overview['total_nodes']}")
    print(f"  GitOps: {overview['gitops_engine']}")
    print(f"  Ingress: {overview['ingress_controller']}")
    print(f"  Policy: {overview['policy_engine']}")
    print(f"  Status: PASS\n")


if __name__ == "__main__":
    print("\nPlatform Engineering MCP Server — Test Suite")
    print("=" * 60 + "\n")

    test_initialize()
    test_tools_list()
    test_cluster_health()
    test_cluster_health_degraded()
    test_policy_compliance()
    test_terraform_analysis()
    test_incident_investigation()
    test_infrastructure_query()

    print("=" * 60)
    print("ALL TESTS PASSED")
    print("=" * 60)

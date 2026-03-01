#!/usr/bin/env python3
"""
Platform Engineering MCP Server
================================
A Model Context Protocol (MCP) server built for platform engineering workflows.
Implements the MCP specification over stdio using JSON-RPC 2.0.

Built from protocol specification — zero external dependencies.

Tools provided:
  - check_cluster_health: Kubernetes cluster health assessment
  - validate_policy_compliance: Infrastructure policy validation (Kyverno/OPA style)
  - analyze_terraform_module: Terraform module quality and standards check
  - investigate_incident: P1/P2 incident investigation helper
  - query_infrastructure: Infrastructure resource inventory

Author: Satyam
Purpose: Demonstrating MCP server patterns for AI-first platform engineering
"""

import json
import sys
import logging
from datetime import datetime, timezone

from tools.kubernetes import check_cluster_health
from tools.compliance import validate_policy_compliance
from tools.terraform import analyze_terraform_module
from tools.incident import investigate_incident
from tools.inventory import query_infrastructure

# ─── Logging (stderr only — stdout is reserved for MCP protocol) ─────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("mcp-server")

# ─── MCP Protocol Constants ──────────────────────────────────────────────────
MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "platform-engineering-mcp"
SERVER_VERSION = "1.0.0"

# ─── Tool Registry ───────────────────────────────────────────────────────────
# Each tool follows the MCP tool schema: name, description, inputSchema
TOOLS = [
    {
        "name": "check_cluster_health",
        "description": (
            "Assess Kubernetes cluster health including node status, pod health, "
            "resource utilisation, and recent events. Returns a structured health "
            "report with severity ratings. Use this before making infrastructure "
            "changes or during incident investigation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "cluster_name": {
                    "type": "string",
                    "description": "Name of the Kubernetes cluster to check",
                },
                "namespace": {
                    "type": "string",
                    "description": "Optional namespace to scope the health check",
                    "default": "all",
                },
                "include_events": {
                    "type": "boolean",
                    "description": "Include recent cluster events in the report",
                    "default": True,
                },
            },
            "required": ["cluster_name"],
        },
    },
    {
        "name": "validate_policy_compliance",
        "description": (
            "Validate infrastructure resources against platform policies. "
            "Checks Kyverno-style policies including resource limits, label "
            "requirements, network policies, and security constraints. "
            "Returns pass/fail with remediation guidance."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "resource_type": {
                    "type": "string",
                    "description": "Type of resource to validate",
                    "enum": ["deployment", "service", "ingress", "namespace", "pod"],
                },
                "resource_manifest": {
                    "type": "string",
                    "description": "YAML or JSON manifest of the resource to validate",
                },
                "policy_set": {
                    "type": "string",
                    "description": "Which policy set to validate against",
                    "enum": ["baseline", "restricted", "privileged"],
                    "default": "baseline",
                },
            },
            "required": ["resource_type", "resource_manifest"],
        },
    },
    {
        "name": "analyze_terraform_module",
        "description": (
            "Analyze a Terraform module against platform engineering standards. "
            "Checks naming conventions, required tags, backend configuration, "
            "provider constraints, and module structure. Returns quality score "
            "with specific improvement recommendations."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "module_path": {
                    "type": "string",
                    "description": "Path to the Terraform module directory or file content",
                },
                "module_content": {
                    "type": "string",
                    "description": "Raw Terraform HCL content to analyze",
                },
                "check_level": {
                    "type": "string",
                    "description": "Depth of analysis to perform",
                    "enum": ["basic", "standard", "strict"],
                    "default": "standard",
                },
            },
            "required": [],
        },
    },
    {
        "name": "investigate_incident",
        "description": (
            "Assist with incident investigation by correlating infrastructure "
            "signals. Pulls recent changes, alert history, deployment events, "
            "and resource health to build an incident timeline. Use during "
            "P1/P2 incidents to accelerate root cause analysis."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "incident_id": {
                    "type": "string",
                    "description": "Incident ticket ID or reference",
                },
                "severity": {
                    "type": "string",
                    "description": "Incident severity level",
                    "enum": ["P1", "P2", "P3", "P4"],
                },
                "affected_service": {
                    "type": "string",
                    "description": "Name of the affected service or component",
                },
                "symptoms": {
                    "type": "string",
                    "description": "Description of observed symptoms",
                },
                "time_window_minutes": {
                    "type": "integer",
                    "description": "How far back to look for correlating events (minutes)",
                    "default": 60,
                },
            },
            "required": ["severity", "affected_service", "symptoms"],
        },
    },
    {
        "name": "query_infrastructure",
        "description": (
            "Query the infrastructure inventory for resource information. "
            "Returns details about clusters, namespaces, services, and their "
            "current state. Useful for understanding the platform landscape "
            "before making changes."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "resource_type": {
                    "type": "string",
                    "description": "Type of infrastructure resource to query",
                    "enum": ["clusters", "namespaces", "services", "nodes", "summary"],
                    "default": "summary",
                },
                "filter": {
                    "type": "string",
                    "description": "Optional filter expression (e.g., 'environment=production')",
                },
            },
            "required": [],
        },
    },
]

# ─── Tool Dispatcher ─────────────────────────────────────────────────────────
TOOL_HANDLERS = {
    "check_cluster_health": check_cluster_health,
    "validate_policy_compliance": validate_policy_compliance,
    "analyze_terraform_module": analyze_terraform_module,
    "investigate_incident": investigate_incident,
    "query_infrastructure": query_infrastructure,
}


# ─── JSON-RPC Helpers ────────────────────────────────────────────────────────
def make_response(id: int | str, result: dict) -> dict:
    """Create a JSON-RPC 2.0 success response."""
    return {"jsonrpc": "2.0", "id": id, "result": result}


def make_error(id: int | str | None, code: int, message: str) -> dict:
    """Create a JSON-RPC 2.0 error response."""
    return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


# ─── MCP Request Handlers ────────────────────────────────────────────────────
def handle_initialize(id: int | str, params: dict) -> dict:
    """Handle the MCP initialize handshake."""
    logger.info("Initializing MCP connection...")
    logger.info(f"Client: {params.get('clientInfo', {}).get('name', 'unknown')}")

    return make_response(id, {
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "capabilities": {
            "tools": {},       # We provide tools
            "resources": {},   # We provide resources (future)
        },
        "serverInfo": {
            "name": SERVER_NAME,
            "version": SERVER_VERSION,
        },
    })


def handle_tools_list(id: int | str, params: dict) -> dict:
    """Return the list of available tools."""
    logger.info(f"Listing {len(TOOLS)} available tools")
    return make_response(id, {"tools": TOOLS})


def handle_tools_call(id: int | str, params: dict) -> dict:
    """Execute a tool and return the result."""
    tool_name = params.get("name")
    arguments = params.get("arguments", {})

    logger.info(f"Tool call: {tool_name} with args: {json.dumps(arguments)[:200]}")

    handler = TOOL_HANDLERS.get(tool_name)
    if not handler:
        return make_error(id, -32602, f"Unknown tool: {tool_name}")

    try:
        result = handler(**arguments)
        return make_response(id, {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, indent=2, default=str),
                }
            ],
        })
    except Exception as e:
        logger.error(f"Tool execution error: {e}")
        return make_response(id, {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps({
                        "error": str(e),
                        "tool": tool_name,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }, indent=2),
                }
            ],
            "isError": True,
        })


# ─── Method Router ───────────────────────────────────────────────────────────
METHOD_HANDLERS = {
    "initialize": handle_initialize,
    "tools/list": handle_tools_list,
    "tools/call": handle_tools_call,
}

# Notifications (no response expected)
NOTIFICATIONS = {"notifications/initialized", "notifications/cancelled"}


# ─── Main Server Loop ────────────────────────────────────────────────────────
def run_server():
    """
    Main MCP server loop.

    Reads JSON-RPC 2.0 messages from stdin, processes them, and writes
    responses to stdout. This follows the MCP stdio transport specification.

    Key design decisions:
      - stdout is ONLY used for protocol messages (never logging)
      - stderr is used for all logging and diagnostics
      - Each message is newline-delimited JSON
      - Notifications (no 'id') don't get responses
    """
    logger.info(f"Starting {SERVER_NAME} v{SERVER_VERSION}")
    logger.info(f"Protocol version: {MCP_PROTOCOL_VERSION}")
    logger.info("Listening on stdio...")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            message = json.loads(line)
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON: {e}")
            response = make_error(None, -32700, "Parse error")
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
            continue

        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params", {})

        # Handle notifications (no response needed)
        if method in NOTIFICATIONS:
            logger.info(f"Notification received: {method}")
            continue

        # Handle known methods
        handler = METHOD_HANDLERS.get(method)
        if handler:
            response = handler(msg_id, params)
        else:
            logger.warning(f"Unknown method: {method}")
            response = make_error(msg_id, -32601, f"Method not found: {method}")

        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()

    logger.info("Server shutting down (stdin closed)")


if __name__ == "__main__":
    run_server()

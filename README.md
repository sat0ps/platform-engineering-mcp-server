# Platform Engineering MCP Server

A Model Context Protocol (MCP) server built for AI-first platform engineering workflows. Provides tools for Kubernetes health assessment, policy compliance validation, Terraform quality analysis, and incident investigation.

Built from the MCP protocol specification with **zero external dependencies** — runs on any system with Python 3.10+.

---

## Why This Exists

Modern platform engineering teams don't write code line by line — they orchestrate AI agents that do. But AI agents without guardrails will hallucinate, drift off-scope, and produce inconsistent output.

This MCP server solves that by providing a **contract between AI agents and the platform**:

- **Tools** give agents structured access to infrastructure data (not raw kubectl output)
- **Skills** define repeatable procedures so agents don't reinvent the wheel each time
- **Instructions** tell agents what "good" looks like (and what "bad" looks like)
- **Small context, precise output** — every tool returns only actionable data to keep the agent's context window lean and reduce hallucination risk

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│                  AI Agent (Claude Code)           │
│                                                   │
│  ┌──────────┐  ┌──────────┐  ┌───────────────┐  │
│  │ agents.md│  │  Skills  │  │ Instructions  │  │
│  │          │  │          │  │               │  │
│  │ behaviour│  │ repeatable│  │ "what good    │  │
│  │ rules    │  │ workflows│  │  looks like"  │  │
│  └────┬─────┘  └────┬─────┘  └──────┬────────┘  │
│       │              │               │            │
│       └──────────────┼───────────────┘            │
│                      │                            │
│              MCP Protocol (stdio)                 │
│                      │                            │
└──────────────────────┼────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        │    MCP Server (this repo)   │
        │                             │
        │  ┌─────────────────────┐    │
        │  │ Tool: cluster_health│    │
        │  │ Tool: compliance    │    │
        │  │ Tool: terraform     │    │
        │  │ Tool: incident      │    │
        │  │ Tool: inventory     │    │
        │  └─────────┬───────────┘    │
        │            │                │
        └────────────┼────────────────┘
                     │
    ┌────────────────┼────────────────────┐
    │                │                    │
    ▼                ▼                    ▼
Kubernetes API   Azure Resource Graph   Datadog API
```

---

## Quick Start

### 1. Clone and run

```bash
git clone https://github.com/yourusername/platform-engineering-mcp-server.git
cd platform-engineering-mcp-server
python3 mcp_server.py
```

No `pip install` required. Zero dependencies.

### 2. Configure with Claude Code

Add to your `.claude/mcp.json`:

```json
{
  "mcpServers": {
    "platform-engineering": {
      "command": "python3",
      "args": ["mcp_server.py"],
      "cwd": "/path/to/platform-engineering-mcp-server"
    }
  }
}
```

### 3. Test it

Send a JSON-RPC message to stdin:

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"clientInfo":{"name":"test"}}}' | python3 mcp_server.py
```

---

## Available Tools

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `check_cluster_health` | K8s cluster health assessment | Before changes, during incidents |
| `validate_policy_compliance` | Kyverno-style policy validation | Before applying any manifest |
| `analyze_terraform_module` | Terraform quality and standards | Before merging any Terraform PR |
| `investigate_incident` | Incident signal correlation | During P1/P2 incident response |
| `query_infrastructure` | Platform inventory queries | Understanding the landscape |

### Example: Check Cluster Health

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "check_cluster_health",
    "arguments": {
      "cluster_name": "prod-uksouth-001",
      "include_events": true
    }
  }
}
```

Returns a structured health report with score, severity, node status, pod health, and actionable recommendations — not raw kubectl JSON.

### Example: Validate Policy Compliance

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "validate_policy_compliance",
    "arguments": {
      "resource_type": "deployment",
      "resource_manifest": "image: nginx:latest\nprivileged: true",
      "policy_set": "restricted"
    }
  }
}
```

Returns pass/fail per policy with remediation guidance for each violation.

---

## Project Structure

```
├── mcp_server.py              # MCP server — JSON-RPC 2.0 over stdio
├── tools/
│   ├── kubernetes.py          # Cluster health assessment
│   ├── compliance.py          # Policy validation (Kyverno-style)
│   ├── terraform.py           # Terraform module analysis
│   ├── incident.py            # Incident investigation
│   └── inventory.py           # Infrastructure inventory
├── .claude/
│   ├── agents.md              # Agent behaviour configuration
│   └── mcp.json               # Claude Code MCP configuration
├── skills/
│   └── SKILL.md               # Repeatable agent procedures
├── instructions/
│   ├── terraform-standards.md # What good Terraform looks like
│   └── kubernetes-standards.md# Deployment requirements
└── README.md
```

### Key Directories

- **`.claude/agents.md`** — Defines how AI agents should behave when using this server. Includes guardrails, communication style, and anti-patterns.

- **`skills/`** — Repeatable workflows for common tasks (deploy health check, pre-merge review, incident triage). Agents reference these instead of figuring out the process from scratch each time — this keeps context windows small and outputs consistent.

- **`instructions/`** — Platform standards that agents must follow. Includes "what good looks like" and "what bad looks like" examples for Terraform and Kubernetes. Agents read these before writing any infrastructure code.

---

## Design Decisions

### Why Zero Dependencies?
An MCP server should be easy to run anywhere — on a developer laptop, in CI, inside a container. No `pip install`, no version conflicts, no virtual environments. Just `python3 mcp_server.py`.

### Why Simulated Data?
This version uses realistic simulated data to demonstrate the patterns. In production, each tool would connect to real backends:

| Tool | Production Backend |
|------|--------------------|
| `check_cluster_health` | Kubernetes API (via `kubernetes` Python client) |
| `validate_policy_compliance` | Kyverno admission webhook or standalone |
| `analyze_terraform_module` | HCL parser + custom rules engine |
| `investigate_incident` | Datadog API + Azure Activity Log + GitHub Events |
| `query_infrastructure` | Azure Resource Graph + Kubernetes API |

### Why Structured Output?
Raw `kubectl get pods -o json` dumps thousands of tokens into the agent's context window. That leads to:
- **Context bloat** — the agent loses focus on earlier instructions
- **Hallucination** — the agent infers patterns from irrelevant data
- **Compaction loss** — when the context window fills and compacts, critical details get stripped

Instead, each tool returns only the actionable data: health scores, violations, recommendations. The agent stays focused and the human gets clear answers.

### Why Skills and Instructions Are Separate?
- **Skills** = *how* to do something (procedural steps)
- **Instructions** = *what* the standard is (reference material)

An agent doing a Terraform review reads the **skill** for the review process, then references the **instruction** for what good Terraform looks like. Separation means you can update standards without changing workflows.

---

## Extending This Server

### Adding a New Tool

1. Create a new file in `tools/` with a function that accepts keyword arguments and returns a dict
2. Register it in `mcp_server.py`:
   - Add the tool schema to the `TOOLS` list
   - Add the handler to `TOOL_HANDLERS`
3. Add a corresponding skill in `skills/SKILL.md`
4. Test with a manual JSON-RPC call

### Connecting to Real Backends

Replace the simulated data in each tool with real API calls:

```python
# tools/kubernetes.py — production version
from kubernetes import client, config

def check_cluster_health(cluster_name: str, **kwargs) -> dict:
    config.load_kube_config(context=cluster_name)
    v1 = client.CoreV1Api()
    nodes = v1.list_node()
    # ... process real node data
```

### Sub-Agent Delegation

For complex investigations that span multiple tools, consider delegating to sub-agents:

```
Orchestrator Agent
  ├── calls investigate_incident → gets hypothesis
  ├── spawns Sub-Agent A → check_cluster_health for affected cluster
  ├── spawns Sub-Agent B → query_infrastructure for dependencies
  └── synthesises findings from all sub-agents
```

Each sub-agent gets a clean context window with only the information it needs. This prevents context bloat from accumulating across a long investigation.

---

## License

MIT

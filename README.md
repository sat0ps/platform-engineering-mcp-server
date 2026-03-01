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

![Architecture Overview](diagrams/01-architecture-overview.png)

**How it fits together:**
- **AI Agent** reads `agents.md` for behaviour rules, `skills/` for repeatable workflows, and `instructions/` for platform standards
- **MCP Server** provides tools as structured contracts over JSON-RPC 2.0 (stdio transport)
- **Tools** return only actionable data — not raw kubectl dumps — keeping the agent's context window lean
- **Backends** are where the real infrastructure lives (Kubernetes, Azure, Datadog, GitHub)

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

```bash
python3 test_tools.py
```

All 8 tests should pass.

---

## Available Tools

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `check_cluster_health` | K8s cluster health assessment | Before changes, during incidents |
| `validate_policy_compliance` | Kyverno-style policy validation | Before applying any manifest |
| `analyze_terraform_module` | Terraform quality and standards | Before merging any Terraform PR |
| `investigate_incident` | Incident signal correlation | During P1/P2 incident response |
| `query_infrastructure` | Platform inventory queries | Understanding the landscape |

---

## How AI Agents Use This Server

### MCP Protocol Flow

![MCP Protocol Flow](diagrams/02-mcp-protocol-flow.png)

The agent initialises a connection, discovers available tools, then calls them with structured arguments. The server returns only actionable data — health scores, violations, recommendations — not raw infrastructure dumps.

### Agent Configuration

![Agent Config Relationship](diagrams/05-agent-config-relationship.png)

Three configuration layers control agent behaviour:
- **`agents.md`** — WHO the agent is, WHAT it can do, HOW it should behave, and what it should NOT do
- **`skills/`** — Repeatable step-by-step procedures (HOW to do a task)
- **`instructions/`** — Platform standards and reference material (WHAT good looks like)

Skills and instructions are separate because you can update standards without changing workflows.

---

## Workflow Examples

### Incident Response

![Incident Response Flow](diagrams/03-incident-response-flow.png)

When a P1 is raised, the agent follows the Incident Response Triage skill: correlate deployment history, alert patterns, and config changes into a unified timeline, then present hypotheses ranked by confidence with copy-paste investigation commands.

### Policy Compliance Gate

![Policy Compliance Gate](diagrams/04-policy-compliance-gate.png)

Before any Kubernetes manifest is applied, the agent validates it against Kyverno-style policies. Critical violations block deployment. High violations warn. The agent provides remediation guidance for every finding.

### Terraform PR Review

![Terraform PR Review](diagrams/06-terraform-pr-review.png)

When a Terraform PR is opened, the agent reads the review skill, loads the terraform-standards instruction, then calls the analysis tool. Modules scoring below 75 get change requests with specific fixes. Above 75 gets approved.

### Sub-Agent Delegation

![Sub-Agent Delegation](diagrams/07-sub-agent-delegation.png)

For complex investigations spanning multiple tools, work is delegated to sub-agents. Each gets a clean context window with only the data it needs. The orchestrator synthesises findings. This prevents context bloat and hallucination from information overload.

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
├── diagrams/                  # Architecture and workflow diagrams
├── test_tools.py              # Test suite — run to verify
└── README.md
```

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
4. Test with `python3 test_tools.py`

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

# Platform Engineering Skills

Skills are repeatable procedures that AI agents follow for common tasks.
Instead of the agent figuring out how to do something from scratch each time
(which risks hallucination and inconsistency), skills provide a deterministic
path to the correct outcome.

> "How does AI do a repetitive task? You generate a skill for it."
> — This keeps the agent's context window lean and outputs consistent.

---

## Skill: Deploy Health Check

**Trigger:** After any deployment completes
**Purpose:** Verify the deployment is healthy before marking it as successful

```
1. Call check_cluster_health for the target cluster and namespace
2. Verify:
   - No pods in Failed or CrashLoopBackOff state
   - Pod restart count hasn't increased
   - Health score >= 80
3. If healthy → report success
4. If degraded → alert the deployer with specific findings
5. If critical → trigger automatic rollback investigation
```

---

## Skill: Pre-Merge Terraform Review

**Trigger:** When a Terraform PR is opened
**Purpose:** Ensure Terraform meets platform standards before human review

```
1. Call analyze_terraform_module with check_level="standard"
2. Check results:
   - Quality score >= 75 → Approve with comments on findings
   - Quality score 60-74 → Request changes with remediation steps
   - Quality score < 60 → Block merge, list all critical/high findings
3. Always check for security anti-patterns regardless of score
4. Post findings as PR comment with actionable fixes
```

---

## Skill: Incident Response Triage

**Trigger:** When a P1 or P2 incident is raised
**Purpose:** Accelerate root cause identification

```
1. Call investigate_incident with the reported symptoms
2. Present the top hypothesis to the incident commander
3. Provide the investigation commands — ready to copy-paste
4. If deployment correlation found:
   a. Show the diff between current and previous version
   b. Suggest rollback command
5. If config change correlation found:
   a. Show the changed keys and their previous values
   b. Suggest revert command
6. Update the incident timeline as new information surfaces
```

---

## Skill: Policy Compliance Gate

**Trigger:** Before any resource is applied to a cluster
**Purpose:** Catch policy violations before they reach the cluster

```
1. Call validate_policy_compliance with the manifest
2. If compliant → proceed with apply
3. If non-compliant:
   a. List each violation with severity
   b. Provide the remediation for each finding
   c. If critical violations → BLOCK and escalate
   d. If high violations → request fixes before proceeding
4. Never skip this step — even for staging environments
```

---

## Skill: Infrastructure Audit

**Trigger:** Weekly or on-demand
**Purpose:** Identify drift, cost anomalies, and health degradation

```
1. Call query_infrastructure with type="summary" for an overview
2. Call check_cluster_health for each cluster
3. Compare current state against expected baselines
4. Flag:
   - Clusters with health score < 80
   - NotReady nodes
   - Namespaces with pod failures
   - Cost increases > 10% from baseline
5. Compile findings into a weekly platform health report
```

---

## Adding New Skills

When you identify a task the agent repeats more than twice:
1. Document the exact steps in this file
2. Include the trigger condition (when should this run?)
3. Include decision points (if X then Y)
4. Include the MCP tools used at each step
5. Test the skill by running it manually once, then letting the agent follow it

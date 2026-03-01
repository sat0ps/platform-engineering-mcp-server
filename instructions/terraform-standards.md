# Terraform Module Standards

> Instructions for AI agents creating or reviewing Terraform modules.
> Read this file before writing any Terraform code.

---

## What a Good Module Looks Like

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"    # Pessimistic constraint — allows patches, blocks breaking changes
    }
  }

  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "stterraformstate"
    container_name       = "tfstate"
    key                  = "networking/vnet-prod.tfstate"
  }
}

variable "environment" {
  type        = string
  description = "Deployment environment (production, staging, development)"

  validation {
    condition     = contains(["production", "staging", "development"], var.environment)
    error_message = "Environment must be production, staging, or development."
  }
}

variable "location" {
  type        = string
  description = "Azure region for resource deployment"
  default     = "uksouth"
}

locals {
  # Consistent naming convention: {resource_type}-{workload}-{environment}
  name_prefix = "cluk-${var.environment}"

  # Required tags on ALL resources
  common_tags = {
    environment  = var.environment
    team         = "platform-engineering"
    cost-centre  = "CC-PLATFORM-001"
    managed-by   = "terraform"
    repository   = "github.com/canada-life-uk/infra-modules"
  }
}

resource "azurerm_resource_group" "this" {
  name     = "${local.name_prefix}-rg-networking"
  location = var.location
  tags     = local.common_tags
}

output "resource_group_id" {
  value       = azurerm_resource_group.this.id
  description = "The ID of the created resource group"
}
```

### Why This is Good:
- Pessimistic provider constraint (`~> 3.0`) prevents breaking upgrades
- Remote backend with structured key path
- Variable has type, description, AND validation
- Locals centralise naming and tagging
- All 4 required tags present
- Resource name follows convention
- Output is described and useful

---

## What a Bad Module Looks Like

```hcl
provider "azurerm" {
  features {}
}

resource "azurerm_resource_group" "MyResourceGroup" {
  name     = "my-rg"
  location = "uksouth"

  tags = {
    env = "prod"
  }
}

variable "size" {
  default = "Standard_D2s_v3"
}

resource "azurerm_virtual_network" "vnet" {
  name                = "vnet1"
  address_space       = ["10.0.0.0/8"]
  location            = azurerm_resource_group.MyResourceGroup.location
  resource_group_name = azurerm_resource_group.MyResourceGroup.name
}
```

### Why This is Bad:
- No `required_providers` block — no version constraint at all
- No backend — state is local (will be lost)
- PascalCase resource name (`MyResourceGroup`) — must be snake_case
- Generic resource name (`vnet1`) — not descriptive
- Missing required tags: `team`, `cost-centre`, `managed-by`
- Non-standard tag key (`env` instead of `environment`)
- Variable has no type, no description
- `/8` CIDR is excessively broad — security risk
- No outputs — module is a black box

---

## Naming Conventions

| Resource | Pattern | Example |
|----------|---------|---------|
| Resource Group | `{prefix}-rg-{purpose}` | `cluk-prod-rg-networking` |
| Virtual Network | `{prefix}-vnet-{purpose}` | `cluk-prod-vnet-main` |
| Subnet | `{prefix}-snet-{purpose}` | `cluk-prod-snet-aks` |
| AKS Cluster | `{prefix}-aks-{purpose}` | `cluk-prod-aks-001` |
| Key Vault | `{prefix}-kv-{purpose}` | `cluk-prod-kv-secrets` |
| Storage Account | `st{purpose}{env}` | `stterraformstateprod` |

## Required Tags

Every taggable resource MUST have:
```hcl
tags = {
  environment  = var.environment      # production | staging | development
  team         = "platform-engineering"
  cost-centre  = "CC-PLATFORM-001"
  managed-by   = "terraform"          # How this resource is managed
}
```

## Security Rules

- Never hardcode secrets, passwords, or access keys
- Use Key Vault references for sensitive values
- Never use `0.0.0.0/0` in CIDR blocks without explicit security review
- Always enable diagnostic settings for auditable resources
- Use managed identity over service principal where possible

# Azure App Templates & Tools

Reusable documentation, templates, and Claude Code skills for deploying Azure applications with authentication.

## Contents

### Documentation (`docs/`)
- [Azure EasyAuth Setup Guide](docs/AZURE_EASYAUTH_GUIDE.md) - Server-side authentication with Azure App Service
- [Azure AD MSAL.js Guide](docs/AZURE_MSAL_GUIDE.md) - Client-side authentication for SPAs
- [Azure Deployment Guide](docs/AZURE_DEPLOYMENT_GUIDE.md) - Deploying Functions + Static Web Apps
- [Role-Based Access Control Guide](docs/AZURE_RBAC_GUIDE.md) - Implementing RBAC patterns

### Claude Code Skills (`skills/`)
- [deploy-azure](skills/deploy-azure/) - Deploy Azure Functions + Static Web Apps

### Templates (`templates/`)
- [azure-functions-auth](templates/azure-functions-auth/) - Python Azure Functions with EasyAuth boilerplate

### Utilities (`utilities/`)
- Reusable code snippets for common patterns

## Quick Start

### Using a Skill
Copy the skill folder to your project's `.claude/skills/` directory:
```bash
cp -r skills/deploy-azure /path/to/your/project/.claude/skills/
```

Then use it in Claude Code:
```
/deploy-azure
```

### Using a Template
Copy the template to start a new project:
```bash
cp -r templates/azure-functions-auth /path/to/new/project
```

## Projects Using These Patterns
- [License Automator](../License%20Automator/) - License submission system with admin dashboard

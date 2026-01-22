# Azure Deployment Guide

This guide covers deploying Python Azure Functions and Azure Static Web Apps.

## Prerequisites

- **Azure CLI**: Install from https://docs.microsoft.com/cli/azure/install-azure-cli
- **Azure subscription**: With appropriate permissions
- **Node.js/npm**: For Static Web Apps CLI

### Verify Installation

```bash
az --version
az login  # Authenticate with Azure
```

## Azure Functions Deployment

### Option 1: ZIP Deployment (Recommended)

Create a deployment script:

```python
#!/usr/bin/env python3
"""deploy.py - Deploy Azure Functions"""
import zipfile
import os
import subprocess

# Configuration
FUNCTION_APP_NAME = "your-function-app"
RESOURCE_GROUP = "your-resource-group"
ZIP_FILE = "deploy.zip"

# Directories to include
DIRECTORIES = ['blueprints', 'models', 'services', 'utils', 'config']
ROOT_FILES = ['function_app.py', 'host.json', 'requirements.txt']

def create_zip():
    """Create deployment package."""
    with zipfile.ZipFile(ZIP_FILE, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Add root files
        for file in ROOT_FILES:
            if os.path.exists(file):
                zipf.write(file, file)

        # Add directories (excluding __pycache__)
        for directory in DIRECTORIES:
            if os.path.exists(directory):
                for root, dirs, files in os.walk(directory):
                    dirs[:] = [d for d in dirs if d != '__pycache__']
                    for file in files:
                        if not file.endswith('.pyc'):
                            file_path = os.path.join(root, file)
                            zipf.write(file_path, file_path)

    print(f"Created {ZIP_FILE}")

def deploy():
    """Deploy to Azure."""
    cmd = [
        'az', 'functionapp', 'deployment', 'source', 'config-zip',
        '--resource-group', RESOURCE_GROUP,
        '--name', FUNCTION_APP_NAME,
        '--src', ZIP_FILE,
        '--build-remote', 'true',
        '--timeout', '300'
    ]
    subprocess.run(cmd, check=True)
    print("Deployment complete!")

if __name__ == '__main__':
    create_zip()
    deploy()
```

Run deployment:
```bash
python deploy.py
```

### Option 2: Direct Azure CLI

```bash
# Create zip manually
zip -r deploy.zip blueprints models services utils config function_app.py host.json requirements.txt -x "**/__pycache__/*" -x "*.pyc"

# Deploy
az functionapp deployment source config-zip \
  --resource-group your-resource-group \
  --name your-function-app \
  --src deploy.zip \
  --build-remote true \
  --timeout 300
```

### Key Files for Functions Deployment

| File | Purpose |
|------|---------|
| `function_app.py` | Main entry point, registers blueprints |
| `host.json` | Host configuration (CORS, logging, etc.) |
| `requirements.txt` | Python dependencies |
| `blueprints/` | API route handlers |
| `services/` | Business logic |
| `models/` | Data models |
| `utils/` | Utility functions |
| `config/` | Configuration |

### Example host.json

```json
{
  "version": "2.0",
  "logging": {
    "applicationInsights": {
      "samplingSettings": {
        "isEnabled": true,
        "excludedTypes": "Request"
      }
    }
  },
  "extensions": {
    "http": {
      "cors": {
        "allowedOrigins": [
          "https://your-frontend.azurestaticapps.net",
          "http://localhost:3000"
        ],
        "supportCredentials": true
      },
      "routePrefix": "api"
    }
  },
  "extensionBundle": {
    "id": "Microsoft.Azure.Functions.ExtensionBundle",
    "version": "[4.*, 5.0.0)"
  }
}
```

## Azure Static Web Apps Deployment

### Option 1: SWA CLI (Recommended)

Install SWA CLI:
```bash
npm install -g @azure/static-web-apps-cli
```

Get deployment token:
```bash
az staticwebapp secrets list --name your-static-web-app --query "properties.apiKey" -o tsv
```

Deploy:
```bash
npx @azure/static-web-apps-cli deploy ./frontend \
  --deployment-token YOUR_TOKEN \
  --env production
```

### One-Liner Deployment

```bash
npx @azure/static-web-apps-cli deploy ./frontend \
  --deployment-token $(az staticwebapp secrets list --name your-static-web-app --query "properties.apiKey" -o tsv) \
  --env production
```

### Option 2: GitHub Actions (CI/CD)

Create `.github/workflows/azure-static-web-apps.yml`:

```yaml
name: Deploy Static Web App

on:
  push:
    branches: [main]
    paths:
      - 'frontend/**'

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Deploy to Azure Static Web Apps
        uses: Azure/static-web-apps-deploy@v1
        with:
          azure_static_web_apps_api_token: ${{ secrets.AZURE_STATIC_WEB_APPS_API_TOKEN }}
          repo_token: ${{ secrets.GITHUB_TOKEN }}
          action: "upload"
          app_location: "/frontend"
          output_location: ""
```

### Static Web App Configuration

Create `frontend/staticwebapp.config.json`:

```json
{
  "routes": [
    {
      "route": "/api/*",
      "allowedRoles": ["authenticated"]
    }
  ],
  "navigationFallback": {
    "rewrite": "/index.html",
    "exclude": ["/css/*", "/js/*", "/images/*", "/*.html"]
  },
  "responseOverrides": {
    "401": {
      "statusCode": 401,
      "redirect": "/login.html"
    }
  },
  "globalHeaders": {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY"
  }
}
```

## Combined Deployment Script

Create a single script to deploy both:

```bash
#!/bin/bash
# deploy-all.sh

set -e

echo "=== Deploying Backend (Azure Functions) ==="
python deploy.py

echo ""
echo "=== Deploying Frontend (Static Web App) ==="
npx @azure/static-web-apps-cli deploy ./frontend \
  --deployment-token $(az staticwebapp secrets list --name your-static-web-app --query "properties.apiKey" -o tsv) \
  --env production

echo ""
echo "=== Deployment Complete ==="
echo "Backend: https://your-function-app.azurewebsites.net/api"
echo "Frontend: https://your-static-web-app.azurestaticapps.net"
```

## Viewing Logs

### Function App Logs

```bash
# Stream live logs
az webapp log tail --name your-function-app --resource-group your-resource-group

# View recent logs
az functionapp logs show --name your-function-app --resource-group your-resource-group
```

### Application Insights

1. Go to Azure Portal > Your Function App > Monitor > Application Insights
2. View traces, exceptions, and performance metrics

## Troubleshooting

### Deployment Fails with Timeout

Increase timeout:
```bash
az functionapp deployment source config-zip ... --timeout 600
```

### Module Not Found Errors

Ensure `requirements.txt` is complete and included in the zip.

### CORS Errors After Deployment

Verify CORS settings in `host.json` match your frontend URL.

### Changes Not Reflected

1. Clear browser cache (Ctrl+Shift+R)
2. Wait a few minutes for Azure CDN propagation
3. Check deployment logs for errors

## Environment Variables

### Setting App Settings

```bash
az functionapp config appsettings set \
  --name your-function-app \
  --resource-group your-resource-group \
  --settings KEY1=VALUE1 KEY2=VALUE2
```

### Viewing App Settings

```bash
az functionapp config appsettings list \
  --name your-function-app \
  --resource-group your-resource-group
```

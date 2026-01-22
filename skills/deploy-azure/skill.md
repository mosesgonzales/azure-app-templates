# Deploy Azure

Deploy Azure Functions backend and/or Azure Static Web App frontend.

## Usage

```
/deploy-azure           # Deploy both backend and frontend
/deploy-azure backend   # Deploy only backend (Azure Functions)
/deploy-azure frontend  # Deploy only frontend (Static Web App)
```

## Instructions

When the user invokes this skill, perform the following steps:

### 1. Detect Project Configuration

First, look for deployment configuration in the project. Check for:
- `CLAUDE.md` - May contain deployment settings
- `deploy.py` - Python deployment script
- `host.json` - Azure Functions configuration
- `frontend/` or `static/` directory - Frontend files
- `staticwebapp.config.json` - Static Web App configuration

If configuration is missing, ask the user for:
- Function App name
- Resource Group name
- Static Web App name (if deploying frontend)

### 2. Deploy Backend (Azure Functions)

If deploying backend:

1. **Create deployment package:**
   ```bash
   python deploy.py --zip-only
   ```

   Or if no deploy.py exists, create zip manually:
   ```bash
   zip -r deploy.zip blueprints models services utils config function_app.py host.json requirements.txt -x "**/__pycache__/*" -x "*.pyc"
   ```

2. **Deploy to Azure:**
   ```bash
   az functionapp deployment source config-zip \
     --resource-group RESOURCE_GROUP \
     --name FUNCTION_APP_NAME \
     --src deploy.zip \
     --build-remote true \
     --timeout 300
   ```

3. **Verify deployment** by checking the response for `"complete": true` and `"status": 4`.

### 3. Deploy Frontend (Azure Static Web App)

If deploying frontend:

1. **Get deployment token:**
   ```bash
   az staticwebapp secrets list --name STATIC_WEB_APP_NAME --query "properties.apiKey" -o tsv
   ```

2. **Deploy with SWA CLI:**
   ```bash
   npx @azure/static-web-apps-cli deploy ./frontend \
     --deployment-token TOKEN \
     --env production
   ```

3. **Verify deployment** by checking for the success message with the deployed URL.

### 4. Report Results

After deployment, report:
- Backend URL: `https://FUNCTION_APP_NAME.azurewebsites.net/api`
- Frontend URL: `https://STATIC_WEB_APP_NAME.azurestaticapps.net`
- Any errors encountered

## Configuration File Format

If the project has `CLAUDE.md`, look for a deployment section like:

```markdown
## Deployment

### Backend (Azure Functions)
- **Function App Name:** my-function-app
- **Resource Group:** my-resource-group

### Frontend (Azure Static Web App)
- **Static Web App Name:** my-static-web-app
```

## Error Handling

- If Azure CLI is not found, inform the user to install it
- If deployment fails, show the error message and suggest checking logs
- If token retrieval fails, check if user is logged into Azure CLI

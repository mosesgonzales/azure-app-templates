# Azure EasyAuth Setup Guide

This guide covers setting up Azure App Service Authentication (EasyAuth) for Azure Functions with Azure AD, and extracting user information from authentication tokens.

## Overview

EasyAuth provides built-in authentication for Azure App Service and Azure Functions without writing authentication code. It:
- Validates tokens before requests reach your code
- Injects user information into HTTP headers
- Handles OAuth flows automatically

## Setup Steps

### 1. Register an App in Azure AD (Entra ID)

1. Go to **Azure Portal** > **Microsoft Entra ID** > **App registrations**
2. Click **New registration**
3. Configure:
   - **Name**: Your app name (e.g., "MyApp API")
   - **Supported account types**: "Accounts in this organizational directory only"
   - **Redirect URI**: Leave blank for now
4. Click **Register**
5. Note the **Application (client) ID** and **Directory (tenant) ID**

### 2. Configure API Permissions

1. In your app registration, go to **API permissions**
2. Add permissions:
   - Microsoft Graph > Delegated > `User.Read`
   - Microsoft Graph > Delegated > `openid`
   - Microsoft Graph > Delegated > `profile`
   - Microsoft Graph > Delegated > `email`

### 3. Expose an API (for custom scopes)

1. Go to **Expose an API**
2. Click **Add a scope**
3. Set Application ID URI (accept default or customize)
4. Add scope:
   - **Scope name**: `access_as_user`
   - **Who can consent**: Admins and users
   - **Admin consent display name**: "Access API as user"
   - **Admin consent description**: "Allows the app to access the API as the signed-in user"

### 4. Enable EasyAuth on Azure Functions

1. Go to your **Function App** in Azure Portal
2. Navigate to **Settings** > **Authentication**
3. Click **Add identity provider**
4. Select **Microsoft**
5. Configure:
   - **App registration type**: "Provide the details of an existing app registration"
   - **Application (client) ID**: From step 1
   - **Client secret**: Create one in App Registration > Certificates & secrets
   - **Issuer URL**: `https://login.microsoftonline.com/{tenant-id}/v2.0`
   - **Allowed token audiences**: `api://{client-id}`
6. Set **Unauthenticated requests**: "HTTP 401 Unauthorized"

## Extracting User Information

### EasyAuth Headers

When EasyAuth validates a token, it injects these headers:

| Header | Description |
|--------|-------------|
| `X-MS-CLIENT-PRINCIPAL-NAME` | User's email/UPN |
| `X-MS-CLIENT-PRINCIPAL-ID` | User's Object ID |
| `X-MS-CLIENT-PRINCIPAL` | Base64-encoded JSON with all claims |
| `X-MS-TOKEN-AAD-ID-TOKEN` | The raw ID token |
| `X-MS-TOKEN-AAD-ACCESS-TOKEN` | The raw access token |

### Python Code to Extract User Info

```python
import base64
import json
from typing import Optional
import azure.functions as func

def get_user_from_request(req: func.HttpRequest) -> Optional[dict]:
    """
    Extract user information from EasyAuth headers.

    Returns dict with 'email', 'name', and 'id' if authenticated.
    """
    principal_name = req.headers.get("X-MS-CLIENT-PRINCIPAL-NAME")
    principal_id = req.headers.get("X-MS-CLIENT-PRINCIPAL-ID")
    principal_data = req.headers.get("X-MS-CLIENT-PRINCIPAL")

    if not principal_name:
        return None

    # Extract display name from claims
    display_name = None
    if principal_data:
        try:
            decoded = base64.b64decode(principal_data).decode('utf-8')
            principal_json = json.loads(decoded)
            claims = principal_json.get("claims", [])

            # Look for name claims
            name_claim_types = [
                "name",
                "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
                "http://schemas.microsoft.com/identity/claims/displayname"
            ]

            for claim in claims:
                if claim.get("typ") in name_claim_types:
                    display_name = claim.get("val")
                    if display_name:
                        break
        except Exception as e:
            pass  # Fall back to email username

    if not display_name:
        display_name = principal_name.split("@")[0]

    return {
        "email": principal_name,
        "name": display_name,
        "id": principal_id
    }
```

### Example: Protected Endpoint

```python
@bp.route(route="protected/endpoint", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def protected_endpoint(req: func.HttpRequest) -> func.HttpResponse:
    user = get_user_from_request(req)

    if not user:
        return func.HttpResponse(
            json.dumps({"error": "Authentication required"}),
            mimetype="application/json",
            status_code=401
        )

    return func.HttpResponse(
        json.dumps({"message": f"Hello, {user['name']}!"}),
        mimetype="application/json",
        status_code=200
    )
```

## Common Issues & Solutions

### Issue: Display name shows email username instead of full name

**Cause**: The `X-MS-CLIENT-PRINCIPAL-NAME` header only contains the email/UPN, not the display name.

**Solution**: Decode the `X-MS-CLIENT-PRINCIPAL` header to extract the `name` claim (see code above).

### Issue: Custom headers from frontend are stripped

**Cause**: EasyAuth may strip custom headers for security.

**Solution**: Don't rely on custom headers for user identity. Always use EasyAuth headers which are injected server-side and can be trusted.

### Issue: Token audience mismatch

**Cause**: The token was issued for a different audience than configured.

**Solution**: Ensure the frontend requests tokens with the correct scope (`api://{client-id}/access_as_user`) and EasyAuth is configured with matching audience.

### Issue: CORS errors when calling API

**Cause**: CORS not configured on Function App.

**Solution**: Configure CORS in Azure Portal > Function App > API > CORS, or in `host.json`:
```json
{
  "extensions": {
    "http": {
      "cors": {
        "allowedOrigins": ["https://your-frontend.azurestaticapps.net"],
        "supportCredentials": true
      }
    }
  }
}
```

## Testing Locally

For local development without EasyAuth, you can simulate authentication with custom headers:

```python
# In your code, add fallback for local development
client_user_email = req.headers.get("X-User-Email")
client_user_name = req.headers.get("X-User-Name")

if client_user_email:
    return {
        "email": client_user_email,
        "name": client_user_name or client_user_email.split("@")[0],
        "id": None
    }
```

Then in your frontend (local dev only):
```javascript
if (CONFIG.api.baseUrl.includes('localhost')) {
    headers['X-User-Email'] = currentUser.username;
    headers['X-User-Name'] = currentUser.name;
}
```

## Security Considerations

1. **Never trust client-provided identity headers in production** - Only trust `X-MS-*` headers injected by EasyAuth
2. **Validate roles server-side** - Don't rely solely on frontend role checks
3. **Use HTTPS everywhere** - EasyAuth requires HTTPS in production
4. **Set appropriate token lifetimes** - Configure in Azure AD app registration

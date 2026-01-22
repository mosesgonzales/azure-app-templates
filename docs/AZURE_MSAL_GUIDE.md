# Azure AD MSAL.js Authentication Guide

This guide covers implementing client-side authentication in Single Page Applications (SPAs) using MSAL.js (Microsoft Authentication Library for JavaScript).

## Overview

MSAL.js handles:
- User sign-in/sign-out flows
- Token acquisition and caching
- Token refresh
- Account management

## Setup

### 1. Install MSAL.js

**Via CDN:**
```html
<script src="https://alcdn.msauth.net/browser/2.38.0/js/msal-browser.min.js"></script>
```

**Via npm:**
```bash
npm install @azure/msal-browser
```

### 2. Configure MSAL

Create a configuration file:

```javascript
// config.js
const CONFIG = {
    auth: {
        clientId: 'your-client-id',  // From Azure AD app registration
        authority: 'https://login.microsoftonline.com/your-tenant-id',
        redirectUri: window.location.origin,

        // Scopes for login (user profile info)
        scopes: ['openid', 'profile', 'email'],

        // Scopes for API calls
        apiScopes: ['api://your-client-id/access_as_user']
    },
    api: {
        baseUrl: 'https://your-api.azurewebsites.net/api'
    }
};
```

### 3. Initialize MSAL

```javascript
// auth.js
const msalConfig = {
    auth: {
        clientId: CONFIG.auth.clientId,
        authority: CONFIG.auth.authority,
        redirectUri: CONFIG.auth.redirectUri
    },
    cache: {
        cacheLocation: 'sessionStorage',  // or 'localStorage'
        storeAuthStateInCookie: false
    }
};

let msalInstance = null;
let currentAccount = null;

async function initializeAuth() {
    msalInstance = new msal.PublicClientApplication(msalConfig);
    await msalInstance.initialize();

    // Handle redirect response (for redirect login flow)
    const response = await msalInstance.handleRedirectPromise();
    if (response) {
        currentAccount = response.account;
        onAuthSuccess(currentAccount);
    } else {
        // Check if user is already signed in
        const accounts = msalInstance.getAllAccounts();
        if (accounts.length > 0) {
            currentAccount = accounts[0];
            onAuthSuccess(currentAccount);
        }
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', initializeAuth);
```

## Authentication Flows

### Sign In (Popup)

```javascript
async function signIn() {
    try {
        const response = await msalInstance.loginPopup({
            scopes: CONFIG.auth.scopes,
            prompt: 'select_account'
        });
        currentAccount = response.account;
        onAuthSuccess(currentAccount);
    } catch (error) {
        if (error.errorCode === 'popup_window_error') {
            // Fall back to redirect
            await signInRedirect();
        } else {
            console.error('Sign in failed:', error);
        }
    }
}
```

### Sign In (Redirect)

```javascript
async function signInRedirect() {
    await msalInstance.loginRedirect({
        scopes: CONFIG.auth.scopes
    });
    // Page will redirect, handle response in initializeAuth()
}
```

### Sign Out

```javascript
async function signOut() {
    currentAccount = null;
    await msalInstance.logoutPopup({
        postLogoutRedirectUri: window.location.origin
    });
}
```

### Force Organizational Account

To restrict login to a specific domain:

```javascript
await msalInstance.loginPopup({
    scopes: CONFIG.auth.scopes,
    prompt: 'select_account',
    domainHint: 'yourdomain.com'  // Force this domain
});
```

## Token Acquisition

### Get Access Token for API Calls

```javascript
async function getAccessToken() {
    if (!msalInstance || !currentAccount) {
        throw new Error('User is not authenticated');
    }

    const tokenRequest = {
        scopes: CONFIG.auth.apiScopes,
        account: currentAccount
    };

    try {
        // Try silent token acquisition first (from cache)
        const response = await msalInstance.acquireTokenSilent(tokenRequest);
        return response.accessToken;
    } catch (error) {
        if (error instanceof msal.InteractionRequiredAuthError) {
            // Token expired or consent required
            try {
                const response = await msalInstance.acquireTokenPopup(tokenRequest);
                return response.accessToken;
            } catch (popupError) {
                // Fall back to redirect
                await msalInstance.acquireTokenRedirect(tokenRequest);
                return null;
            }
        }
        throw error;
    }
}
```

### Make Authenticated API Calls

```javascript
async function apiCall(endpoint, options = {}) {
    const token = await getAccessToken();

    const headers = {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
        ...options.headers
    };

    return fetch(`${CONFIG.api.baseUrl}${endpoint}`, {
        ...options,
        headers
    });
}

// Usage
const response = await apiCall('/dashboard/stats');
const data = await response.json();
```

## User Information

### Get Current User

```javascript
function getCurrentUser() {
    if (!currentAccount) return null;

    return {
        name: currentAccount.name,           // Display name from Azure AD
        email: currentAccount.username,      // Email/UPN
        id: currentAccount.localAccountId    // User's object ID
    };
}
```

### Display User Info

```javascript
function onAuthSuccess(account) {
    document.getElementById('user-name').textContent = account.name;
    document.getElementById('user-email').textContent = account.username;
    document.getElementById('auth-section').style.display = 'none';
    document.getElementById('app-section').style.display = 'block';
}
```

## Account Properties

The MSAL account object contains:

| Property | Description |
|----------|-------------|
| `name` | User's display name from Azure AD |
| `username` | User's email/UPN |
| `localAccountId` | User's object ID |
| `tenantId` | Azure AD tenant ID |
| `environment` | Login authority |

## Common Patterns

### Check If Authenticated

```javascript
function isAuthenticated() {
    return currentAccount !== null;
}
```

### Protect Routes/Sections

```javascript
function requireAuth() {
    if (!isAuthenticated()) {
        document.getElementById('login-prompt').style.display = 'block';
        document.getElementById('protected-content').style.display = 'none';
        return false;
    }
    return true;
}
```

### Environment-Specific Configuration

```javascript
// Auto-detect environment
if (window.location.hostname === 'localhost') {
    CONFIG.api.baseUrl = 'http://localhost:7071/api';
} else {
    CONFIG.api.baseUrl = 'https://your-api.azurewebsites.net/api';
}
```

## Common Issues & Solutions

### Issue: Popup blocked

**Solution**: Use redirect flow as fallback, or instruct users to allow popups.

### Issue: Token not refreshing

**Cause**: Silent token acquisition fails when refresh token expires.

**Solution**: Catch `InteractionRequiredAuthError` and prompt for re-authentication.

### Issue: CORS errors

**Cause**: API doesn't allow requests from frontend origin.

**Solution**: Configure CORS on your API to allow your frontend's origin.

### Issue: "AADSTS50011: The reply URL specified in the request does not match"

**Cause**: Redirect URI mismatch.

**Solution**: Add your frontend URL to the app registration's redirect URIs in Azure Portal.

## Security Best Practices

1. **Use sessionStorage** over localStorage for token cache (prevents XSS persistence)
2. **Always use HTTPS** in production
3. **Validate tokens server-side** - Don't trust client-side role checks alone
4. **Use appropriate scopes** - Request only what you need
5. **Handle token expiry gracefully** - Implement proper refresh logic

"""
Azure EasyAuth Utilities

Reusable utility functions for extracting user information from Azure App Service
EasyAuth headers in Azure Functions.

Usage:
    Copy this file to your project's utils/ directory and import:

    from utils.easyauth_utils import get_user_from_request, require_auth

Example:
    @bp.route(route="protected/endpoint", methods=["GET"])
    def protected_endpoint(req: func.HttpRequest) -> func.HttpResponse:
        user = get_user_from_request(req)
        if not user:
            return func.HttpResponse(
                json.dumps({"error": "Authentication required"}),
                status_code=401
            )
        return func.HttpResponse(f"Hello, {user['name']}!")
"""
import base64
import json
import logging
from typing import Optional, Callable
from functools import wraps
import azure.functions as func

logger = logging.getLogger(__name__)


def get_user_from_request(req: func.HttpRequest) -> Optional[dict]:
    """
    Extract user information from EasyAuth headers.

    EasyAuth injects these headers after validating the token:
    - X-MS-CLIENT-PRINCIPAL-NAME: User's email/UPN
    - X-MS-CLIENT-PRINCIPAL-ID: User's Object ID
    - X-MS-CLIENT-PRINCIPAL: Base64-encoded JSON with all claims

    Args:
        req: Azure Functions HTTP request

    Returns:
        Dictionary with 'email', 'name', and 'id' if authenticated, None otherwise
    """
    # EasyAuth headers (set by Azure App Service authentication)
    principal_name = req.headers.get("X-MS-CLIENT-PRINCIPAL-NAME")
    principal_id = req.headers.get("X-MS-CLIENT-PRINCIPAL-ID")
    principal_data = req.headers.get("X-MS-CLIENT-PRINCIPAL")

    # Client-provided headers (for local development fallback)
    client_user_email = req.headers.get("X-User-Email")
    client_user_name = req.headers.get("X-User-Name")

    if principal_name:
        # EasyAuth is active - extract display name from principal claims
        display_name = _extract_display_name(principal_data)

        # Fall back to client header or email username
        if not display_name:
            display_name = client_user_name or principal_name.split("@")[0]

        return {
            "email": principal_name,
            "name": display_name,
            "id": principal_id
        }

    # Fallback for local development (no EasyAuth)
    if client_user_email:
        return {
            "email": client_user_email,
            "name": client_user_name or client_user_email.split("@")[0],
            "id": None
        }

    return None


def _extract_display_name(principal_data: Optional[str]) -> Optional[str]:
    """
    Extract display name from the X-MS-CLIENT-PRINCIPAL header.

    The header contains a base64-encoded JSON object with Azure AD claims.

    Args:
        principal_data: Base64-encoded principal data from header

    Returns:
        Display name if found, None otherwise
    """
    if not principal_data:
        return None

    try:
        decoded = base64.b64decode(principal_data).decode('utf-8')
        principal_json = json.loads(decoded)
        claims = principal_json.get("claims", [])

        # Look for name claims (different Azure AD configurations use different claim types)
        name_claim_types = [
            "name",
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
            "http://schemas.microsoft.com/identity/claims/displayname",
            "preferred_username"
        ]

        for claim in claims:
            claim_type = claim.get("typ", "")
            if claim_type in name_claim_types:
                display_name = claim.get("val")
                if display_name:
                    return display_name

    except Exception as e:
        logger.warning(f"Failed to decode principal data: {e}")

    return None


def require_auth(func_handler: Callable) -> Callable:
    """
    Decorator to require authentication for an endpoint.

    Usage:
        @bp.route(route="protected", methods=["GET"])
        @require_auth
        def protected_endpoint(req: func.HttpRequest) -> func.HttpResponse:
            user = get_user_from_request(req)  # Guaranteed to exist
            return func.HttpResponse(f"Hello, {user['name']}!")
    """
    @wraps(func_handler)
    def wrapper(req: func.HttpRequest) -> func.HttpResponse:
        user = get_user_from_request(req)
        if not user:
            return func.HttpResponse(
                json.dumps({
                    "success": False,
                    "error": "Authentication required"
                }),
                mimetype="application/json",
                status_code=401
            )
        return func_handler(req)
    return wrapper


def get_all_claims(req: func.HttpRequest) -> dict:
    """
    Extract all claims from the EasyAuth principal data.

    Useful for debugging or when you need access to specific claims.

    Args:
        req: Azure Functions HTTP request

    Returns:
        Dictionary of all claims, or empty dict if not authenticated
    """
    principal_data = req.headers.get("X-MS-CLIENT-PRINCIPAL")
    if not principal_data:
        return {}

    try:
        decoded = base64.b64decode(principal_data).decode('utf-8')
        principal_json = json.loads(decoded)
        claims = principal_json.get("claims", [])

        return {claim.get("typ"): claim.get("val") for claim in claims}
    except Exception as e:
        logger.warning(f"Failed to decode claims: {e}")
        return {}

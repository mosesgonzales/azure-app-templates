# Role-Based Access Control (RBAC) Guide

This guide covers implementing application-level RBAC for Azure Functions with a database-backed role system.

## Overview

This pattern provides:
- **Admin**: Full access, user management
- **Reviewer**: Can review and modify data
- **Viewer**: Read-only access

## Database Schema

### PostgreSQL

```sql
-- Role definitions
CREATE TABLE user_roles (
    role_id SERIAL PRIMARY KEY,
    role_name VARCHAR(50) UNIQUE NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert default roles
INSERT INTO user_roles (role_name, description) VALUES
    ('admin', 'Full administrative access'),
    ('reviewer', 'Can review and modify submissions'),
    ('viewer', 'Read-only access to submissions');

-- User role assignments
CREATE TABLE user_role_assignments (
    assignment_id SERIAL PRIMARY KEY,
    user_email VARCHAR(255) NOT NULL,
    user_name VARCHAR(255),
    role_id INTEGER REFERENCES user_roles(role_id),
    assigned_by VARCHAR(255),
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    UNIQUE(user_email, role_id)
);

-- Audit log for tracking changes
CREATE TABLE admin_audit_log (
    log_id SERIAL PRIMARY KEY,
    actor_email VARCHAR(255) NOT NULL,
    action VARCHAR(100) NOT NULL,
    target_type VARCHAR(50),
    target_id VARCHAR(255),
    details JSONB,
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX idx_user_role_assignments_email ON user_role_assignments(user_email);
CREATE INDEX idx_user_role_assignments_active ON user_role_assignments(is_active);
CREATE INDEX idx_audit_log_actor ON admin_audit_log(actor_email);
CREATE INDEX idx_audit_log_created ON admin_audit_log(created_at);
```

## Python Models

```python
# models/admin.py
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime

class UserRole(Enum):
    ADMIN = "admin"
    REVIEWER = "reviewer"
    VIEWER = "viewer"

class UserRoleAssignment(BaseModel):
    user_email: str
    user_name: Optional[str]
    role: UserRole
    assigned_by: str
    assigned_at: datetime
    is_active: bool = True

class AuditLogEntry(BaseModel):
    log_id: int
    actor_email: str
    action: str
    target_type: Optional[str]
    target_id: Optional[str]
    details: Optional[dict]
    created_at: datetime
```

## Admin Service

```python
# services/admin_service.py
from typing import List, Optional
from models.admin import UserRole

class AdminService:
    def __init__(self, db):
        self.db = db

    def get_user_roles(self, user_email: str) -> List[UserRole]:
        """Get all active roles for a user."""
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT r.role_name
                    FROM user_role_assignments ura
                    JOIN user_roles r ON ura.role_id = r.role_id
                    WHERE ura.user_email = %s AND ura.is_active = TRUE
                """, (user_email.lower(),))
                return [UserRole(row['role_name']) for row in cur.fetchall()]

    def is_admin(self, user_email: str) -> bool:
        """Check if user is an admin."""
        return UserRole.ADMIN in self.get_user_roles(user_email)

    def is_reviewer(self, user_email: str) -> bool:
        """Check if user is a reviewer (or admin)."""
        roles = self.get_user_roles(user_email)
        return UserRole.ADMIN in roles or UserRole.REVIEWER in roles

    def can_view(self, user_email: str) -> bool:
        """Check if user has any role (can view)."""
        return len(self.get_user_roles(user_email)) > 0

    def assign_role(self, user_email: str, role: UserRole,
                    assigned_by: str, user_name: Optional[str] = None) -> bool:
        """Assign a role to a user."""
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                # Get role_id
                cur.execute(
                    "SELECT role_id FROM user_roles WHERE role_name = %s",
                    (role.value,)
                )
                role_row = cur.fetchone()
                if not role_row:
                    return False

                # Insert or update
                cur.execute("""
                    INSERT INTO user_role_assignments
                        (user_email, user_name, role_id, assigned_by, is_active)
                    VALUES (%s, %s, %s, %s, TRUE)
                    ON CONFLICT (user_email, role_id)
                    DO UPDATE SET
                        user_name = EXCLUDED.user_name,
                        assigned_by = EXCLUDED.assigned_by,
                        assigned_at = CURRENT_TIMESTAMP,
                        is_active = TRUE
                """, (user_email.lower(), user_name, role_row['role_id'], assigned_by))
                conn.commit()
                return True

    def remove_role(self, user_email: str, role: UserRole, removed_by: str) -> bool:
        """Remove a role from a user (soft delete)."""
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE user_role_assignments ura
                    SET is_active = FALSE
                    FROM user_roles r
                    WHERE ura.role_id = r.role_id
                        AND ura.user_email = %s
                        AND r.role_name = %s
                """, (user_email.lower(), role.value))
                conn.commit()
                return True

    def list_users_with_roles(self) -> List[dict]:
        """List all active users with their roles."""
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        ura.user_email, ura.user_name, r.role_name,
                        ura.assigned_by, ura.assigned_at, ura.is_active
                    FROM user_role_assignments ura
                    JOIN user_roles r ON ura.role_id = r.role_id
                    WHERE ura.is_active = TRUE
                    ORDER BY ura.user_email, r.role_name
                """)

                # Group by user
                users = {}
                for row in cur.fetchall():
                    email = row['user_email']
                    if email not in users:
                        users[email] = {
                            "user_email": email,
                            "user_name": row['user_name'],
                            "roles": [],
                            "assigned_by": row['assigned_by'],
                            "assigned_at": row['assigned_at'],
                            "is_active": row['is_active']
                        }
                    users[email]["roles"].append(row['role_name'])

                # Add primary role for frontend
                for user in users.values():
                    if 'admin' in user['roles']:
                        user['role'] = 'admin'
                    elif 'reviewer' in user['roles']:
                        user['role'] = 'reviewer'
                    else:
                        user['role'] = user['roles'][0] if user['roles'] else None

                return list(users.values())
```

## API Endpoints

```python
# blueprints/admin.py
import azure.functions as func
import json
from models.admin import UserRole

bp = func.Blueprint()

def require_role(req: func.HttpRequest, required_role: UserRole):
    """Check if user has required role. Returns error response if not."""
    user = get_user_from_request(req)

    if not user:
        return func.HttpResponse(
            json.dumps({"error": "Authentication required"}),
            mimetype="application/json",
            status_code=401
        )

    admin_service = get_admin_service()

    if required_role == UserRole.ADMIN:
        has_access = admin_service.is_admin(user["email"])
    elif required_role == UserRole.REVIEWER:
        has_access = admin_service.is_reviewer(user["email"])
    else:
        has_access = admin_service.can_view(user["email"])

    if not has_access:
        return func.HttpResponse(
            json.dumps({"error": f"Access denied. Required role: {required_role.value}"}),
            mimetype="application/json",
            status_code=403
        )

    return None  # Authorized


@bp.route(route="admin/users", methods=["GET"])
def list_users(req: func.HttpRequest) -> func.HttpResponse:
    """List all users (Admin only)."""
    auth_error = require_role(req, UserRole.ADMIN)
    if auth_error:
        return auth_error

    admin_service = get_admin_service()
    users = admin_service.list_users_with_roles()

    return func.HttpResponse(
        json.dumps({"users": users}),
        mimetype="application/json"
    )


@bp.route(route="admin/users/assign-role", methods=["POST"])
def assign_role(req: func.HttpRequest) -> func.HttpResponse:
    """Assign a role to a user (Admin only)."""
    auth_error = require_role(req, UserRole.ADMIN)
    if auth_error:
        return auth_error

    user = get_user_from_request(req)
    body = req.get_json()

    admin_service = get_admin_service()
    success = admin_service.assign_role(
        user_email=body['user_email'],
        role=UserRole(body['role']),
        assigned_by=user['email'],
        user_name=body.get('user_name')
    )

    return func.HttpResponse(
        json.dumps({"success": success}),
        mimetype="application/json"
    )
```

## Bootstrap First Admin

Allow the first user to become admin when no admins exist:

```python
@bp.route(route="admin/bootstrap", methods=["POST"])
def bootstrap_admin(req: func.HttpRequest) -> func.HttpResponse:
    """Bootstrap first admin (only works when no admins exist)."""
    user = get_user_from_request(req)
    if not user:
        return func.HttpResponse(
            json.dumps({"error": "Authentication required"}),
            status_code=401
        )

    admin_service = get_admin_service()

    # Check if any admins exist
    users = admin_service.list_users_with_roles()
    has_admin = any('admin' in u.get('roles', []) for u in users)

    if has_admin:
        return func.HttpResponse(
            json.dumps({"error": "Admin already exists"}),
            status_code=403
        )

    # Make current user admin
    success = admin_service.assign_role(
        user_email=user['email'],
        role=UserRole.ADMIN,
        assigned_by='system_bootstrap',
        user_name=user.get('name')
    )

    return func.HttpResponse(
        json.dumps({"success": success, "message": "You are now an admin"})
    )
```

## Frontend Role Handling

```javascript
// Check roles on page load
async function loadUserRoles() {
    const response = await apiCall('/admin/my-roles');
    const data = await response.json();

    AppState.isAdmin = data.is_admin;
    AppState.isReviewer = data.is_reviewer;

    // Show/hide admin-only elements
    document.querySelectorAll('.admin-only').forEach(el => {
        el.style.display = AppState.isAdmin ? '' : 'none';
    });
}
```

## Security Considerations

1. **Always validate roles server-side** - Never trust frontend role checks alone
2. **Use soft deletes** - Set `is_active = FALSE` instead of deleting records
3. **Audit all changes** - Log who assigned/removed roles and when
4. **Prevent self-demotion** - Don't let admins remove their own admin role
5. **Bootstrap only once** - Disable bootstrap endpoint after first admin is created
